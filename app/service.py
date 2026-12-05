"""Builds the deterministic suggestion for one booking. Suggestion only: nothing is booked."""

from datetime import datetime

from app import matching
from app.fares import documentation_line, fare_treatment
from app.models import (
    Booking,
    BookingView,
    ExcludedFlight,
    Flight,
    FlightProposal,
    Option,
    Seating,
    SuggestionRequest,
    SuggestionResponse,
)
from app.policy import WINDOW_END, WINDOW_START, clauses


class InvalidRequest(ValueError):
    pass


def build_suggestion(
    booking: Booking,
    flights: list[Flight],
    request: SuggestionRequest,
    as_of: datetime,
    single: bool = False,
) -> SuggestionResponse:
    """`flights` are the availability rows for the booking's own airport pair.
    `single` returns exactly one suggestion and a suggestion_status, for the agent page."""
    response = _build(booking, flights, request, as_of, single)
    if single:
        response.suggestion_status = (
            "no_option_found"
            if not response.options
            else "split_party_confirm"
            if response.options[0].type == "split"
            else "ready_to_confirm"
        )
    return response


def flights_seating_party_together(booking: Booking, flights: list[Flight], as_of: datetime) -> list[Flight]:
    """Every flight that passes the rules and has the whole party side by side, earliest first.
    Shown beside a split suggestion so the agent can offer one flight before offering the split."""
    return sorted(
        (
            f
            for f in flights
            if not matching.flight_violations(booking, f, as_of) and f.open_seats_adjacent_max >= booking.party_size
        ),
        key=lambda f: f.departure_datetime,
    )


def _build(
    booking: Booking, flights: list[Flight], request: SuggestionRequest, as_of: datetime, single: bool
) -> SuggestionResponse:
    eligible = booking.waiver_eligible  # the decision; never reassessed (1.3-1.4)
    passengers = request.passengers
    if passengers is not None:
        if len(passengers) != booking.party_size:
            raise InvalidRequest(
                f"passengers has {len(passengers)} entries but the booking's party_size is {booking.party_size}"
            )
        if len({p.name for p in passengers}) != len(passengers):
            raise InvalidRequest("passenger names must be unique so each traveler can be named on a flight")

    response = SuggestionResponse(
        booking=BookingView(**booking.model_dump()),
        as_of=as_of,
        status="proposals_ready",
        route_to="agent",
        bulletin_clauses=clauses("1.3", "1.4")
        + (clauses("2.1", "2.2", "2.3", "2.4", "2.5") if eligible else clauses("2.2", "2.3", "2.4", "4.3")),
    )

    # ---- out-of-scope requests go to Revenue Management (2.5 / 4.3) ----------
    reasons = response.escalation_reasons
    asked_origin = (request.requested_origin_airport or booking.origin_airport).upper()
    asked_destination = (request.requested_destination_airport or booking.destination_airport).upper()
    if (asked_origin, asked_destination) != (booking.origin_airport, booking.destination_airport):
        reasons.append(
            f"Alternate-airport request ({asked_origin}-{asked_destination} instead of "
            f"{booking.origin_airport}-{booking.destination_airport}): "
            + ("out of scope under 2.2, Revenue Management review under 2.5." if eligible
               else "outside 2.2, Revenue Management review under 4.3.")
        )
    if eligible:
        if as_of.date() > WINDOW_END:
            reasons.append(f"Request made on {as_of.date()}, after 23 November 2026 (2.5).")
        requested = request.requested_departure_date
        if requested and not WINDOW_START <= requested <= WINDOW_END:
            reasons.append(f"Requested departure {requested} is outside 18-23 November 2026 (2.1, 2.5).")
        if booking.earliest_acceptable_departure.date() > WINDOW_END:
            reasons.append(
                "earliest_acceptable_departure is after 23 November 2026, so travel can only depart "
                "outside the window (2.1, 2.5)."
            )
    if reasons:
        response.status = "revenue_management_review"
        response.route_to = "revenue_management"
        response.required_confirmations = [
            "Do not process this request: send it to Revenue Management for manual review."
        ]
        return response

    # ---- filter every flight on the route ------------------------------------
    usable, excluded = [], {}
    for flight in sorted(flights, key=lambda f: f.departure_datetime):
        why = matching.flight_violations(booking, flight, as_of)
        if request.requested_departure_date and flight.departure_datetime.date() != request.requested_departure_date:
            why.append(f"not on the requested departure date {request.requested_departure_date}")
        if not why and flight.open_seats_total < 1:
            why.append("no open seats")
        if why:
            excluded[flight.flight_no] = (flight, why)
        else:
            usable.append(flight)

    # ---- proposals: whole party first, then a split if it leaves sooner ------
    size = booking.party_size
    unresolved = response.unresolved_reasons
    proposals = []
    if passengers and matching.protected_group(passengers) is None:
        unresolved.append(
            "The passenger list has a child and no responsible adult. A child is never assigned alone: "
            "return to the agent for alternatives."
        )
    elif single:
        one = matching.single_proposal(usable, size)
        proposals = [one] if one else []
    else:
        proposals = matching.whole_party_proposals(usable, size, passengers)
        first_together = min((p.legs[0].flight.departure_datetime for p in proposals), default=None)
        if size > 1:
            split = matching.split_proposal(usable, size, passengers, before=first_together)
            if split:
                proposals.append(split)
            elif not proposals and passengers and matching.protected_group(passengers):
                unresolved.append(
                    "No combination of flights keeps the children (and any elderly traveler with them) "
                    "together with a responsible adult. Return to the agent for alternatives."
                )

    doc_line = documentation_line(booking, request.original_confirmation_number)
    for rank, proposal in enumerate(proposals, start=1):
        response.options.append(_option(rank, proposal, booking, doc_line))

    used = {f.flight_no for o in response.options for f in o.flights}
    for flight in usable:
        if flight.flight_no not in used:
            note = (
                f"only {flight.open_seats_total} open seat(s) for a party of {size}"
                if flight.open_seats_total < size
                else "valid, but lower-ranked than the options shown"
            )
            excluded[flight.flight_no] = (flight, [note])
    response.excluded_flights = [
        ExcludedFlight(
            flight_no=f.flight_no,
            departure_datetime=f.departure_datetime,
            flight_status=f.flight_status,
            open_seats_total=f.open_seats_total,
            reasons=why,
        )
        for f, why in sorted(excluded.values(), key=lambda item: item[0].departure_datetime)
    ]

    if not response.options:
        response.status = "unresolved"
        if not unresolved:
            unresolved.append(
                f"No feasible option: no usable {booking.origin_airport}-{booking.destination_airport} "
                f"flight or combination of flights in the availability data seats a party of {size}."
            )

    response.missing_information = _missing_information(booking, request, response)
    response.required_confirmations = _required_confirmations(booking, response)
    if any(len(o.flights) > 1 for o in response.options) and eligible:
        response.bulletin_clauses += clauses("3.5")
    response.bulletin_clauses += (
        clauses("3.1", "3.2", "3.3", "3.4", "3.6") if eligible else clauses("4.1", "4.2", "4.4")
    )
    return response


def _option(rank: int, proposal: matching.Proposal, booking: Booking, doc_line: str | None) -> Option:
    size = booking.party_size
    legs = proposal.legs
    named = all(leg.travelers is not None for leg in legs)
    warnings = []
    for leg in legs:
        f = leg.flight
        if f.flight_status == "delayed":
            warnings.append(f"{f.flight_no} is delayed (still usable under 2.3).")
        if f.weather_risk_flag:
            warnings.append(f"{f.flight_no} has weather_risk_flag = true.")

    if size == 1:
        seating = Seating(status="not_applicable", note="Single traveler.")
    else:
        counts = "; ".join(
            f"{leg.flight.flight_no}: {leg.seats} seat(s) proposed, open_seats_adjacent_max = "
            f"{leg.flight.open_seats_adjacent_max}"
            for leg in legs
        )
        seating = Seating(
            status="requires_agent_verification",
            note=f"No seat map in the data, so same-row seating is not confirmed. {counts}. "
            "Verify adjacency on the seat map.",
        )
    if proposal.kind == "split":
        warnings.append("Split party: needs the family's acceptance before any change.")

    return Option(
        option_id=f"OPT-{rank}",
        rank=rank,
        type=proposal.kind,
        flights=[
            FlightProposal(
                **leg.flight.model_dump(exclude={"aircraft_type"}),
                seats_proposed=leg.seats,
                travelers=leg.travelers,
                includes_lead_passenger=leg.includes_lead,
                waiver_documentation_line=doc_line,
            )
            for leg in legs
        ],
        allocation_status="not_applicable" if size == 1 else "allocated" if named else "requires_passenger_details",
        seating=seating,
        fare_treatment=fare_treatment(booking, legs),
        warnings=warnings,
    )


def _missing_information(booking: Booking, request: SuggestionRequest, response: SuggestionResponse) -> list[str]:
    missing = []
    if booking.party_size > 1 and request.passengers is None:
        missing.append(
            "Passenger details: the data has only the lead passenger's name and the party size. "
            "Supply each traveler's name and type (adult, child, elderly) to get a named allocation; "
            "ages and relationships are never assumed."
        )
    if booking.party_size > 1:
        missing.append("Seat map: the data has seat counts only, so same-row seating must be verified by the agent.")
    if booking.waiver_eligible and response.options and request.original_confirmation_number is None:
        missing.append(
            "Original confirmation number: the data has no such column. The documentation line is drafted "
            f"with booking_id {booking.booking_id}; confirm it is the original confirmation number or supply it."
        )
    if booking.onward_connection_flight_no:
        missing.append(
            f"Onward connection {booking.onward_connection_flight_no}: its schedule is not in the data, "
            "so the connection has not been checked."
        )
    if booking.travels_with_infant:
        missing.append(
            "Infant: the data does not say whether the infant is counted in party_size or needs a seat."
        )
    if not booking.waiver_eligible and response.options:
        missing.append(
            "Standard fare rules for the original fare class (change charges, refunds) were not supplied; "
            "any additional fare shown is indicative."
        )
    return missing


def _required_confirmations(booking: Booking, response: SuggestionResponse) -> list[str]:
    if not response.options:
        return ["No option could be validated: the agent must look for alternatives."]
    items = [
        "Recheck live availability for every proposed flight: suggestions do not hold or reserve seats.",
        "Verify passenger details, airports and dates against the booking.",
    ]
    if booking.party_size > 1:
        items.append("Verify seating on the seat map; ages and relationships with the family.")
    if booking.onward_connection_flight_no:
        items.append(f"Verify the onward connection {booking.onward_connection_flight_no}.")
    if booking.needs_wheelchair_assist:
        items.append("Wheelchair assistance is on the booking: confirm it for the new flight(s).")
    if booking.has_checked_bags:
        items.append("Checked bags are on the booking: confirm handling for the new flight(s).")
    if booking.agent_note:
        items.append(f"Check the agent note against the chosen option: \"{booking.agent_note}\"")
    if booking.waiver_eligible:
        items.append("Confirm the fare treatment (no fare difference, no change charges) and the documentation line.")
    else:
        items.append(
            "Price the change under the original fare class rules and get the customer's explicit "
            "confirmation of any additional fare before changing anything."
        )
    items.append(
        "Ask the customer or family to accept the itinerary"
        + (" and any split" if booking.party_size > 1 else "")
        + ". Only after acceptance may the agent approve booking, notification and documentation."
    )
    return items
