import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import Settings
from app.csv_loader import parse_bookings, parse_flights
from app.repository import DependencyUnavailable
from scripts.import_data import payload
from tests.conftest import BASE_URL, DATA, CsvRepository


@pytest.fixture
def client():
    main.app.dependency_overrides[main.repository_or_error] = CsvRepository
    main.app.dependency_overrides[main._settings] = lambda: Settings("", "", "", "test/model", 5)
    yield TestClient(main.app, base_url=BASE_URL)
    main.app.dependency_overrides.clear()


def post(client, **body):
    return client.post("/rebooking-suggestions", json={"as_of": "2026-11-18T05:00:00"} | body)


def test_health_ok(client):
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["supabase"]["status"] == "ok"
    assert body["openrouter"]["status"] == "not_configured"


def test_health_reports_unconfigured_supabase(client):
    main.app.dependency_overrides[main.repository_or_error] = lambda: "Supabase is not configured"
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "degraded"
    assert response.json()["supabase"]["status"] == "unavailable"


def test_suggestions_for_eligible_booking(client):
    response = post(client, booking_id="BKG-10001")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "proposals_ready" and body["route_to"] == "agent"
    assert body["booking"]["booking_id"] == "BKG-10001" and body["booking"]["waiver_eligible"] is True
    assert body["booking"]["fare_paid_usd"] == "418.60"
    option = body["options"][0]
    assert option["flights"][0]["waiver_documentation_line"] == "STORM WAIVER DEN NOV26 BKG-10001"
    assert option["fare_treatment"]["basis"] == "storm_waiver"
    assert body["explanation"]["source"] == "fallback"  # no OpenRouter key in tests
    for key in ("bulletin_clauses", "missing_information", "required_confirmations", "escalation_reasons", "disclaimer"):
        assert key in body


def test_suggestions_with_passengers(client, family):
    body = post(client, booking_id="BKG-10018", passengers=family).json()
    split = body["options"][-1]
    assert [p["name"] for p in split["flights"][1]["travelers"]] == ["Adult B"]


def test_unknown_booking_is_404(client):
    response = post(client, booking_id="BKG-99999")
    assert response.status_code == 404 and "BKG-99999" in response.json()["detail"]


def test_wrong_passenger_count_is_422(client, family):
    assert post(client, booking_id="BKG-10001", passengers=family).status_code == 422


def test_supabase_not_configured_is_503(client):
    main.app.dependency_overrides[main.repository_or_error] = lambda: "Supabase is not configured: set SUPABASE_URL"
    response = post(client, booking_id="BKG-10001")
    assert response.status_code == 503 and "SUPABASE_URL" in response.json()["detail"]


def test_supabase_failure_is_503(client):
    class Down(CsvRepository):
        def get_booking(self, booking_id):
            raise DependencyUnavailable("Supabase query failed: ConnectError")

    main.app.dependency_overrides[main.repository_or_error] = Down
    assert post(client, booking_id="BKG-10001").status_code == 503


def test_no_endpoint_can_book_charge_or_notify():
    routes = {(m, r.path) for r in main.app.routes for m in getattr(r, "methods", [])}
    assert {(m, p) for m, p in routes if not p.startswith(("/docs", "/openapi", "/redoc"))} == {
        ("GET", "/health"),
        ("POST", "/rebooking-suggestions"),
        ("GET", "/waiting-bookings"),
        ("GET", "/waiting-bookings/{booking_id}"),
        ("GET", "/waiting-bookings/{booking_id}/reason"),
        ("GET", "/waiting-bookings/{booking_id}/together-flights"),
        ("POST", "/waiting-bookings/{booking_id}/confirm"),  # records the agent's decision only
        ("GET", "/confirmations"),
    }


# ---- import ------------------------------------------------------------------


def test_csv_import_preserves_identifiers_original_values_and_flag():
    bookings = parse_bookings(DATA / "cancelled_bookings_denver_storm.csv")
    assert len(bookings.rows) == 140 and bookings.rejected == []
    rows = {row["booking_id"]: row for row in payload(bookings)}
    assert rows["BKG-10007"]["waiver_eligible"] is False
    assert rows["BKG-10001"]["waiver_eligible"] is True
    assert rows["BKG-10001"]["fare_paid_usd"] == "418.60"
    assert rows["BKG-10001"]["source_row"]["earliest_acceptable_departure"] == "2026-11-18T12:00:00"
    assert sum(not row["waiver_eligible"] for row in rows.values()) == 6


def test_truncated_flight_row_is_rejected_not_repaired():
    flights = parse_flights(DATA / "flight_seat_availability.csv")
    assert len(flights.rows) == 153
    assert len(flights.rejected) == 1 and "line 155" in flights.rejected[0]
    assert "WN1154" not in {f.flight_no for f in flights.rows}


def test_unexpected_columns_stop_the_import(tmp_path):
    bad = tmp_path / "bookings.csv"
    bad.write_text("booking_id,party_size\nBKG-1,2\n")
    with pytest.raises(ValueError, match="expected columns"):
        parse_bookings(bad)


def test_ambiguous_boolean_is_rejected(tmp_path):
    source = (DATA / "cancelled_bookings_denver_storm.csv").read_text().splitlines()
    bad = tmp_path / "bookings.csv"
    bad.write_text("\n".join([source[0], source[1].replace(",true,,true,", ",yes,,true,")]) + "\n")
    parsed = parse_bookings(bad)
    assert parsed.rows == [] and "waiver_eligible" in parsed.rejected[0]
