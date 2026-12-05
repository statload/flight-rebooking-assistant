import { useState } from "react";
import { getTogetherFlights } from "../../api/client";
import type { FlightProposal, OpenedBooking, TravelerType } from "../../api/types";
import { Button } from "../../components/Button";
import { StatusBadge } from "../../components/StatusBadge";
import { clock, route, shortDate, shortDateTime, travelers } from "../../lib/format";
import { allocationProblems, assignedCount, emptyPlaces, toAllocations, type Place } from "./allocation";
import { ConfirmPanel } from "./ConfirmPanel";
import shared from "./review.module.css";
import styles from "./SplitReview.module.css";

const NUMBER_WORDS = ["Zero", "One", "Two", "Three", "Four", "Five", "Six"];
const inWords = (count: number) => NUMBER_WORDS[count] ?? String(count);

/** How the split is spread, in a sentence: "Two flights, two places on each." */
function splitSummary(flights: FlightProposal[]): string {
  const places = flights.map((flight) => flight.seats_proposed);
  const count = `${inWords(flights.length)} flights`;
  if (places.every((n) => n === places[0])) return `${count}, ${inWords(places[0]).toLowerCase()} place${places[0] === 1 ? "" : "s"} on each.`;
  return `${count}, ${places.join(" and ")} places.`;
}

/** A party split across flights. Offering one flight for everyone always comes first. */
export function SplitReview({ opened }: { opened: OpenedBooking }) {
  const { booking } = opened;
  const flights = opened.options[0].flights;
  const [together, setTogether] = useState("Check availability before offering a split.");
  const [looking, setLooking] = useState(false);
  const [places, setPlaces] = useState(() => emptyPlaces(flights, booking.lead_passenger_name));
  const problems = allocationProblems(places);

  const setPlace = (flightNo: string, index: number, change: Partial<Place>) =>
    setPlaces((current) => ({
      ...current,
      [flightNo]: current[flightNo].map((place, i) => (i === index ? { ...place, ...change } : place)),
    }));

  const findTogether = () => {
    setLooking(true);
    getTogetherFlights(booking.booking_id)
      .then((found) =>
        setTogether(
          found.length
            ? found.map((f) => `${f.flight_no} · ${shortDateTime(f.departure_datetime)} · ${f.open_seats_adjacent_max} side by side`).join("   ")
            : `No flight in this snapshot has ${booking.party_size} seats side by side.`,
        ),
      )
      .catch((error: Error) => setTogether(error.message))
      .finally(() => setLooking(false));
  };

  return (
    <>
      <p className={shared.overlineSplit}>Booking {booking.booking_id}</p>
      <div className={shared.titleRow}>
        <h1 className={shared.titleSplit}>Keep the family together.</h1>
        <StatusBadge tone="caution">Split review</StatusBadge>
      </div>
      <div className={styles.summary}>
        <div>
          <p className={styles.party}>
            {booking.lead_passenger_name}{"   /   "}{travelers(booking.party_size)}{"   /   "}{route(booking.origin_airport, booking.destination_airport)}
          </p>
          <p className={styles.earliest}>Earliest departure {shortDateTime(booking.earliest_acceptable_departure)}</p>
        </div>
        <Button variant="secondary" className={styles.find} disabled={looking} onClick={findTogether}>
          Find a flight together
        </Button>
      </div>
      <hr className={`${shared.rule} ${styles.headRule}`} />

      <div className={shared.columns}>
        <div>
          <div className={styles.first}>
            <div>
              <p className={styles.firstLabel}>First choice</p>
              <p className={styles.firstTitle}>Same flight. Same row.</p>
            </div>
            <p className={styles.firstNote} role="status">
              {together}
            </p>
          </div>

          <h2 className={styles.heading}>Split alternative</h2>
          <p className={styles.sub}>
            {splitSummary(flights)}{" "}
            {assignedCount(places) === 0
              ? "Travelers are not assigned yet."
              : `${assignedCount(places)} of ${booking.party_size} travelers assigned.`}
          </p>

          <div className={styles.cards}>
            {flights.map((flight) => (
              <FlightCard
                key={flight.flight_no}
                flight={flight}
                from={booking.origin_airport}
                to={booking.destination_airport}
                places={places[flight.flight_no]}
                onChange={(index, change) => setPlace(flight.flight_no, index, change)}
              />
            ))}
          </div>

          <div className={styles.guidance}>
            <h3>Before assigning travelers</h3>
            <ol>
              <li>Keep children together with a responsible adult.</li>
              <li>Keep an elderly traveler and one child with another adult.</li>
              <li>If a safe group cannot fit, review other flights with the agent.</li>
            </ol>
          </div>
        </div>

        <ConfirmPanel opened={opened} allocation={{ problems, allocations: problems.length ? undefined : toAllocations(places) }} />
      </div>

      <footer className={`${shared.footer} ${styles.footer}`}>
        Confirmation records your decision. Complete the booking in Southwest’s systems.
      </footer>
    </>
  );
}

const TYPES: { value: TravelerType; label: string }[] = [
  { value: "adult", label: "Adult" },
  { value: "child", label: "Child" },
  { value: "elderly", label: "Elderly" },
];

interface FlightCardProps {
  flight: FlightProposal;
  from: string;
  to: string;
  places: Place[];
  onChange: (index: number, change: Partial<Place>) => void;
}

function FlightCard({ flight, from, to, places, onChange }: FlightCardProps) {
  return (
    <div className={styles.card}>
      <div className={styles.cardHead}>
        <span className={styles.flightNo}>{flight.flight_no}</span>
        <span className={styles.cardDate}>{shortDate(flight.departure_datetime)}</span>
      </div>
      <p className={styles.time}>{clock(flight.departure_datetime)}</p>
      <div className={styles.cardHead}>
        <span className={styles.route}>{route(from, to)}</span>
        <span className={styles.places}>
          {flight.seats_proposed} proposed place{flight.seats_proposed === 1 ? "" : "s"}
        </span>
      </div>
      <ul className={styles.slots}>
        {places.map((place, index) => {
          const label = `${flight.flight_no} place ${index + 1}`;
          return (
            <li key={index}>
              <span>Place {index + 1}</span>
              <input
                type="text"
                value={place.name}
                placeholder="Not assigned"
                maxLength={80}
                aria-label={`${label}: traveler name`}
                onChange={(event) => onChange(index, { name: event.target.value })}
              />
              <select
                value={place.type}
                aria-label={`${label}: traveler type`}
                onChange={(event) => onChange(index, { type: event.target.value as Place["type"] })}
              >
                <option value="">Type</option>
                {TYPES.map((type) => (
                  <option key={type.value} value={type.value}>
                    {type.label}
                  </option>
                ))}
              </select>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
