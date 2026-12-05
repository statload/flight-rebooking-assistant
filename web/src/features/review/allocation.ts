import type { FlightAllocation, FlightProposal, Traveler, TravelerType } from "../../api/types";

// Who travels on which flight of a split. The agent fills this in with the family; the service
// checks the same rules again before it records anything.

/** One place on a flight: a name and a type the agent has entered, or not yet. */
export interface Place {
  name: string;
  type: TravelerType | "";
}

export type Places = Record<string, Place[]>;

/** An empty place per proposed seat. The lead passenger's name is known, so it is filled in. */
export function emptyPlaces(flights: FlightProposal[], leadPassengerName: string): Places {
  return Object.fromEntries(
    flights.map((flight) => [
      flight.flight_no,
      Array.from({ length: flight.seats_proposed }, (_, index) => ({
        name: flight.includes_lead_passenger && index === 0 ? leadPassengerName : "",
        type: "" as const,
      })),
    ]),
  );
}

const filled = (place: Place): place is Traveler => place.name.trim() !== "" && place.type !== "";

export function assignedCount(places: Places): number {
  return Object.values(places).flat().filter(filled).length;
}

/** Why the allocation cannot be recorded yet. Empty when every place is filled and the split is safe. */
export function allocationProblems(places: Places): string[] {
  const everyone = Object.values(places).flat();
  if (!everyone.every(filled)) return ["Enter a name and a type for every place."];

  const problems: string[] = [];
  const names = everyone.map((place) => place.name.trim().toLowerCase());
  if (new Set(names).size !== names.length) problems.push("Traveler names must be unique.");

  const protectedCount = everyone.filter((place) => place.type !== "adult").length;
  if (everyone.some((place) => place.type === "child")) {
    const together = Object.values(places).some(
      (flight) => flight.filter((place) => place.type !== "adult").length === protectedCount && flight.some((place) => place.type === "adult"),
    );
    if (!together) problems.push("Children, and any elderly traveler with them, must be on one flight with a responsible adult.");
  }
  return problems;
}

/** The allocation in the shape the service records. Call only when there are no problems. */
export function toAllocations(places: Places): FlightAllocation[] {
  return Object.entries(places).map(([flight_no, flight]) => ({
    flight_no,
    travelers: flight.filter(filled).map((place) => ({ name: place.name.trim(), type: place.type })),
  }));
}
