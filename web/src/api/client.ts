import type {
  Confirmation,
  ConfirmationRecord,
  FlightAllocation,
  OpenedBooking,
  Reason,
  TogetherFlight,
  WaitingList,
} from "./types";

// The model can take a while to write a reason; nothing else should.
const TIMEOUT_MS = 15_000;
const REASON_TIMEOUT_MS = 60_000;

export class ServiceError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
  }
}

async function call<T>(path: string, init: RequestInit = {}, timeout = TIMEOUT_MS): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, { ...init, signal: AbortSignal.timeout(timeout) });
  } catch {
    throw new ServiceError("The rebooking service did not answer. Check that it is running, then try again.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : null;
    throw new ServiceError(detail ?? `The rebooking service returned an error (${response.status}).`, response.status);
  }
  return response.json();
}

const booking = (id: string) => `/waiting-bookings/${encodeURIComponent(id)}`;

export const getWaitingList = () => call<WaitingList>("/waiting-bookings");
export const openBooking = (id: string) => call<OpenedBooking>(booking(id));
export const getReason = (id: string) => call<Reason>(`${booking(id)}/reason`, {}, REASON_TIMEOUT_MS);
export const getTogetherFlights = (id: string) =>
  call<{ flights: TogetherFlight[] }>(`${booking(id)}/together-flights`).then((body) => body.flights);
export const confirmBooking = (id: string, allocations?: FlightAllocation[]) =>
  call<Confirmation>(`${booking(id)}/confirm`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ allocations: allocations ?? null }),
  });
export const getConfirmations = () =>
  call<{ confirmations: ConfirmationRecord[] }>("/confirmations").then((body) => body.confirmations);
