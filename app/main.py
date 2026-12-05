from datetime import datetime
from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException

from app.config import Settings, get_settings
from app.explain import explain
from app.models import (
    Confirmation,
    Explanation,
    SuggestionRequest,
    SuggestionResponse,
    WaitingBooking,
    WaitingFlight,
    WaitingList,
)
from app.repository import DependencyUnavailable, SupabaseRepository
from app.service import InvalidRequest, build_suggestion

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


def repository_or_error() -> SupabaseRepository | str:
    try:
        return _repository()
    except DependencyUnavailable as exc:
        return str(exc)


def get_repository(found=Depends(repository_or_error)):
    if isinstance(found, str):
        raise HTTPException(status_code=503, detail=found)
    return found


@app.get("/health")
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


@app.post("/rebooking-suggestions", response_model=SuggestionResponse, response_model_exclude_none=True)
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
# OpenRouter model writes the reason shown when a booking is opened.

_reasons: dict[str, Explanation] = {}  # model wording per suggestion, so reopening is instant


def _waiting_flights(result: SuggestionResponse) -> list[WaitingFlight]:
    flights = result.options[0].flights if result.options else []
    return [WaitingFlight(**f.model_dump()) for f in flights]


def _single(repository, booking_id: str, settings: Settings) -> SuggestionResponse:
    booking = repository.get_booking(booking_id)
    if booking is None:
        raise HTTPException(status_code=404, detail=f"Booking {booking_id} not found.")
    flights = repository.flights_for_route(booking.origin_airport, booking.destination_airport)
    return build_suggestion(booking, flights, SuggestionRequest(booking_id=booking_id), _now(settings), single=True)


@app.get("/waiting-bookings", response_model=WaitingList)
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


@app.get("/waiting-bookings/{booking_id}", response_model=SuggestionResponse, response_model_exclude_none=True)
def open_booking(
    booking_id: str, repository=Depends(get_repository), settings: Settings = Depends(_settings)
) -> SuggestionResponse:
    """The booking's single suggestion with the model's reason."""
    try:
        result = _single(repository, booking_id, settings)
    except DependencyUnavailable as exc:
        raise _unavailable(exc) from exc
    key = result.model_dump_json()
    if key not in _reasons:
        _reasons[key] = explain(result, settings)
    result.explanation = _reasons[key]
    return result


@app.post("/waiting-bookings/{booking_id}/confirm", response_model=Confirmation, status_code=201)
def confirm_booking(
    booking_id: str, repository=Depends(get_repository), settings: Settings = Depends(_settings)
) -> Confirmation:
    """Record the agent's decision. Nothing is booked, charged or sent."""
    try:
        if repository.is_confirmed(booking_id):
            raise HTTPException(status_code=409, detail=f"Booking {booking_id} is already confirmed.")
        result = _single(repository, booking_id, settings)  # rules re-run on current availability
        if not result.options:
            raise HTTPException(status_code=409, detail="No flight met the rules, so there is nothing to confirm.")
        key = result.model_dump_json()
        result.explanation = _reasons.get(key)
        repository.record_confirmation(booking_id, result.suggestion_status, result.model_dump(mode="json", exclude_none=True))
    except DependencyUnavailable as exc:
        raise _unavailable(exc) from exc
    return Confirmation(
        booking_id=booking_id, suggestion_status=result.suggestion_status, flights=_waiting_flights(result)
    )
