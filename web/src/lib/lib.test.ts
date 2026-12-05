import { expect, test } from "vitest";
import { clock, longDate, shortDateTime, travelers, usd } from "./format";
import { parse, paths } from "./router";

test("datetimes are shown as the service wrote them, with no time-zone shift", () => {
  expect(shortDateTime("2026-11-19T16:30:00")).toBe("19 Nov, 16:30");
  expect(clock("2026-11-18T00:05:00")).toBe("00:05");
  expect(longDate("2026-11-23")).toBe("23 November 2026");
});

test("counts and amounts", () => {
  expect([travelers(1), travelers(4)]).toEqual(["1 traveler", "4 travelers"]);
  expect(usd("1160.0")).toBe("USD 1160.00");
});

test("paths map to pages and back", () => {
  expect(parse(paths.queue)).toEqual({ page: "queue" });
  expect(parse(paths.review("BKG-10066"))).toEqual({ page: "review", bookingId: "BKG-10066" });
  expect(parse(paths.log)).toEqual({ page: "log" });
});

test("anything else, including a malformed booking id, is not found", () => {
  expect(parse("/bookings/../admin")).toEqual({ page: "not-found" });
  expect(parse("/bookings/10066")).toEqual({ page: "not-found" });
});
