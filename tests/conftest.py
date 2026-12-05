from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app import security
from app.csv_loader import parse_bookings, parse_flights
from app.models import Booking, Flight, SuggestionRequest
from app.service import build_suggestion

DATA = Path(__file__).resolve().parent.parent / "data"
BOOKINGS = {b.booking_id: b for b in parse_bookings(DATA / "cancelled_bookings_denver_storm.csv").rows}
FLIGHTS = parse_flights(DATA / "flight_seat_availability.csv").rows

# A moment inside the waiver window, before the first flight in the data.
AS_OF = datetime(2026, 11, 18, 5, 0)

# The service answers only for its configured host names; the test client must use one.
BASE_URL = "http://127.0.0.1"


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    security.limiter.reset()


class CsvRepository:
    """The supplied CSVs behind the same interface as SupabaseRepository."""

    def __init__(self):
        self.recorded: dict[str, dict] = {}

    def ping(self) -> None:
        pass

    def waiting_bookings(self) -> list[Booking]:
        waiting = [b for b in BOOKINGS.values() if b.booking_id not in self.recorded]
        return sorted(waiting, key=lambda b: b.cancellation_time, reverse=True)

    def all_flights(self) -> list[Flight]:
        return list(FLIGHTS)

    def is_confirmed(self, booking_id: str) -> bool:
        return booking_id in self.recorded

    def record_confirmation(self, booking_id: str, suggestion_status: str, suggestion: dict) -> None:
        self.recorded[booking_id] = {
            "booking_id": booking_id,
            "confirmed_at": datetime.now(UTC).isoformat(),
            "suggestion_status": suggestion_status,
            "suggestion": suggestion,
        }

    def confirmations(self) -> list[dict]:
        return sorted(self.recorded.values(), key=lambda row: row["confirmed_at"], reverse=True)

    def get_booking(self, booking_id: str) -> Booking | None:
        return BOOKINGS.get(booking_id)

    def flights_for_route(self, origin: str, destination: str) -> list[Flight]:
        return [f for f in FLIGHTS if (f.origin_airport, f.destination_airport) == (origin, destination)]


def suggest(booking_id: str, as_of: datetime = AS_OF, flights: list[Flight] | None = None, **request):
    """Deterministic result for a real booking, against real or supplied flights."""
    booking = booking_id if isinstance(booking_id, Booking) else BOOKINGS[booking_id]
    if flights is None:
        flights = CsvRepository().flights_for_route(booking.origin_airport, booking.destination_airport)
    return build_suggestion(booking, flights, SuggestionRequest(booking_id=booking.booking_id, **request), as_of)


def make_flight(booking: Booking, flight_no: str, departure: datetime, seats: int, **overrides) -> Flight:
    values = dict(
        flight_no=flight_no,
        origin_airport=booking.origin_airport,
        destination_airport=booking.destination_airport,
        departure_datetime=departure,
        arrival_datetime=departure + timedelta(hours=2),
        aircraft_type="737-800",
        open_seats_total=seats,
        open_seats_adjacent_max=min(seats, 2),
        fare_class_open="Anytime",
        base_fare_usd="200.00",
        flight_status="scheduled",
        weather_risk_flag=False,
    )
    return Flight(**(values | overrides))


@pytest.fixture
def family():
    return [
        {"name": "Adult A", "type": "adult"},
        {"name": "Adult B", "type": "adult"},
        {"name": "Child A", "type": "child"},
        {"name": "Child B", "type": "child"},
    ]
