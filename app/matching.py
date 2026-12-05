"""Deterministic flight filtering and party allocation. No language model involved."""

from dataclasses import dataclass
from datetime import datetime
from itertools import combinations

from app.models import Booking, Flight, Passenger
from app.policy import USABLE_STATUSES, WINDOW_END, WINDOW_START

MAX_WHOLE_PARTY_OPTIONS = 3
MAX_SPLIT_FLIGHTS = 3


def flight_violations(booking: Booking, flight: Flight, as_of: datetime) -> list[str]:
    """Reasons this flight may not be offered at all. Empty list = usable (if it has seats)."""
    reasons = []
    if (flight.origin_airport, flight.destination_airport) != (
        booking.origin_airport,
        booking.destination_airport,
    ):
        reasons.append("different origin/destination airport pair (2.2)")
    if flight.flight_status not in USABLE_STATUSES:
        reasons.append(f"flight_status is {flight.flight_status} (2.3)")
    if flight.departure_datetime < booking.earliest_acceptable_departure:
        reasons.append("departs before earliest_acceptable_departure (2.4)")
    # 2.1 is a waiver rule; non-covered bookings are bound by 2.2-2.4 only (4.3).
    if booking.waiver_eligible and not WINDOW_START <= flight.departure_datetime.date() <= WINDOW_END:
        reasons.append("departs outside the 18-23 November 2026 travel window (2.1)")
    if flight.departure_datetime <= as_of:
        reasons.append("already departed at the time of the request")
    return reasons


@dataclass
class Leg:
    flight: Flight
    seats: int
    travelers: list[Passenger] | None = None  # None = passenger details not supplied
    includes_lead: bool = False


@dataclass
class Proposal:
    kind: str  # "whole_party" | "split"
    legs: list[Leg]


def whole_party_proposals(usable: list[Flight], party_size: int, passengers) -> list[Proposal]:
    """Flights that can carry everyone, ranked: adjacency indicated first, then earliest."""
    fits = sorted(
        (f for f in usable if f.open_seats_total >= party_size),
        key=lambda f: (f.open_seats_adjacent_max < party_size, f.departure_datetime),
    )
    chosen = fits[:MAX_WHOLE_PARTY_OPTIONS]
    if fits:
        earliest = min(fits, key=lambda f: f.departure_datetime)
        if earliest not in chosen:
            chosen[-1] = earliest
    return [Proposal("whole_party", [Leg(f, party_size, passengers)]) for f in chosen]


def protected_group(passengers: list[Passenger]) -> list[Passenger] | None:
    """Travelers who must share one flight: all children, any elderly traveler travelling
    with them, and one responsible adult. [] if there are no children.
    None if there are children but no responsible adult (never assign a child alone)."""
    children = [p for p in passengers if p.type == "child"]
    if not children:
        return []
    adults = [p for p in passengers if p.type == "adult"]
    if not adults:
        return None
    elderly = [p for p in passengers if p.type == "elderly"]
    return children + elderly + adults[:1]


def allocation_problems(flights: list[tuple[str, int, list[Passenger]]]) -> list[str]:
    """Why an agent's allocation of named travelers to a split cannot be recorded.
    `flights` is (flight_no, seats proposed, travelers placed) per flight. Empty = acceptable."""
    problems = []
    everyone = [p for _, _, travelers in flights for p in travelers]
    for flight_no, seats, travelers in flights:
        if len(travelers) != seats:
            problems.append(f"{flight_no} has {seats} proposed place(s) but {len(travelers)} traveler(s).")
    if len({p.name.strip().lower() for p in everyone}) != len(everyone):
        problems.append("Traveler names must be unique so each one can be named on a flight.")
    group = protected_group(everyone)
    if group is None:
        problems.append("The party has a child and no responsible adult. A child is never assigned alone.")
    elif group:
        protected = [p for p in everyone if p.type in ("child", "elderly")]
        together = [
            flight_no
            for flight_no, _, travelers in flights
            if all(any(p is t for t in travelers) for p in protected) and any(t.type == "adult" for t in travelers)
        ]
        if not together:
            problems.append(
                "Children, and any elderly traveler with them, must be on one flight with a responsible adult."
            )
    return problems


def split_proposal(
    usable: list[Flight],
    party_size: int,
    passengers: list[Passenger] | None,
    before: datetime | None = None,
) -> Proposal | None:
    """Fewest flights, then earliest, that seat the whole party without exceeding any
    flight's open seats. Only flights that cannot take the whole party are combined
    (a flight that can is already a whole-party option), and only flights departing
    before `before` (the earliest whole-party flight), so a split is offered only
    when it gets people away sooner."""
    partial = sorted(
        (
            f
            for f in usable
            if 0 < f.open_seats_total < party_size and (before is None or f.departure_datetime < before)
        ),
        key=lambda f: f.departure_datetime,
    )
    group = protected_group(passengers) if passengers else []
    if group is None:
        return None

    for count in range(2, MAX_SPLIT_FLIGHTS + 1):
        best = None
        for combo in combinations(partial, count):
            if sum(f.open_seats_total for f in combo) < party_size:
                continue
            anchor = next((f for f in combo if f.open_seats_total >= len(group)), None)
            if anchor is None:
                continue
            # With a protected group: get that group away first. Otherwise: everyone lands soonest.
            first, last = combo[0].departure_datetime, combo[-1].departure_datetime
            score = (anchor.departure_datetime, last) if group else (last, first)
            if best is None or score < best[0]:
                best = (score, combo, anchor)
        if best:
            _, combo, anchor = best
            return Proposal("split", _allocate(combo, anchor, party_size, passengers, group))
    return None


def _allocate(combo, anchor, party_size, passengers, group) -> list[Leg]:
    """Seat counts per flight, each capped at that flight's open seats; names when known."""
    if passengers is None:
        legs, remaining = [], party_size
        for flight in combo:
            seats = min(flight.open_seats_total, remaining)
            if seats:
                legs.append(Leg(flight, seats))
                remaining -= seats
        return legs

    in_group = {id(p) for p in group}
    others = [p for p in passengers if id(p) not in in_group]
    # The protected group flies first on the anchor flight; spare seats there keep
    # more of the family together.
    order = [anchor] + [f for f in combo if f is not anchor]
    queue = group + others
    legs = []
    for flight in order:
        on_board, queue = queue[: flight.open_seats_total], queue[flight.open_seats_total :]
        if on_board:
            legs.append(Leg(flight, len(on_board), on_board))
    return sorted(legs, key=lambda leg: leg.flight.departure_datetime)


def single_proposal(usable: list[Flight], party_size: int) -> Proposal | None:
    """The one suggestion shown on the agent page (handoff acceptance criteria).

    Best flight = the earliest usable flight with a seat for everyone. If the party can
    sit side by side there (open_seats_adjacent_max), the whole party goes on it.
    Otherwise the largest side-by-side group, including the lead passenger, goes on it
    and the rest go on the next usable flight that has seats for them.
    """
    by_time = sorted(usable, key=lambda f: f.departure_datetime)
    best = next((f for f in by_time if f.open_seats_total >= party_size), None)
    if best is None:
        # No flight takes everyone: fall back to the seat-count split.
        split = split_proposal(usable, party_size, None)
        if split:
            split.legs[0].includes_lead = True
        return split
    together = max(1, min(best.open_seats_adjacent_max, party_size))
    if together == party_size:
        return Proposal("whole_party", [Leg(best, party_size, includes_lead=True)])
    rest = party_size - together
    other = next(
        (f for f in by_time if f.departure_datetime > best.departure_datetime and f.open_seats_total >= rest),
        None,
    )
    if other is None:  # nowhere valid for the rest: keep the party on one flight, seating unverified
        return Proposal("whole_party", [Leg(best, party_size, includes_lead=True)])
    return Proposal("split", [Leg(best, together, includes_lead=True), Leg(other, rest)])
