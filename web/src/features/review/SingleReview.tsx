import type { OpenedBooking } from "../../api/types";
import { FlightStatus, StatusBadge } from "../../components/StatusBadge";
import { clock, longDate, shortDateTime, travelers } from "../../lib/format";
import { fareLines, noOptionReasons, waiverLabel } from "../booking/fare";
import { Reason } from "../booking/Reason";
import { reviewLabel } from "../booking/reviewLabel";
import { ConfirmPanel } from "./ConfirmPanel";
import shared from "./review.module.css";
import styles from "./SingleReview.module.css";

/** One flight for the whole party (or no flight at all). */
export function SingleReview({ opened }: { opened: OpenedBooking }) {
  const { booking } = opened;
  const flight = opened.options[0]?.flights[0];
  const label = reviewLabel(opened.suggestion_status, booking.onward_connection_flight_no);
  const fare = fareLines(opened);
  const seating =
    booking.party_size === 1 ? "not required for this solo traveler" : `needed for this party of ${booking.party_size}; verify on the seat map`;

  return (
    <>
      <p className={shared.overline}>{booking.booking_id}</p>
      <div className={shared.titleRow}>
        <h1 className={shared.title}>{booking.lead_passenger_name}</h1>
        <StatusBadge tone={label.attention === "none" ? "neutral" : "caution"}>{label.text}</StatusBadge>
      </div>
      <p className={styles.meta}>
        {travelers(booking.party_size)}{"  ·  "}Earliest departure {shortDateTime(booking.earliest_acceptable_departure)}
      </p>
      <hr className={`${shared.rule} ${styles.headRule}`} />

      <div className={shared.columns}>
        <div>
          <h2 className={styles.eyebrow}>Suggested itinerary</h2>
          {flight ? (
            <>
              <div className={styles.flightHead}>
                <span className={styles.flightNo}>{flight.flight_no}</span>
                <FlightStatus status={flight.flight_status} pill />
              </div>
              <div className={styles.journey}>
                <Stop airport={booking.origin_airport} at={flight.departure_datetime} />
                <span className={styles.line} />
                <span className={styles.arrow}>→</span>
                <Stop airport={booking.destination_airport} at={flight.arrival_datetime} />
              </div>
              <p className={styles.seats}>
                <strong>{flight.open_seats_total} seats open</strong>
                <span>
                  {flight.open_seats_adjacent_max} side by side · {seating}
                </span>
              </p>
            </>
          ) : (
            <div className={styles.none}>
              <p className={styles.flightNo}>No flight met the rules</p>
              {noOptionReasons(opened).map((reason) => (
                <p key={reason}>{reason}</p>
              ))}
            </div>
          )}

          <hr className={`${shared.rule} ${styles.sectionRule}`} />
          <section className={styles.fare}>
            <div>
              <h2 className={styles.sectionTitle}>Fare &amp; waiver</h2>
              <p className={styles.amount}>{fare.amount}</p>
              <p className={styles.muted}>{booking.waiver_eligible ? "Original fare carries over" : "Original fare paid"}</p>
            </div>
            <div className={styles.fareRules}>
              <p className={booking.waiver_eligible ? styles.waiverYes : styles.waiverNo}>{waiverLabel(booking.waiver_eligible)}</p>
              {fare.points.map((point) => (
                <p key={point}>{point}</p>
              ))}
              <p className={styles.muted}>{fare.footnote}</p>
            </div>
          </section>

          <hr className={`${shared.rule} ${styles.sectionRule}`} />
          <section className={styles.why}>
            <h2 className={styles.whyTitle}>Why this option</h2>
            <Reason bookingId={booking.booking_id} />
          </section>
        </div>

        <ConfirmPanel opened={opened} />
      </div>

      <footer className={`${shared.footer} ${styles.footer}`}>Denver storm rebooking</footer>
    </>
  );
}

function Stop({ airport, at }: { airport: string; at: string }) {
  return (
    <div>
      <p className={styles.airport}>{airport}</p>
      <p className={styles.time}>{clock(at)}</p>
      <p className={styles.date}>{longDate(at)}</p>
    </div>
  );
}
