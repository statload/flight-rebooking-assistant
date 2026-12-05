// Shapes of the rebooking service's JSON. The page talks to that service and nothing else.

export type SuggestionStatus = "ready_to_confirm" | "split_party_confirm" | "no_option_found";

export interface SuggestedFlight {
  flight_no: string;
  departure_datetime: string;
  seats_proposed: number;
  includes_lead_passenger: boolean;
}

export interface WaitingBooking {
  booking_id: string;
  lead_passenger_name: string;
  party_size: number;
  origin_airport: string;
  destination_airport: string;
  earliest_acceptable_departure: string;
  cancellation_time: string;
  onward_connection_flight_no: string | null;
  suggestion_status: SuggestionStatus;
  suggested_flights: SuggestedFlight[];
}

export interface WaitingList {
  as_of: string;
  bookings: WaitingBooking[];
}

export interface FlightProposal extends SuggestedFlight {
  arrival_datetime: string;
  flight_status: string;
  weather_risk_flag: boolean;
  open_seats_total: number;
  open_seats_adjacent_max: number;
}

export interface FareTreatment {
  basis: "storm_waiver" | "original_fare_class_rules";
  summary: string;
  indicative_additional_fare_usd?: string;
}

export interface Reason {
  source: "openrouter" | "fallback";
  summary: string;
  option_explanations: Record<string, string>;
}

export interface OpenedBooking {
  booking: {
    booking_id: string;
    lead_passenger_name: string;
    party_size: number;
    origin_airport: string;
    destination_airport: string;
    fare_class: string;
    fare_paid_usd: string;
    waiver_eligible: boolean;
    earliest_acceptable_departure: string;
    onward_connection_flight_no?: string;
    has_checked_bags: boolean;
    needs_wheelchair_assist: boolean;
    travels_with_infant: boolean;
    agent_note?: string;
  };
  as_of: string;
  suggestion_status: SuggestionStatus;
  options: {
    option_id: string;
    flights: FlightProposal[];
    fare_treatment: FareTreatment;
    warnings: string[];
  }[];
  escalation_reasons: string[];
  unresolved_reasons: string[];
  explanation?: Reason;
}

export interface Confirmation {
  booking_id: string;
  suggestion_status: SuggestionStatus;
  flights: SuggestedFlight[];
  note: string;
}

export interface ConfirmationRecord {
  booking_id: string;
  lead_passenger_name: string;
  party_size: number;
  origin_airport: string;
  destination_airport: string;
  suggestion_status: SuggestionStatus;
  flights: SuggestedFlight[];
  confirmed_at: string;
}

export interface TogetherFlight {
  flight_no: string;
  departure_datetime: string;
  arrival_datetime: string;
  flight_status: string;
  open_seats_total: number;
  open_seats_adjacent_max: number;
}

export type TravelerType = "adult" | "child" | "elderly";

export interface Traveler {
  name: string;
  type: TravelerType;
}

/** Who the agent placed on one flight of a split. */
export interface FlightAllocation {
  flight_no: string;
  travelers: Traveler[];
}
