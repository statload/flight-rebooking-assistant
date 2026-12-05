import type { SuggestedFlight } from "../../api/types";
import { travelers } from "../../lib/format";

/** Who is proposed on a flight, in the words the acceptance criteria use. */
export function whoIsOnFlight(flight: SuggestedFlight, partySize: number): string {
  if (flight.seats_proposed === partySize) return partySize === 1 ? "Lead passenger" : `All ${partySize} travelers`;
  if (!flight.includes_lead_passenger) return travelers(flight.seats_proposed);
  const others = flight.seats_proposed - 1;
  return others ? `Lead passenger + ${others}, seated together` : "Lead passenger";
}
