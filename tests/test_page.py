"""The agent rebooking page's endpoints, against handoff_acceptance_criteria.md."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import Settings
from app.models import SuggestionRequest
from app.service import build_suggestion
from tests.conftest import AS_OF, BOOKINGS, CsvRepository, make_flight


def settings(as_of="2026-11-18T05:00:00"):
    return Settings("", "", "", "test/model", 5, as_of)


@pytest.fixture
def client():
    repository = CsvRepository()
    main.app.dependency_overrides[main.repository_or_error] = lambda: repository
    main.app.dependency_overrides[main._settings] = settings
    main._reasons.clear()
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def single(booking, flights=None, as_of=AS_OF):
    if flights is None:
        flights = CsvRepository().flights_for_route(booking.origin_airport, booking.destination_airport)
    return build_suggestion(booking, flights, SuggestionRequest(booking_id=booking.booking_id), as_of, single=True)


def test_list_has_every_waiting_booking_newest_cancellation_first(client):
    rows = client.get("/waiting-bookings").json()["bookings"]
    assert len(rows) == 140
    times = [row["cancellation_time"] for row in rows]
    assert times == sorted(times, reverse=True)
    for field in ("booking_id", "lead_passenger_name", "party_size", "origin_airport",
                  "destination_airport", "earliest_acceptable_departure", "suggestion_status"):
        assert field in rows[0]
    assert {row["suggestion_status"] for row in rows} <= {"ready_to_confirm", "split_party_confirm", "no_option_found"}


def test_the_split_party_case_rosalind_will_open(client):
    # BKG-10050: party of 4, DEN-PHX. Best flight WN1028 has 7 open seats but only 3 side by side.
    body = client.get("/waiting-bookings/BKG-10050").json()
    assert body["suggestion_status"] == "split_party_confirm"
    assert len(body["options"]) == 1
    first, second = body["options"][0]["flights"]
    assert (first["flight_no"], first["seats_proposed"], first["open_seats_adjacent_max"]) == ("WN1028", 3, 3)
    assert first["includes_lead_passenger"] is True
    assert (second["flight_no"], second["seats_proposed"]) == ("WN1056", 1)
    assert second["departure_datetime"] == "2026-11-19T13:25:00"
    assert second["flight_status"] != "cancelled" and second["open_seats_total"] >= 1
    assert body["booking"]["waiver_eligible"] is True
    assert body["explanation"]["option_explanations"]["OPT-1"]  # the reason shown on the page


def test_every_single_suggestion_follows_the_rules():
    for booking in BOOKINGS.values():
        result = single(booking)
        assert len(result.options) <= 1
        for option in result.options:
            assert sum(f.seats_proposed for f in option.flights) == booking.party_size
            assert sum(f.includes_lead_passenger for f in option.flights) == 1
            for f in option.flights:
                assert f.seats_proposed <= f.open_seats_total
                assert f.flight_status != "cancelled"
                assert f.departure_datetime >= booking.earliest_acceptable_departure
            if result.suggestion_status == "ready_to_confirm":
                assert option.flights[0].open_seats_total >= booking.party_size
            else:  # split: the group on the first flight sits side by side
                assert option.flights[0].seats_proposed <= option.flights[0].open_seats_adjacent_max


def test_whole_party_side_by_side_is_ready_to_confirm():
    result = single(BOOKINGS["BKG-10001"])  # party of 2; WN1028 has 3 side by side
    assert result.suggestion_status == "ready_to_confirm"
    assert [f.flight_no for f in result.options[0].flights] == ["WN1028"]


def test_no_flight_with_enough_seats_falls_back_to_a_seat_count_split():
    booking = BOOKINGS["BKG-10050"]
    flights = [make_flight(booking, "WN9020", datetime(2026, 11, 18, 10), 3),
               make_flight(booking, "WN9021", datetime(2026, 11, 18, 15), 1)]
    result = single(booking, flights)
    assert result.suggestion_status == "split_party_confirm"
    assert [(f.flight_no, f.seats_proposed) for f in result.options[0].flights] == [("WN9020", 3), ("WN9021", 1)]


def test_no_option_found_still_opens_and_says_why(client):
    main.app.dependency_overrides[main._settings] = lambda: settings("2026-11-21T23:00:00")  # every flight has left
    body = client.get("/waiting-bookings/BKG-10050").json()
    assert body["suggestion_status"] == "no_option_found" and body["options"] == []
    assert "No feasible option" in body["unresolved_reasons"][0]
    assert body["explanation"]["summary"]
    assert client.post("/waiting-bookings/BKG-10050/confirm").status_code == 409


def test_out_of_scope_request_is_no_option_found_with_the_reason(client):
    main.app.dependency_overrides[main._settings] = lambda: settings("2026-12-18T10:00:00")
    body = client.get("/waiting-bookings/BKG-10050").json()
    assert body["suggestion_status"] == "no_option_found"
    assert "after 23 November 2026" in body["escalation_reasons"][0]


def test_confirm_records_the_decision_and_the_booking_leaves_the_list(client):
    response = client.post("/waiting-bookings/BKG-10050/confirm")
    assert response.status_code == 201
    assert response.json()["suggestion_status"] == "split_party_confirm"
    assert [f["flight_no"] for f in response.json()["flights"]] == ["WN1028", "WN1056"]
    ids = [row["booking_id"] for row in client.get("/waiting-bookings").json()["bookings"]]
    assert "BKG-10050" not in ids and len(ids) == 139
    assert client.post("/waiting-bookings/BKG-10050/confirm").status_code == 409  # never twice


def test_nothing_is_confirmed_automatically(client):
    client.get("/waiting-bookings")
    client.get("/waiting-bookings/BKG-10050")
    assert len(client.get("/waiting-bookings").json()["bookings"]) == 140


def test_unknown_booking_is_404(client):
    assert client.get("/waiting-bookings/BKG-99999").status_code == 404
    assert client.post("/waiting-bookings/BKG-99999/confirm").status_code == 404
