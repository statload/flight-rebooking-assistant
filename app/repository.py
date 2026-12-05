"""Supabase access: the two supplied tables and the agents' recorded confirmations."""

import logging

from app.config import Settings
from app.models import Booking, Flight

BOOKINGS_TABLE = "cancelled_bookings"
FLIGHTS_TABLE = "flight_seat_availability"
CONFIRMATIONS_TABLE = "rebooking_confirmations"

log = logging.getLogger(__name__)


class DependencyUnavailable(Exception):
    """Supabase is not configured or could not be reached."""


def create_supabase_client(settings: Settings):
    if not (settings.supabase_url and settings.supabase_service_role_key):
        raise DependencyUnavailable("Supabase is not configured: set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.")
    from supabase import create_client

    try:
        return create_client(settings.supabase_url, settings.supabase_service_role_key)
    except Exception as exc:
        raise DependencyUnavailable(f"Supabase client could not be created: {type(exc).__name__}") from exc


class SupabaseRepository:
    def __init__(self, settings: Settings):
        self._client = create_supabase_client(settings)

    def _rows(self, query) -> list[dict]:
        try:
            return query.execute().data
        except Exception as exc:  # network, auth, missing table...
            # The driver's message can name the project and the query; it stays in the log.
            log.exception("Supabase query failed")
            raise DependencyUnavailable("Supabase query failed. See the service log.") from exc

    def ping(self) -> None:
        self._rows(self._client.table(BOOKINGS_TABLE).select("booking_id").limit(1))

    def get_booking(self, booking_id: str) -> Booking | None:
        rows = self._rows(self._client.table(BOOKINGS_TABLE).select("*").eq("booking_id", booking_id).limit(1))
        return Booking(**rows[0]) if rows else None

    def flights_for_route(self, origin: str, destination: str) -> list[Flight]:
        """Only the booking's own airport pair is ever read (2.2)."""
        rows = self._rows(
            self._client.table(FLIGHTS_TABLE)
            .select("*")
            .eq("origin_airport", origin)
            .eq("destination_airport", destination)
            .order("departure_datetime")
        )
        return [Flight(**row) for row in rows]

    # ---- agent page ----------------------------------------------------------

    def waiting_bookings(self) -> list[Booking]:
        """Bookings with no recorded confirmation, newest cancellation first."""
        confirmed = {row["booking_id"] for row in self._rows(self._client.table(CONFIRMATIONS_TABLE).select("booking_id"))}
        rows = self._rows(self._client.table(BOOKINGS_TABLE).select("*").order("cancellation_time", desc=True))
        return [Booking(**row) for row in rows if row["booking_id"] not in confirmed]

    def all_flights(self) -> list[Flight]:
        return [Flight(**row) for row in self._rows(self._client.table(FLIGHTS_TABLE).select("*"))]

    def is_confirmed(self, booking_id: str) -> bool:
        query = self._client.table(CONFIRMATIONS_TABLE).select("booking_id").eq("booking_id", booking_id)
        return bool(self._rows(query))

    def confirmations(self) -> list[dict]:
        """Recorded confirmations, newest first, each with the suggestion as the agent saw it."""
        return self._rows(
            self._client.table(CONFIRMATIONS_TABLE)
            .select("booking_id, confirmed_at, suggestion_status, suggestion")
            .order("confirmed_at", desc=True)
        )

    def record_confirmation(self, booking_id: str, suggestion_status: str, suggestion: dict) -> None:
        self._rows(
            self._client.table(CONFIRMATIONS_TABLE).insert(
                {"booking_id": booking_id, "suggestion_status": suggestion_status, "suggestion": suggestion}
            )
        )
