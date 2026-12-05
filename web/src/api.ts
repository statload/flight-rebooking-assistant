// Types mirror the rebooking service's JSON. The page never talks to Supabase or OpenRouter itself.

export type SuggestionStatus = "ready_to_confirm" | "split_party_confirm" | "no_option_found";

export interface WaitingFlight {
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
  suggestion_status: SuggestionStatus;
  suggested_flights: WaitingFlight[];
}

export interface WaitingList {
  as_of: string;
  bookings: WaitingBooking[];
}

export interface FlightProposal extends WaitingFlight {
  flight_status: string;
  weather_risk_flag: boolean;
  open_seats_total: number;
  open_seats_adjacent_max: number;
  waiver_documentation_line?: string;
}

export interface OpenedBooking {
  booking: {
    booking_id: string;
    lead_passenger_name: string;
    party_size: number;
    origin_airport: string;
    destination_airport: string;
    fare_class: string;
    waiver_eligible: boolean;
    earliest_acceptable_departure: string;
    agent_note?: string;
  };
  suggestion_status: SuggestionStatus;
  options: {
    flights: FlightProposal[];
    fare_treatment: { summary: string };
    warnings: string[];
  }[];
  escalation_reasons: string[];
  unresolved_reasons: string[];
  required_confirmations: string[];
  explanation?: {
    source: "openrouter" | "fallback";
    fallback_reason?: string;
    summary: string;
    option_explanations: Record<string, string>;
  };
}

export interface Confirmation {
  booking_id: string;
  suggestion_status: SuggestionStatus;
  flights: WaitingFlight[];
  note: string;
}

const TIMEOUT_MS = 60_000; // a request never spins forever

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, { ...init, signal: AbortSignal.timeout(TIMEOUT_MS) });
  } catch {
    throw new Error("The rebooking service did not answer. Check that it is running, then try again.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? `The rebooking service returned an error (${response.status}).`);
  }
  return response.json();
}

export const getWaitingList = () => call<WaitingList>("/waiting-bookings");
export const openBooking = (id: string) => call<OpenedBooking>(`/waiting-bookings/${id}`);
export const confirmBooking = (id: string) =>
  call<Confirmation>(`/waiting-bookings/${id}/confirm`, { method: "POST" });
