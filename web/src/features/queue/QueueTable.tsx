import type { WaitingBooking } from "../../api/types";
import { Button } from "../../components/Button";
import { clock, route, shortDate, shortDateTime, travelers } from "../../lib/format";
import { reviewLabel } from "../booking/reviewLabel";
import styles from "./QueueTable.module.css";

interface Props {
  rows: WaitingBooking[];
  selectedId: string;
  confirmingId: string;
  onSelect: (bookingId: string) => void;
  onConfirm: (bookingId: string) => void;
}

function suggestionLines(row: WaitingBooking): string[] {
  const flights = row.suggested_flights;
  if (!flights.length) return ["No flight met the rules"];
  if (flights.length === 1) return [flights[0].flight_no, shortDateTime(flights[0].departure_datetime)];
  return flights.map((flight) => `${flight.flight_no} · ${travelers(flight.seats_proposed)}`);
}

export function QueueTable({ rows, selectedId, confirmingId, onSelect, onConfirm }: Props) {
  return (
    <div className={styles.scroll}>
      <table className={styles.table}>
        <thead>
          <tr>
            <th scope="col">Booking / passenger</th>
            <th scope="col">Route</th>
            <th scope="col">Earliest</th>
            <th scope="col">Suggested flight</th>
            <th scope="col">Review</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const selected = row.booking_id === selectedId;
            const label = reviewLabel(row.suggestion_status, row.onward_connection_flight_no);
            return (
              <tr key={row.booking_id} className={selected ? styles.selected : undefined} onClick={() => onSelect(row.booking_id)}>
                <td>
                  <button type="button" className={styles.id} aria-pressed={selected} onClick={() => onSelect(row.booking_id)}>
                    {row.booking_id}
                  </button>
                  <span className={styles.passenger}>
                    {row.lead_passenger_name} · {travelers(row.party_size)}
                  </span>
                </td>
                <td className={styles.route}>{route(row.origin_airport, row.destination_airport)}</td>
                <td className={styles.earliest}>
                  {shortDate(row.earliest_acceptable_departure)}
                  <br />
                  {clock(row.earliest_acceptable_departure)}
                </td>
                <td>
                  <div className={styles.suggestion}>
                    <div>
                      {suggestionLines(row).map((line) => (
                        <span key={line}>{line}</span>
                      ))}
                    </div>
                    {row.suggested_flights.length > 0 && (
                      <Button
                        size="small"
                        variant="secondary"
                        disabled={confirmingId === row.booking_id}
                        onClick={(event) => {
                          event.stopPropagation();
                          onConfirm(row.booking_id);
                        }}
                      >
                        {confirmingId === row.booking_id ? "Recording…" : "Confirm"}
                      </Button>
                    )}
                  </div>
                </td>
                <td className={label.attention === "connection" ? styles.attention : styles.review}>
                  {label.text}
                  <code className={styles.status}>{row.suggestion_status}</code>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
