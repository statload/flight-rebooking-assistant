import { expect, test } from "vitest";
import type { FlightProposal } from "../../api/types";
import { allocationProblems, assignedCount, emptyPlaces, toAllocations, type Place, type Places } from "./allocation";

const flight = (flight_no: string, seats_proposed: number, lead = false) =>
  ({ flight_no, seats_proposed, includes_lead_passenger: lead }) as FlightProposal;

const adult = (name: string): Place => ({ name, type: "adult" });
const child = (name: string): Place => ({ name, type: "child" });
const elderly = (name: string): Place => ({ name, type: "elderly" });

test("places start empty, with the lead passenger's name on the lead flight", () => {
  const places = emptyPlaces([flight("WN1028", 3, true), flight("WN1056", 1)], "P. Lindgren");
  expect(places.WN1028.map((place) => place.name)).toEqual(["P. Lindgren", "", ""]);
  expect(places.WN1056).toEqual([{ name: "", type: "" }]);
  expect(assignedCount(places)).toBe(0); // the lead still needs a type
});

test("every place needs a name and a type", () => {
  const places: Places = { WN1028: [adult("A"), { name: "B", type: "" }], WN1056: [adult("C")] };
  expect(allocationProblems(places)).toEqual(["Enter a name and a type for every place."]);
  expect(assignedCount(places)).toBe(2);
});

test("children travel together with a responsible adult", () => {
  expect(allocationProblems({ WN1028: [adult("A"), child("C1"), child("C2")], WN1056: [adult("B")] })).toEqual([]);
  expect(allocationProblems({ WN1028: [adult("A"), adult("B"), child("C1")], WN1056: [child("C2")] })).toHaveLength(1);
  expect(allocationProblems({ WN1028: [child("C1"), child("C2")], WN1056: [adult("A"), adult("B")] })).toHaveLength(1);
});

test("an elderly traveler stays with the child and another adult", () => {
  expect(allocationProblems({ WN1028: [adult("A"), child("C"), elderly("E")], WN1056: [adult("B")] })).toEqual([]);
  expect(allocationProblems({ WN1028: [adult("A"), adult("B"), child("C")], WN1056: [elderly("E")] })).toHaveLength(1);
});

test("adults only, or adults and elderly, can be split freely", () => {
  expect(allocationProblems({ WN1028: [adult("A")], WN1056: [elderly("E")] })).toEqual([]);
});

test("names must be unique, and are trimmed for the service", () => {
  expect(allocationProblems({ WN1028: [adult("Ana")], WN1056: [adult(" ana ")] })).toEqual(["Traveler names must be unique."]);
  expect(toAllocations({ WN1028: [adult(" Ana ")], WN1056: [adult("Ben")] })).toEqual([
    { flight_no: "WN1028", travelers: [{ name: "Ana", type: "adult" }] },
    { flight_no: "WN1056", travelers: [{ name: "Ben", type: "adult" }] },
  ]);
});
