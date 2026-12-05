import threading
from collections import OrderedDict
from datetime import datetime
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Request
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import matching, security
from app.config import Settings, get_settings
from app.explain import explain
from app.models import (
    Confirmation,
    ConfirmationLog,
    ConfirmRequest,
    ConfirmationRecord,
    Explanation,
    SuggestionRequest,
    SuggestionResponse,
    TogetherFlight,
    TogetherFlights,
    WaitingBooking,
    WaitingFlight,
    WaitingList,
)
from app.repository import DependencyUnavailable, SupabaseRepository
from app.service import InvalidRequest, build_suggestion, flights_seating_party_together

app = FastAPI(
    title="Denver Storm Rebooking Assistant",
    description="Suggests rebooking options for an agent to review. It never books, charges or notifies.",
)


@lru_cache
def _settings() -> Settings:
    return get_settings()


@lru_cache
def _repository() -> SupabaseRepository:
    return SupabaseRepository(_settings())


app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(_settings().allowed_hosts))


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.update(security.response_headers(request.url.path))
    return response


def _limit(bucket: str, per_minute):
    """Dependency: at most `per_minute(settings)` requests a minute per client for this bucket."""

    def check(request: Request, settings: Settings = Depends(_settings)) -> None:
        security.enforce(bucket, request, per_minute(settings))

    return Depends(check)


# Every endpoint shares one budget; the ones that call the model or write have a smaller one too.
ANY_REQUEST = _limit("any", lambda s: s.rate_limit_per_minute)
MODEL_OR_WRITE = _limit("model_or_write", lambda s: s.model_rate_limit_per_minute)

BookingId = Annotated[str, Path(pattern=security.BOOKING_ID_PATTERN)]


def repository_or_error() -> SupabaseRepository | str:
    try:
        return _repository()
    except DependencyUnavailable as exc:
        return str(exc)


def get_repository(found=Depends(repository_or_error)):
    if isinstance(found, str):
        raise HTTPException(status_code=503, detail=found)
    return found


@app.get("/health", dependencies=[ANY_REQUEST])
def health(found=Depends(repository_or_error), settings: Settings = Depends(_settings)) -> dict:
    """Liveness plus the state of each dependency. Supabase is actually queried."""
    try:
        if isinstance(found, str):
            raise DependencyUnavailable(found)
        found.ping()
        supabase = {"status": "ok"}
    except DependencyUnavailable as exc:
        supabase = {"status": "unavailable", "detail": str(exc)}
    openrouter = (
        {"status": "configured", "model": settings.openrouter_model, "note": "not called by the health check"}
        if settings.openrouter_api_key
        else {"status": "not_configured", "detail": "OPENROUTER_API_KEY is not set; explanations use the fallback."}
    )
    return {
        "status": "ok" if supabase["status"] == "ok" else "degraded",
        "supabase": supabase,
        "openrouter": openrouter,
    }


def _now(settings: Settings, requested: datetime | None = None) -> datetime:
    """Request time: the caller's, else REBOOKING_AS_OF, else the clock. Naive wall-clock,
    like the CSV datetimes (which carry no time zone)."""
    configured = datetime.fromisoformat(settings.rebooking_as_of) if settings.rebooking_as_of else None
    return (requested or configured or datetime.now()).replace(tzinfo=None)


def _unavailable(exc: DependencyUnavailable) -> HTTPException:
    return HTTPException(status_code=503, detail=str(exc))


@app.post(
    "/rebooking-suggestions",
    response_model=SuggestionResponse,
    response_model_exclude_none=True,
    dependencies=[ANY_REQUEST, MODEL_OR_WRITE],
)
def rebooking_suggestions(
    request: SuggestionRequest,
    repository=Depends(get_repository),
    settings: Settings = Depends(_settings),
) -> SuggestionResponse:
    as_of = _now(settings, request.as_of)
    try:
        booking = repository.get_booking(request.booking_id)
        if booking is None:
            raise HTTPException(status_code=404, detail=f"Booking {request.booking_id} not found.")
        flights = repository.flights_for_route(booking.origin_airport, booking.destination_airport)
    except DependencyUnavailable as exc:
        raise _unavailable(exc) from exc
    try:
        result = build_suggestion(booking, flights, request, as_of)
    except InvalidRequest as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    result.explanation = explain(result, settings)
    return result


# ---- agent rebooking page -------------------------------------------------------
# One suggestion per booking. The flights are chosen by the deterministic rules; the
# OpenRouter model writes the reason. Opening a booking returns the rules' result at once,
# and the page asks for the reason separately, so the agent is never kept waiting on the
# model to see the flight, the seats and the waiver status.

REASON_CACHE_SIZE = 512
_reasons: OrderedDict[str, Explanation] = OrderedDict()  # model wording per suggestion
_reason_locks: dict[str, threading.Lock] = {}
_reason_locks_guard = threading.Lock()


def _reason(result: SuggestionResponse, settings: Settings) -> Explanation:
    """The model's wording for this exact suggestion. Written once: a second request for the
    same suggestion waits for the first instead of calling the model again."""
    key = result.model_dump_json(exclude={"explanation"})
    with _reason_locks_guard:
        lock = _reason_locks.setdefault(key, threading.Lock())
    with lock:
        reason = _reasons.get(key)
        if reason is None:
            reason = explain(result, settings)
            if reason.source == "openrouter":  # a fallback is not kept: the next request asks the model again
                _reasons[key] = reason
                while len(_reasons) > REASON_CACHE_SIZE:
                    _reasons.popitem(last=False)
    with _reason_locks_guard:
        _reason_locks.pop(key, None)
    return reason


def _waiting_flights(result: SuggestionResponse) -> list[WaitingFlight]:
    flights = result.options[0].flights if result.options else []
    return [WaitingFlight(**f.model_dump()) for f in flights]


def _booking_and_flights(repository, booking_id: str):
    booking = repository.get_booking(booking_id)
    if booking is None:
        raise HTTPException(status_code=404, detail=f"Booking {booking_id} not found.")
    return booking, repository.flights_for_route(booking.origin_airport, booking.destination_airport)


def _single(repository, booking_id: str, settings: Settings) -> SuggestionResponse:
    booking, flights = _booking_and_flights(repository, booking_id)
    return build_suggestion(booking, flights, SuggestionRequest(booking_id=booking_id), _now(settings), single=True)


@app.get("/waiting-bookings", response_model=WaitingList, dependencies=[ANY_REQUEST])
def waiting_bookings(repository=Depends(get_repository), settings: Settings = Depends(_settings)) -> WaitingList:
    """Every cancelled booking not yet confirmed, newest cancellation_time first."""
    as_of = _now(settings)
    try:
        bookings, flights = repository.waiting_bookings(), repository.all_flights()
    except DependencyUnavailable as exc:
        raise _unavailable(exc) from exc
    rows = []
    for booking in bookings:
        route = [f for f in flights if (f.origin_airport, f.destination_airport) == (booking.origin_airport, booking.destination_airport)]
        result = build_suggestion(booking, route, SuggestionRequest(booking_id=booking.booking_id), as_of, single=True)
        rows.append(
            WaitingBooking(
                **booking.model_dump(),
                suggestion_status=result.suggestion_status,
                suggested_flights=_waiting_flights(result),
            )
        )
    return WaitingList(as_of=as_of, bookings=rows)


@app.get(
    "/waiting-bookings/{booking_id}",
    response_model=SuggestionResponse,
    response_model_exclude_none=True,
    dependencies=[ANY_REQUEST],
)
def open_booking(
    booking_id: BookingId, repository=Depends(get_repository), settings: Settings = Depends(_settings)
) -> SuggestionResponse:
    """The booking's single suggestion from the rules. No model call, so it answers at once.
    The reason is included when the model has already written it for this suggestion."""
    try:
        result = _single(repository, booking_id, settings)
    except DependencyUnavailable as exc:
        raise _unavailable(exc) from exc
    result.explanation = _reasons.get(result.model_dump_json(exclude={"explanation"}))
    return result


@app.get(
    "/waiting-bookings/{booking_id}/reason",
    response_model=Explanation,
    response_model_exclude_none=True,
    dependencies=[ANY_REQUEST, MODEL_OR_WRITE],
)
def booking_reason(
    booking_id: BookingId, repository=Depends(get_repository), settings: Settings = Depends(_settings)
) -> Explanation:
    """The model's reason for the booking's suggestion (or the fallback text if it is unavailable)."""
    try:
        result = _single(repository, booking_id, settings)
    except DependencyUnavailable as exc:
        raise _unavailable(exc) from exc
    return _reason(result, settings)


@app.get(
    "/waiting-bookings/{booking_id}/together-flights",
    response_model=TogetherFlights,
    dependencies=[ANY_REQUEST],
)
def together_flights(
    booking_id: BookingId, repository=Depends(get_repository), settings: Settings = Depends(_settings)
) -> TogetherFlights:
    """Flights that pass the rules and have the whole party side by side, earliest first."""
    try:
        booking, flights = _booking_and_flights(repository, booking_id)
    except DependencyUnavailable as exc:
        raise _unavailable(exc) from exc
    together = flights_seating_party_together(booking, flights, _now(settings))
    return TogetherFlights(
        booking_id=booking_id,
        party_size=booking.party_size,
        flights=[TogetherFlight(**f.model_dump()) for f in together],
    )


def _apply_allocations(result: SuggestionResponse, request: ConfirmRequest) -> None:
    """Put the agent's named travelers on the suggested flights, or refuse with the reason."""
    flights = result.options[0].flights
    placed = {a.flight_no: a.travelers for a in request.allocations}
    if len(placed) != len(request.allocations) or set(placed) != {f.flight_no for f in flights}:
        raise HTTPException(status_code=422, detail="Allocations must name each suggested flight exactly once.")
    problems = matching.allocation_problems([(f.flight_no, f.seats_proposed, placed[f.flight_no]) for f in flights])
    if problems:
        raise HTTPException(status_code=422, detail=" ".join(problems))
    for flight in flights:
        flight.travelers = placed[flight.flight_no]
    result.options[0].allocation_status = "allocated"


@app.post(
    "/waiting-bookings/{booking_id}/confirm",
    response_model=Confirmation,
    status_code=201,
    dependencies=[ANY_REQUEST, MODEL_OR_WRITE],
)
def confirm_booking(
    booking_id: BookingId,
    request: ConfirmRequest | None = None,
    repository=Depends(get_repository),
    settings: Settings = Depends(_settings),
) -> Confirmation:
    """Record the agent's decision, with who travels on which flight when the agent supplies it.
    Nothing is booked, charged or sent."""
    try:
        if repository.is_confirmed(booking_id):
            raise HTTPException(status_code=409, detail=f"Booking {booking_id} is already confirmed.")
        result = _single(repository, booking_id, settings)  # rules re-run on current availability
        if not result.options:
            raise HTTPException(status_code=409, detail="No flight met the rules, so there is nothing to confirm.")
        result.explanation = _reasons.get(result.model_dump_json(exclude={"explanation"}))
        if request and request.allocations:
            _apply_allocations(result, request)
        repository.record_confirmation(booking_id, result.suggestion_status, result.model_dump(mode="json", exclude_none=True))
    except DependencyUnavailable as exc:
        raise _unavailable(exc) from exc
    return Confirmation(
        booking_id=booking_id, suggestion_status=result.suggestion_status, flights=_waiting_flights(result)
    )


@app.get("/confirmations", response_model=ConfirmationLog, dependencies=[ANY_REQUEST])
def confirmation_log(repository=Depends(get_repository)) -> ConfirmationLog:
    """Recorded confirmations, newest first. Each is an agent's decision, not a booking."""
    try:
        rows = repository.confirmations()
    except DependencyUnavailable as exc:
        raise _unavailable(exc) from exc
    records = []
    for row in rows:
        suggestion = row["suggestion"]
        options = suggestion.get("options") or [{}]
        records.append(
            ConfirmationRecord(
                **{k: suggestion["booking"][k] for k in ("lead_passenger_name", "party_size", "origin_airport", "destination_airport")},
                booking_id=row["booking_id"],
                suggestion_status=row["suggestion_status"],
                flights=options[0].get("flights", []),
                confirmed_at=row["confirmed_at"],
            )
        )
    return ConfirmationLog(confirmations=records)
