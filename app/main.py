from datetime import datetime
from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException

from app.config import Settings, get_settings
from app.explain import explain
from app.models import SuggestionRequest, SuggestionResponse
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


@app.post("/rebooking-suggestions", response_model=SuggestionResponse, response_model_exclude_none=True)
def rebooking_suggestions(
    request: SuggestionRequest,
    repository=Depends(get_repository),
    settings: Settings = Depends(_settings),
) -> SuggestionResponse:
    # Naive wall-clock, like the CSV datetimes (which carry no time zone).
    as_of = (request.as_of or datetime.now()).replace(tzinfo=None)
    try:
        booking = repository.get_booking(request.booking_id)
        if booking is None:
            raise HTTPException(status_code=404, detail=f"Booking {request.booking_id} not found.")
        flights = repository.flights_for_route(booking.origin_airport, booking.destination_airport)
    except DependencyUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    try:
        result = build_suggestion(booking, flights, request, as_of)
    except InvalidRequest as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    result.explanation = explain(result, settings)
    return result
