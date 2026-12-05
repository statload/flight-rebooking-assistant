import { expect, test } from "vitest";
import type { OpenedBooking } from "../../api/types";
import { checklistFor } from "./checklist";

function opened(status: OpenedBooking["suggestion_status"], booking: Partial<OpenedBooking["booking"]> = {}): OpenedBooking {
  return {
    booking: {
      booking_id: "BKG-10039",
      lead_passenger_name: "F. Oyelaran",
      party_size: 1,
      origin_airport: "DAL",
      destination_airport: "DEN",
      fare_class: "Anytime",
      fare_paid_usd: "366.00",
      waiver_eligible: true,
      earliest_acceptable_departure: "2026-11-19T12:00:00",
      has_checked_bags: false,
      needs_wheelchair_assist: false,
      travels_with_infant: false,
      ...booking,
    },
    as_of: "2026-11-18T05:00:00",
    suggestion_status: status,
    options: [],
    escalation_reasons: [],
    unresolved_reasons: [],
  };
}

test("a waiver booking on one flight needs availability and the traveler's acceptance", () => {
  expect(checklistFor(opened("ready_to_confirm"))).toEqual({
    checks: ["Current availability checked"],
    acceptance: "Traveler accepts this itinerary",
  });
});

test("an onward connection is checked first", () => {
  const { checks } = checklistFor(opened("ready_to_confirm", { onward_connection_flight_no: "WN3094" }));
  expect(checks).toEqual(["Connection WN3094 verified", "Current availability checked"]);
});

test("a split asks for traveler details, a safe allocation and the family's acceptance", () => {
  const { checks, acceptance } = checklistFor(opened("split_party_confirm", { party_size: 4 }));
  expect(checks).toEqual(["Traveler details verified", "Safe allocation agreed", "Seats and status rechecked", "Waiver and fare verified"]);
  expect(acceptance).toBe("Family accepts this split");
});

test("outside the waiver the additional fare is confirmed, not the waiver", () => {
  expect(checklistFor(opened("ready_to_confirm", { waiver_eligible: false })).checks).toEqual(["Current availability checked", "Additional fare confirmed"]);
  expect(checklistFor(opened("split_party_confirm", { waiver_eligible: false })).checks.at(-1)).toBe("Additional fare confirmed");
});
