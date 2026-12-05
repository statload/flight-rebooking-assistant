import { getConfirmations } from "../../api/client";
import type { ConfirmationRecord } from "../../api/types";
import { Button } from "../../components/Button";
import { LoadError, Loading } from "../../components/PageState";
import { recordedAt, route, shortDateTime, travelers } from "../../lib/format";
import { navigate, paths } from "../../lib/router";
import { useAsync } from "../../lib/useAsync";
import styles from "./ConfirmationLogPage.module.css";

export function ConfirmationLogPage() {
  const log = useAsync(getConfirmations, "confirmations");
  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <div>
          <h1 className={styles.title}>Confirmation log</h1>
          <p className={styles.sub}>Decisions recorded by agents.</p>
        </div>
        {log.state === "ready" && <p className={styles.count}>{log.data.length} recorded</p>}
      </header>

      {log.state === "loading" && <Loading label="Loading the confirmation log…" />}
      {log.state === "error" && <LoadError message={log.message} onRetry={log.retry} />}
      {log.state === "ready" && (
        <div className={styles.card}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th scope="col">Booking / passenger</th>
                <th scope="col">Itinerary</th>
                <th scope="col">Status</th>
                <th scope="col">Recorded</th>
              </tr>
            </thead>
            <tbody>
              {log.data.map((record) => (
                <Row key={record.booking_id} record={record} />
              ))}
            </tbody>
          </table>
          {log.data.length === 0 && (
            <div className={styles.empty}>
              <h2>No confirmations yet</h2>
              <p>After an agent verifies the itinerary and records passenger acceptance, the decision will appear here.</p>
              <Button className={styles.review} onClick={() => navigate(paths.queue)}>
                Review waiting bookings
              </Button>
            </div>
          )}
        </div>
      )}

      <p className={styles.footnote}>A recorded confirmation is an agent decision. Complete the booking in Southwest’s systems.</p>
    </main>
  );
}

function Row({ record }: { record: ConfirmationRecord }) {
  const split = record.flights.length > 1;
  return (
    <tr>
      <td>
        <strong>{record.booking_id}</strong>
        <span>
          {record.lead_passenger_name} · {travelers(record.party_size)}
        </span>
      </td>
      <td>
        <strong>{route(record.origin_airport, record.destination_airport)}</strong>
        {record.flights.map((flight) => (
          <span key={flight.flight_no}>
            {flight.flight_no} · {shortDateTime(flight.departure_datetime)}
            {split && ` · ${travelers(flight.seats_proposed)}${flight.includes_lead_passenger ? ", incl. lead passenger" : ""}`}
          </span>
        ))}
      </td>
      <td>
        <code>{record.suggestion_status}</code>
      </td>
      <td>
        <span>{recordedAt(record.confirmed_at)}</span>
      </td>
    </tr>
  );
}
