"""Deterministic rules, exercised with the supplied bookings and flights."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from app.models import REQUIRES_VERIFICATION
from app.service import InvalidRequest
from tests.conftest import AS_OF, BOOKINGS, make_flight, suggest


def flight_nos(result):
    return [[f.flight_no for f in o.flights] for o in result.options]


def excluded(result):
    return {e.flight_no: " ".join(e.reasons) for e in result.excluded_flights}


# ---- eligibility and fare treatment ------------------------------------------


def test_eligible_booking_keeps_fare_and_gets_documentation_line():
    result = suggest("BKG-10001")  # 2 pax DEN-PHX, Wanna Get Away, USD 418.60, eligible
    assert result.status == "proposals_ready" and result.route_to == "agent"
    fare = result.options[0].fare_treatment
    assert fare.basis == "storm_waiver"
    assert fare.original_fare_paid_usd == Decimal("418.60")
    assert fare.fare_difference_collected_usd == fare.fare_difference_refunded_usd == 0
    assert fare.change_fee_usd == fare.same_day_change_charge_usd == 0
    assert fare.indicative_additional_fare_usd is None
    for option in result.options:
        for flight in option.flights:
            assert flight.waiver_documentation_line == "STORM WAIVER DEN NOV26 BKG-10001"
    # The data has no confirmation-number column: the assumption is flagged, not hidden.
    assert any("confirmation number" in item for item in result.missing_information)


def test_agent_supplied_confirmation_number_is_used():
    result = suggest("BKG-10001", original_confirmation_number="ABC123")
    assert result.options[0].flights[0].waiver_documentation_line == "STORM WAIVER DEN NOV26 ABC123"
    assert not any("confirmation number" in item for item in result.missing_information)


def test_eligible_fare_ignores_open_fare_class_and_price():
    booking = BOOKINGS["BKG-10013"]  # 1 pax, Wanna Get Away, USD 118.40
    pricey = make_flight(booking, "WN9001", datetime(2026, 11, 19, 9), 3,
                         fare_class_open="Business Select", base_fare_usd="900.00")
    fare = suggest(booking, flights=[pricey]).options[0].fare_treatment
    assert fare.original_fare_paid_usd == Decimal("118.40")
    assert fare.fare_difference_collected_usd == 0
    assert "Wanna Get Away benefits" in fare.summary


def test_non_eligible_is_not_rejected_or_escalated():
    result = suggest("BKG-10029")  # 2 pax DEN-STL, Wanna Get Away, USD 312.40, waiver_eligible = false
    assert result.booking.waiver_eligible is False
    assert result.status == "proposals_ready" and result.route_to == "agent"
    assert result.escalation_reasons == []
    assert result.options


def test_non_eligible_uses_original_fare_rules_and_no_documentation_line():
    result = suggest("BKG-10029")
    first = result.options[0]
    assert [f.flight_no for f in first.flights] == ["WN1022"]  # 2 x USD 169.00 open fare
    fare = first.fare_treatment
    assert fare.basis == "original_fare_class_rules"
    assert fare.fare_difference_rule == "Collected if the open fare on the new flight is higher"
    assert fare.indicative_open_fare_total_usd == Decimal("338.00")
    assert fare.indicative_additional_fare_usd == Decimal("25.60")
    assert fare.additional_fare_status == REQUIRES_VERIFICATION
    assert fare.fare_difference_collected_usd is None  # nothing is asserted as final
    assert all(f.waiver_documentation_line is None for o in result.options for f in o.flights)
    assert any("explicit confirmation of any additional fare" in c for c in result.required_confirmations)
    assert {c["clause"] for c in result.bulletin_clauses} >= {"4.1", "4.2", "4.4"}


def test_non_eligible_lower_open_fare_shows_no_additional_fare_and_no_refund_figure():
    result = suggest("BKG-10007")  # Business Select USD 1180.00; LAS-DEN open fares are lower
    fare = result.options[0].fare_treatment
    assert fare.indicative_additional_fare_usd == 0
    assert fare.fare_difference_refunded_usd is None
    assert fare.refund_rule == "Refundable per standard rules"
    assert any("standard fare rules were not supplied" in v for v in fare.requires_verification)


def test_unknown_fare_class_requires_verification():
    booking = BOOKINGS["BKG-10029"].model_copy(update={"fare_class": "Mystery Fare"})
    fare = suggest(booking).options[0].fare_treatment
    assert fare.additional_fare_status == REQUIRES_VERIFICATION
    assert fare.indicative_additional_fare_usd is None


def test_loyalty_tier_does_not_change_fare_treatment():
    for booking_id in ("BKG-10017", "BKG-10007"):  # eligible A-List Preferred; non-eligible A-List Preferred
        booking = BOOKINGS[booking_id]
        plain = booking.model_copy(update={"loyalty_tier": "None"})
        assert suggest(booking).options[0].fare_treatment == suggest(plain).options[0].fare_treatment


def test_waiver_flag_is_never_reassessed():
    # Same booking, only the flag flipped: the route and dates would otherwise look "eligible".
    flipped = BOOKINGS["BKG-10001"].model_copy(update={"waiver_eligible": False})
    result = suggest(flipped)
    assert result.options[0].fare_treatment.basis == "original_fare_class_rules"
    assert result.options[0].flights[0].waiver_documentation_line is None


# ---- flight filtering --------------------------------------------------------


def test_cancelled_flights_are_excluded_and_delayed_are_usable():
    result = suggest("BKG-10022")  # 1 pax DEN-BWI from 18 Nov 06:00
    assert "cancelled" in excluded(result)["WN1005"]
    assert "WN1005" not in sum(flight_nos(result), [])
    # WN1045 is delayed with 2 open seats: allowed by 2.3, and flagged.
    option = next(o for o in result.options if o.flights[0].flight_no == "WN1045")
    assert any("delayed" in w for w in option.warnings)


def test_earliest_acceptable_departure_is_inclusive():
    result = suggest("BKG-10007")  # earliest 18 Nov 07:30; WN1032 departs exactly 07:30
    assert "WN1032" in sum(flight_nos(result), [])


def test_flights_before_earliest_acceptable_departure_are_not_offered():
    result = suggest("BKG-10029")  # earliest 18 Nov 09:30; WN1011 departs 08:45 with 5 open seats
    assert "earliest_acceptable_departure" in excluded(result)["WN1011"]
    assert all(
        f.departure_datetime >= result.booking.earliest_acceptable_departure
        for o in result.options for f in o.flights
    )


def test_only_the_original_airport_pair_is_used():
    booking = BOOKINGS["BKG-10001"]  # DEN-PHX
    other = make_flight(booking, "WN9002", datetime(2026, 11, 18, 13), 9, destination_airport="LAS")
    result = suggest(booking, flights=[other])
    assert result.status == "unresolved"
    assert "airport pair" in excluded(result)["WN9002"]


def test_insufficient_seats_and_zero_seats():
    result = suggest("BKG-10003")  # 4 pax DEN-MCO from 18 Nov 08:00
    reasons = excluded(result)
    assert reasons["WN1012"] == "no open seats"
    assert "only 1 open seat(s) for a party of 4" in reasons["WN1067"]
    for option in result.options:
        if option.type == "whole_party":
            assert option.flights[0].open_seats_total >= 4


def test_whole_party_options_come_first_then_earliest():
    result = suggest("BKG-10003")
    assert [o.type for o in result.options] == ["whole_party", "whole_party", "split"]
    assert flight_nos(result)[0] == ["WN1092"]  # earliest flight with 4 open seats
    assert [o.rank for o in result.options] == [1, 2, 3]


def test_adjacency_indicated_ranks_first_but_is_never_confirmed():
    booking = BOOKINGS["BKG-10003"]
    early = make_flight(booking, "WN9003", datetime(2026, 11, 19, 8), 4, open_seats_adjacent_max=1)
    later = make_flight(booking, "WN9004", datetime(2026, 11, 19, 12), 4, open_seats_adjacent_max=4)
    result = suggest(booking, flights=[early, later])
    assert flight_nos(result) == [["WN9004"], ["WN9003"]]
    assert result.options[0].seating.status == "requires_agent_verification"
    assert any("Seat map" in item for item in result.missing_information)


# ---- travel window and Revenue Management routing ----------------------------


@pytest.mark.parametrize(
    "departure, offered",
    [
        (datetime(2026, 11, 18, 0, 0), True),
        (datetime(2026, 11, 23, 23, 59), True),
        (datetime(2026, 11, 24, 0, 0), False),
    ],
)
def test_window_boundaries_for_eligible_bookings(departure, offered):
    booking = BOOKINGS["BKG-10013"].model_copy(update={"earliest_acceptable_departure": datetime(2026, 11, 17)})
    result = suggest(booking, as_of=datetime(2026, 11, 17, 12), flights=[make_flight(booking, "WN9005", departure, 2)])
    assert bool(result.options) is offered
    if not offered:
        assert "travel window (2.1)" in excluded(result)["WN9005"]


def test_flight_before_window_start_is_not_offered():
    booking = BOOKINGS["BKG-10013"].model_copy(update={"earliest_acceptable_departure": datetime(2026, 11, 17)})
    early = make_flight(booking, "WN9006", datetime(2026, 11, 17, 23, 59), 2)
    result = suggest(booking, as_of=datetime(2026, 11, 17, 12), flights=[early])
    assert result.status == "unresolved"


def test_window_does_not_bind_non_covered_bookings():
    booking = BOOKINGS["BKG-10029"]  # waiver_eligible = false: only 2.2-2.4 apply (4.3)
    late = make_flight(booking, "WN9007", datetime(2026, 11, 25, 10), 2)
    assert flight_nos(suggest(booking, flights=[late])) == [["WN9007"]]


def test_request_on_23_november_is_processed_and_on_24_goes_to_revenue_management():
    booking = BOOKINGS["BKG-10013"]
    last_day = make_flight(booking, "WN9008", datetime(2026, 11, 23, 22), 2)
    assert suggest(booking, as_of=datetime(2026, 11, 23, 9), flights=[last_day]).status == "proposals_ready"

    late = suggest(booking, as_of=datetime(2026, 11, 24, 0, 1), flights=[last_day])
    assert late.status == "revenue_management_review" and late.route_to == "revenue_management"
    assert late.options == []
    assert "2.5" in late.escalation_reasons[0]


def test_requested_date_outside_window_goes_to_revenue_management():
    result = suggest("BKG-10001", requested_departure_date=date(2026, 11, 24))
    assert result.status == "revenue_management_review" and result.options == []


def test_requested_date_inside_window_limits_the_flights():
    result = suggest("BKG-10001", requested_departure_date=date(2026, 11, 19))
    assert result.options
    assert all(f.departure_datetime.date() == date(2026, 11, 19) for o in result.options for f in o.flights)


@pytest.mark.parametrize("booking_id, clause", [("BKG-10002", "2.5"), ("BKG-10029", "4.3")])
def test_alternate_airport_request_goes_to_revenue_management(booking_id, clause):
    result = suggest(booking_id, requested_destination_airport="HOU")
    assert result.status == "revenue_management_review" and result.route_to == "revenue_management"
    assert result.options == []
    assert clause in result.escalation_reasons[0]


def test_departed_flights_are_not_offered():
    result = suggest("BKG-10001", as_of=datetime(2026, 11, 19, 12))
    assert all(f.departure_datetime > datetime(2026, 11, 19, 12) for o in result.options for f in o.flights)


# ---- families and split parties ----------------------------------------------


def test_without_passenger_details_split_shows_counts_and_asks_for_details():
    result = suggest("BKG-10018")  # "Two children in party of 4." - the note is not parsed
    split = result.options[-1]
    assert split.type == "split"
    assert [(f.flight_no, f.seats_proposed) for f in split.flights] == [("WN1027", 3), ("WN1052", 1)]
    assert split.allocation_status == "requires_passenger_details"
    assert all(f.travelers is None for f in split.flights)
    assert any("Passenger details" in item for item in result.missing_information)


def test_two_adults_two_children_three_seats(family):
    # The spec's example, on real inventory: 3 open seats on WN1027, then WN1052.
    result = suggest("BKG-10018", passengers=family)
    split = result.options[-1]
    first, second = split.flights
    assert first.flight_no == "WN1027" and second.flight_no == "WN1052"
    assert sorted(p.name for p in first.travelers) == ["Adult A", "Child A", "Child B"]
    assert [p.name for p in second.travelers] == ["Adult B"]
    assert split.allocation_status == "allocated"
    assert any("family's acceptance" in w for w in split.warnings)
    # 3.5 / 3.6: same treatment and the same documentation line on each flight.
    assert first.waiver_documentation_line == second.waiver_documentation_line == "STORM WAIVER DEN NOV26 BKG-10018"
    assert "3.5" in split.fare_treatment.clauses


def test_child_and_elderly_traveler_stay_with_another_adult():
    booking = BOOKINGS["BKG-10018"]
    party = [
        {"name": "Adult A", "type": "adult"},
        {"name": "Adult B", "type": "adult"},
        {"name": "Grandparent", "type": "elderly"},
        {"name": "Child", "type": "child"},
    ]
    flights = [
        make_flight(booking, "WN9010", datetime(2026, 11, 18, 10), 1),
        make_flight(booking, "WN9011", datetime(2026, 11, 18, 15), 3),
    ]
    split = suggest(booking, flights=flights, passengers=party).options[0]
    by_flight = {f.flight_no: sorted(p.name for p in f.travelers) for f in split.flights}
    assert by_flight == {"WN9010": ["Adult B"], "WN9011": ["Adult A", "Child", "Grandparent"]}


def test_no_split_that_protects_the_children_is_unresolved(family):
    booking = BOOKINGS["BKG-10018"]
    flights = [  # 4 seats in total, but never 3 on one flight
        make_flight(booking, "WN9012", datetime(2026, 11, 18, 10), 2),
        make_flight(booking, "WN9013", datetime(2026, 11, 18, 15), 2),
    ]
    result = suggest(booking, flights=flights, passengers=family)
    assert result.status == "unresolved" and result.route_to == "agent"
    assert result.options == []
    assert "responsible adult" in result.unresolved_reasons[0]


def test_child_is_never_assigned_without_a_responsible_adult():
    booking = BOOKINGS["BKG-10001"]  # party of 2
    party = [{"name": "Child", "type": "child"}, {"name": "Grandparent", "type": "elderly"}]
    result = suggest(booking, passengers=party)
    assert result.status == "unresolved" and result.options == []


def test_every_split_flight_passes_every_check_and_no_seat_is_used_twice():
    for booking in BOOKINGS.values():
        result = suggest(booking)
        for option in result.options:
            numbers = [f.flight_no for f in option.flights]
            assert len(numbers) == len(set(numbers))
            assert sum(f.seats_proposed for f in option.flights) == booking.party_size
            for f in option.flights:
                assert 0 < f.seats_proposed <= f.open_seats_total
                assert (f.origin_airport, f.destination_airport) == (booking.origin_airport, booking.destination_airport)
                assert f.flight_status in ("scheduled", "delayed")
                assert f.departure_datetime >= booking.earliest_acceptable_departure
                assert date(2026, 11, 18) <= f.departure_datetime.date() <= date(2026, 11, 23)


def test_split_is_offered_only_when_it_leaves_before_the_first_whole_party_flight():
    result = suggest("BKG-10003")
    together = min(o.flights[0].departure_datetime for o in result.options if o.type == "whole_party")
    split = result.options[-1]
    assert all(f.departure_datetime < together for f in split.flights)


def test_no_feasible_option_is_unresolved():
    booking = BOOKINGS["BKG-10008"]  # party of 6
    result = suggest(booking, flights=[make_flight(booking, "WN9014", datetime(2026, 11, 19, 9), 2)])
    assert result.status == "unresolved" and result.route_to == "agent"
    assert "No feasible option" in result.unresolved_reasons[0]


def test_passenger_list_must_match_party_size(family):
    with pytest.raises(InvalidRequest):
        suggest("BKG-10001", passengers=family)  # party of 2, four names


# ---- missing information -----------------------------------------------------


def test_missing_information_is_flagged_not_invented():
    result = suggest("BKG-10005")  # 3 pax, onward connection WN3055, "Two children in party."
    text = " ".join(result.missing_information)
    assert "WN3055" in text and "not in the data" in text
    assert "Passenger details" in text
    infant = " ".join(suggest("BKG-10003").missing_information)  # travels_with_infant = true
    assert "Infant" in infant


def test_agent_must_confirm_and_family_must_accept():
    confirmations = " ".join(suggest("BKG-10018").required_confirmations)
    assert "Recheck live availability" in confirmations
    assert "accept the itinerary and any split" in confirmations
