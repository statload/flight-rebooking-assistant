import type { FlightProposal, OpenedBooking } from "../../api/types";
import { Button } from "../../components/Button";
import { Callout } from "../../components/Callout";
import { LoadError, Loading } from "../../components/PageState";
import { FlightStatus, StatusBadge } from "../../components/StatusBadge";
import { clock, dayAndMonth, shortDateTime, travelers } from "../../lib/format";
import { navigate, paths } from "../../lib/router";
import { useAsync } from "../../lib/useAsync";
import { Reason } from "../booking/Reason";
import { inspectorFare, noOptionReasons, waiverLabel } from "../booking/fare";
import { whoIsOnFlight } from "../booking/seating";
import { loadBooking } from "../booking/store";
import styles from "./BookingInspector.module.css";

export function BookingInspector({ bookingId, recorded }: { bookingId: string; recorded: boolean }) {
  const opened = useAsync(() => loadBooking(bookingId), bookingId);
  return (
    <aside className={styles.inspector} aria-label="Selected booking">
      <p className={styles.eyebrow}>Selected booking</p>
      {opened.state === "loading" && <Loading label={`Opening ${bookingId}…`} />}
      {opened.state === "error" && <LoadError message={opened.message} onRetry={opened.retry} />}
      {opened.state === "ready" && <Opened opened={opened.data} recorded={recorded} />}
    </aside>
  );
}

export function EmptyInspector() {
  return (
    <aside className={styles.inspector} aria-label="Selected booking">
      <p className={styles.eyebrow}>Selected booking</p>
      <p className={styles.empty}>Select a booking to review its suggested itinerary.</p>
    </aside>
  );
}

function Flight({ flight, partySize, split }: { flight: FlightProposal; partySize: number; split: boolean }) {
  return (
    <>
      <div className={styles.times}>
        <div>
          <p className={styles.time}>{clock(flight.departure_datetime)}</p>
          <p className={styles.date}>{dayAndMonth(flight.departure_datetime)}</p>
        </div>
        <div>
          <p className={styles.time}>{clock(flight.arrival_datetime)}</p>
          <p className={styles.date}>{dayAndMonth(flight.arrival_datetime)}</p>
        </div>
      </div>
      <div className={styles.flight}>
        <div className={styles.flightHead}>
          <span className={styles.flightNo}>{flight.flight_no}</span>
          <FlightStatus status={flight.flight_status} />
        </div>
        {split && <p className={styles.fact}>{whoIsOnFlight(flight, partySize)}</p>}
        <p className={styles.fact}>
          {flight.open_seats_total} seats open · {flight.open_seats_adjacent_max} side by side
        </p>
      </div>
    </>
  );
}

function Opened({ opened, recorded }: { opened: OpenedBooking; recorded: boolean }) {
  const { booking } = opened;
  const option = opened.options[0];
  const split = opened.suggestion_status === "split_party_confirm";
  const fare = inspectorFare(opened);

  return (
    <>
      <h2 className={styles.id}>{booking.booking_id}</h2>
      <p className={styles.name}>{booking.lead_passenger_name}</p>
      <p className={styles.party}>
        {travelers(booking.party_size)} · {booking.fare_class}
      </p>

      <section className={styles.itinerary}>
        <h3 className={styles.sectionTitle}>Suggested itinerary</h3>
        <p className={styles.airports}>
          <span>{booking.origin_airport}</span>
          <span className={styles.arrow}>→</span>
          <span>{booking.destination_airport}</span>
        </p>
        {option ? (
          option.flights.map((flight) => <Flight key={flight.flight_no} flight={flight} partySize={booking.party_size} split={split} />)
        ) : (
          <div className={styles.flight}>
            <p className={styles.flightNo}>No flight met the rules</p>
            {noOptionReasons(opened).map((reason) => (
              <p key={reason} className={styles.fact}>
                {reason}
              </p>
            ))}
          </div>
        )}
        <p className={styles.earliest}>Earliest accepted: {shortDateTime(booking.earliest_acceptable_departure)}</p>
      </section>

      <section className={styles.fare}>
        <StatusBadge tone={booking.waiver_eligible ? "positive" : "neutral"}>{waiverLabel(booking.waiver_eligible)}</StatusBadge>
        <p className={styles.amount}>{fare.amount}</p>
        <p className={styles.fareLine}>{fare.headline}</p>
        <p className={styles.fareDetail}>{fare.detail}</p>
      </section>

      {booking.onward_connection_flight_no && option && (
        <div className={styles.callout}>
          <Callout tone="caution" size="compact" title="Check onward connection">
            <p>Verify {booking.onward_connection_flight_no} before offering this flight.</p>
          </Callout>
        </div>
      )}

      <section className={styles.why}>
        <h3 className={styles.sectionTitle}>Why this option</h3>
        <Reason bookingId={booking.booking_id} />
      </section>

      {recorded ? (
        <p className={styles.recorded} role="status">
          Confirmation recorded. Complete the booking in Southwest’s own systems.
        </p>
      ) : (
        <div className={styles.actions}>
          <Button block onClick={() => navigate(paths.review(booking.booking_id))}>
            Review booking
          </Button>
          <p className={styles.footnote}>Review the itinerary and passenger acceptance before recording.</p>
        </div>
      )}
    </>
  );
}
