import type { OpenedBooking } from "../../api/types";

// What the agent ticks before recording a confirmation: the checks, then the passengers' acceptance.

export interface Checklist {
  checks: string[];
  acceptance: string;
}

export function checklistFor({ booking, suggestion_status }: OpenedBooking): Checklist {
  if (suggestion_status === "split_party_confirm") {
    return {
      checks: [
        "Traveler details verified",
        "Safe allocation agreed",
        "Seats and status rechecked",
        booking.waiver_eligible ? "Waiver and fare verified" : "Additional fare confirmed",
      ],
      acceptance: "Family accepts this split",
    };
  }
  const checks = ["Current availability checked"];
  if (booking.onward_connection_flight_no) checks.unshift(`Connection ${booking.onward_connection_flight_no} verified`);
  if (!booking.waiver_eligible) checks.push("Additional fare confirmed");
  return { checks, acceptance: "Traveler accepts this itinerary" };
}
