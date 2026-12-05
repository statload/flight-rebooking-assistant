"""The agent rebooking page's endpoints, against handoff_acceptance_criteria.md."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import Settings
from app.explain import fallback
from app.models import Explanation, SuggestionRequest
from app.repository import SupabaseRepository
from app.service import build_suggestion
from tests.conftest import AS_OF, BASE_URL, BOOKINGS, CsvRepository, make_flight


def settings(as_of="2026-11-18T05:00:00"):
    return Settings("", "", "", "test/model", 5, as_of)


@pytest.fixture
def repository():
    return CsvRepository()


@pytest.fixture
def client(repository):
    main.app.dependency_overrides[main.repository_or_error] = lambda: repository
    main.app.dependency_overrides[main._settings] = settings
    main._reasons.clear()
    yield TestClient(main.app, base_url=BASE_URL)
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
    reason = client.get("/waiting-bookings/BKG-10050/reason").json()
    assert reason["option_explanations"]["OPT-1"]  # the reason shown on the page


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
    assert client.get("/waiting-bookings/BKG-10050/reason").json()["summary"]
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


def model_reason(result, text="Written by the model."):
    return Explanation(source="openrouter", summary=text, option_explanations={"OPT-1": text}, booking_note="-", customer_notification_draft="-")


def test_opening_a_booking_does_not_wait_for_the_model(client, monkeypatch):
    calls = []
    monkeypatch.setattr(main, "explain", lambda result, settings: calls.append(1) or model_reason(result))
    assert "explanation" not in client.get("/waiting-bookings/BKG-10050").json()
    assert calls == []
    client.get("/waiting-bookings/BKG-10050/reason")
    client.get("/waiting-bookings/BKG-10050/reason")
    assert calls == [1]  # written once, then reused
    assert client.get("/waiting-bookings/BKG-10050").json()["explanation"]["summary"] == "Written by the model."


def test_a_fallback_reason_is_not_kept_so_the_model_is_asked_again(client, monkeypatch):
    answers = [fallback, model_reason]
    monkeypatch.setattr(main, "explain", lambda result, settings: answers.pop(0)(result, "OpenRouter request failed"))
    assert client.get("/waiting-bookings/BKG-10050/reason").json()["source"] == "fallback"
    assert client.get("/waiting-bookings/BKG-10050/reason").json()["source"] == "openrouter"


def test_together_flights_seat_the_whole_party_side_by_side(client):
    body = client.get("/waiting-bookings/BKG-10050/together-flights").json()
    booking = BOOKINGS["BKG-10050"]
    assert body["party_size"] == 4
    for flight in body["flights"]:
        assert flight["open_seats_adjacent_max"] >= 4
        assert flight["flight_status"] != "cancelled"
        assert datetime.fromisoformat(flight["departure_datetime"]) >= booking.earliest_acceptable_departure
    times = [flight["departure_datetime"] for flight in body["flights"]]
    assert times == sorted(times) and "WN1028" not in [f["flight_no"] for f in body["flights"]]


def test_confirmation_log_lists_recorded_decisions(client):
    assert client.get("/confirmations").json() == {"confirmations": []}
    client.post("/waiting-bookings/BKG-10050/confirm")
    (record,) = client.get("/confirmations").json()["confirmations"]
    assert record["booking_id"] == "BKG-10050" and record["suggestion_status"] == "split_party_confirm"
    assert record["party_size"] == 4 and record["confirmed_at"]
    assert [(f["flight_no"], f["seats_proposed"]) for f in record["flights"]] == [("WN1028", 3), ("WN1056", 1)]


def allocation(first, second):
    return {"allocations": [{"flight_no": "WN1028", "travelers": first}, {"flight_no": "WN1056", "travelers": second}]}


def test_confirm_records_who_travels_on_each_flight(client, repository, family):
    adult_a, adult_b, child_a, child_b = family
    response = client.post("/waiting-bookings/BKG-10050/confirm", json=allocation([adult_a, child_a, child_b], [adult_b]))
    assert response.status_code == 201
    saved = repository.recorded["BKG-10050"]["suggestion"]["options"][0]
    assert saved["allocation_status"] == "allocated"
    assert [[t["name"] for t in f["travelers"]] for f in saved["flights"]] == [["Adult A", "Child A", "Child B"], ["Adult B"]]


def test_an_unsafe_or_incomplete_allocation_is_refused_and_nothing_is_recorded(client, family):
    adult_a, adult_b, child_a, child_b = family
    cases = [
        allocation([adult_a, adult_b, child_a], [child_b]),  # a child alone
        allocation([adult_a, child_a], [adult_b, child_b]),  # wrong counts, children apart
        allocation([adult_a, child_a, child_b], [adult_a]),  # the same traveler twice
        {"allocations": [{"flight_no": "WN1028", "travelers": [adult_a, child_a, child_b]}]},  # a flight missing
    ]
    for body in cases:
        assert client.post("/waiting-bookings/BKG-10050/confirm", json=body).status_code == 422
    assert len(client.get("/waiting-bookings").json()["bookings"]) == 140


# ---- limits and headers ------------------------------------------------------


def test_malformed_booking_id_is_rejected_before_any_lookup(client):
    assert client.get("/waiting-bookings/BKG-1%27%20OR%201=1").status_code == 422
    assert client.post("/waiting-bookings/not-a-booking/confirm").status_code == 422


def test_model_endpoints_are_rate_limited(client):
    main.app.dependency_overrides[main._settings] = lambda: Settings("", "", "", "test/model", 5, "2026-11-18T05:00:00", model_rate_limit_per_minute=2)
    statuses = [client.get("/waiting-bookings/BKG-10050/reason").status_code for _ in range(3)]
    assert statuses == [200, 200, 429]
    limited = client.get("/waiting-bookings/BKG-10050/reason")
    assert int(limited.headers["retry-after"]) > 0
    assert client.get("/waiting-bookings/BKG-10050").status_code == 200  # reads keep their own budget


def test_unknown_host_is_refused(client):
    assert client.get("/health", headers={"host": "attacker.example"}).status_code == 400


def test_responses_carry_security_headers(client):
    headers = client.get("/health").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in headers["content-security-policy"]


def test_supabase_errors_do_not_reach_the_client(client, caplog):
    class FailingQuery:
        def execute(self):
            raise RuntimeError("connection to db.secret-project.supabase.co refused")

    repository = SupabaseRepository.__new__(SupabaseRepository)  # no client needed for _rows
    repository.waiting_bookings = lambda: repository._rows(FailingQuery())
    main.app.dependency_overrides[main.repository_or_error] = lambda: repository
    response = client.get("/waiting-bookings")
    assert response.status_code == 503
    assert "secret-project" not in response.text
    assert "secret-project" in caplog.text
