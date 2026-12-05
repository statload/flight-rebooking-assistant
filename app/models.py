from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

REQUIRES_VERIFICATION = "requires verification"

# Supabase returns numeric columns as JSON numbers (418.6); keep two decimals as in the CSV.
Money = Annotated[Decimal, AfterValidator(lambda value: value.quantize(Decimal("0.01")))]


# ---- source rows (one field per CSV column) ---------------------------------


class Booking(BaseModel):
    booking_id: str
    party_size: int
    lead_passenger_name: str
    cancelled_flight_no: str
    origin_airport: str
    destination_airport: str
    scheduled_departure: datetime
    cancellation_time: datetime
    fare_class: str
    fare_paid_usd: Money
    waiver_eligible: bool
    onward_connection_flight_no: str | None = None
    has_checked_bags: bool
    needs_wheelchair_assist: bool
    travels_with_infant: bool
    loyalty_tier: str
    hotel_voucher_issued: bool
    earliest_acceptable_departure: datetime
    agent_note: str | None = None


class Flight(BaseModel):
    flight_no: str
    origin_airport: str
    destination_airport: str
    departure_datetime: datetime
    arrival_datetime: datetime
    aircraft_type: str
    open_seats_total: int
    open_seats_adjacent_max: int
    fare_class_open: str
    base_fare_usd: Money
    flight_status: str
    weather_risk_flag: bool


# ---- request ----------------------------------------------------------------


class Passenger(BaseModel):
    """Agent-supplied traveler. The dataset has no passenger-level rows."""

    name: str = Field(min_length=1, max_length=80)
    type: Literal["adult", "child", "elderly"]


class SuggestionRequest(BaseModel):
    booking_id: str = Field(min_length=1, max_length=40)
    # When the request is made (naive wall-clock, like the CSV datetimes). Defaults to now.
    as_of: datetime | None = None
    # Only needed when the customer asks for something other than the booked airports/dates.
    requested_origin_airport: str | None = Field(default=None, pattern="^[A-Za-z]{3}$")
    requested_destination_airport: str | None = Field(default=None, pattern="^[A-Za-z]{3}$")
    requested_departure_date: date | None = None
    # Optional, verified by the agent with the family. Must cover the whole party.
    passengers: list[Passenger] | None = None
    # The dataset has no confirmation-number column; the agent can supply it.
    original_confirmation_number: str | None = Field(default=None, min_length=1, max_length=40)


# ---- response ---------------------------------------------------------------


class FlightProposal(BaseModel):
    flight_no: str
    origin_airport: str
    destination_airport: str
    departure_datetime: datetime
    arrival_datetime: datetime
    flight_status: str
    weather_risk_flag: bool
    open_seats_total: int
    open_seats_adjacent_max: int
    fare_class_open: str
    base_fare_usd: Decimal
    seats_proposed: int
    # Named travelers on this flight, or None when passenger details were not supplied.
    travelers: list[Passenger] | None = None
    includes_lead_passenger: bool = False
    waiver_documentation_line: str | None = None


class FareTreatment(BaseModel):
    basis: Literal["storm_waiver", "original_fare_class_rules"]
    clauses: list[str]
    original_fare_class: str
    original_fare_paid_usd: Decimal
    summary: str
    # Eligible bookings: fixed by 3.1-3.4.
    fare_difference_collected_usd: Decimal | None = None
    fare_difference_refunded_usd: Decimal | None = None
    change_fee_usd: Decimal | None = None
    same_day_change_charge_usd: Decimal | None = None
    # Non-covered bookings: the 4.1 rule plus an indicative figure for the agent to verify.
    fare_difference_rule: str | None = None
    refund_rule: str | None = None
    indicative_open_fare_total_usd: Decimal | None = None
    indicative_additional_fare_usd: Decimal | None = None
    additional_fare_status: str | None = None
    requires_verification: list[str] = []


class Seating(BaseModel):
    status: Literal["not_applicable", "requires_agent_verification"]
    note: str


class Option(BaseModel):
    option_id: str
    rank: int
    type: Literal["whole_party", "split"]
    flights: list[FlightProposal]
    allocation_status: Literal["allocated", "requires_passenger_details", "not_applicable"]
    seating: Seating
    fare_treatment: FareTreatment
    warnings: list[str] = []


class ExcludedFlight(BaseModel):
    flight_no: str
    departure_datetime: datetime
    flight_status: str
    open_seats_total: int
    reasons: list[str]


class Explanation(BaseModel):
    source: Literal["openrouter", "fallback"]
    model: str | None = None
    fallback_reason: str | None = None
    summary: str
    option_explanations: dict[str, str] = {}
    booking_note: str
    customer_notification_draft: str


class BookingView(BaseModel):
    booking_id: str
    lead_passenger_name: str
    party_size: int
    cancelled_flight_no: str
    origin_airport: str
    destination_airport: str
    fare_class: str
    fare_paid_usd: Decimal
    waiver_eligible: bool
    earliest_acceptable_departure: datetime
    onward_connection_flight_no: str | None
    has_checked_bags: bool
    needs_wheelchair_assist: bool
    travels_with_infant: bool
    loyalty_tier: str
    agent_note: str | None


class SuggestionResponse(BaseModel):
    booking: BookingView
    as_of: datetime
    status: Literal["proposals_ready", "revenue_management_review", "unresolved"]
    # Set for the agent page, which shows exactly one suggestion per booking.
    suggestion_status: Literal["ready_to_confirm", "split_party_confirm", "no_option_found"] | None = None
    route_to: Literal["agent", "revenue_management"]
    options: list[Option] = []
    escalation_reasons: list[str] = []
    unresolved_reasons: list[str] = []
    missing_information: list[str] = []
    required_confirmations: list[str] = []
    bulletin_clauses: list[dict] = []
    excluded_flights: list[ExcludedFlight] = []
    explanation: Explanation | None = None
    disclaimer: str = (
        "Suggestions only. Nothing has been booked, charged, held or sent. Open-seat counts are a "
        "snapshot: recheck live availability before any booking action."
    )


# ---- agent page -------------------------------------------------------------


class WaitingFlight(BaseModel):
    flight_no: str
    departure_datetime: datetime
    seats_proposed: int
    includes_lead_passenger: bool


class WaitingBooking(BaseModel):
    booking_id: str
    lead_passenger_name: str
    party_size: int
    origin_airport: str
    destination_airport: str
    earliest_acceptable_departure: datetime
    cancellation_time: datetime
    onward_connection_flight_no: str | None = None
    suggestion_status: Literal["ready_to_confirm", "split_party_confirm", "no_option_found"]
    suggested_flights: list[WaitingFlight]


class WaitingList(BaseModel):
    as_of: datetime
    bookings: list[WaitingBooking]


class Confirmation(BaseModel):
    booking_id: str
    suggestion_status: str
    flights: list[WaitingFlight]
    note: str = "Recorded the agent's decision only. The booking itself is made in Southwest's own systems."


class ConfirmationRecord(BaseModel):
    """One row of the confirmation log: what the agent confirmed, and when."""

    booking_id: str
    lead_passenger_name: str
    party_size: int
    origin_airport: str
    destination_airport: str
    suggestion_status: str
    flights: list[WaitingFlight]
    confirmed_at: datetime


class ConfirmationLog(BaseModel):
    confirmations: list[ConfirmationRecord]


class TogetherFlight(BaseModel):
    """A flight that passes every rule and has the whole party side by side."""

    flight_no: str
    departure_datetime: datetime
    arrival_datetime: datetime
    flight_status: str
    open_seats_total: int
    open_seats_adjacent_max: int


class TogetherFlights(BaseModel):
    booking_id: str
    party_size: int
    flights: list[TogetherFlight]


class FlightAllocation(BaseModel):
    """The travelers the agent placed on one flight of a split, agreed with the family."""

    flight_no: str = Field(pattern=r"^WN\d{1,5}$")
    travelers: list[Passenger] = Field(min_length=1, max_length=20)


class ConfirmRequest(BaseModel):
    # Optional: who travels on which flight. Recorded with the confirmation.
    allocations: list[FlightAllocation] | None = Field(default=None, max_length=5)
