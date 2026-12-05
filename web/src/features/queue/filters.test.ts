import { expect, test } from "vitest";
import type { WaitingBooking } from "../../api/types";
import { applyFilters, filterChoices, NO_FILTERS } from "./filters";

const booking = (id: string, overrides: Partial<WaitingBooking> = {}): WaitingBooking => ({
  booking_id: id,
  lead_passenger_name: "T. Okafor",
  party_size: 2,
  origin_airport: "DEN",
  destination_airport: "HOU",
  earliest_acceptable_departure: "2026-11-18T11:30:00",
  cancellation_time: "2026-11-17T20:00:00",
  onward_connection_flight_no: null,
  suggestion_status: "ready_to_confirm",
  suggested_flights: [],
  ...overrides,
});

const rows = [
  booking("BKG-10066", { party_size: 4, suggestion_status: "split_party_confirm" }),
  booking("BKG-10039", { lead_passenger_name: "F. Oyelaran", party_size: 1, origin_airport: "DAL", destination_airport: "DEN" }),
  booking("BKG-10126", { party_size: 6, destination_airport: "BWI" }),
];

const ids = (found: WaitingBooking[]) => found.map((row) => row.booking_id);

test("no filters keeps every booking in the service's order", () => {
  expect(ids(applyFilters(rows, NO_FILTERS))).toEqual(["BKG-10066", "BKG-10039", "BKG-10126"]);
});

test("search matches the booking id or the lead passenger, ignoring case", () => {
  expect(ids(applyFilters(rows, { ...NO_FILTERS, search: "10039" }))).toEqual(["BKG-10039"]);
  expect(ids(applyFilters(rows, { ...NO_FILTERS, search: " okafor " }))).toEqual(["BKG-10066", "BKG-10126"]);
});

test("filters combine", () => {
  const found = applyFilters(rows, { search: "okafor", route: "DEN → HOU", partySize: "4", status: "split_party_confirm" });
  expect(ids(found)).toEqual(["BKG-10066"]);
  expect(applyFilters(rows, { ...NO_FILTERS, route: "DEN → HOU", status: "no_option_found" })).toEqual([]);
});

test("the menus offer only what is in the queue", () => {
  expect(filterChoices(rows)).toEqual({ routes: ["DAL → DEN", "DEN → BWI", "DEN → HOU"], partySizes: [1, 4, 6] });
});
