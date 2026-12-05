import { useState } from "react";
import type { Confirmation, FlightAllocation, OpenedBooking } from "../../api/types";
import { useQueue } from "../../app/QueueContext";
import { Button } from "../../components/Button";
import { Callout } from "../../components/Callout";
import { Checkbox } from "../../components/Checkbox";
import { Link } from "../../components/Link";
import { paths } from "../../lib/router";
import { checklistFor } from "../booking/checklist";
import styles from "./ConfirmPanel.module.css";

interface Props {
  opened: OpenedBooking;
  /** A split's traveler allocation: what is still wrong with it, and the allocation once nothing is. */
  allocation?: { problems: string[]; allocations?: FlightAllocation[] };
}

/** The agent's checks and the Record confirmation button. Nothing is recorded until every box is
 *  ticked and, for a split, every traveler is safely assigned to a flight. */
export function ConfirmPanel({ opened, allocation }: Props) {
  const queue = useQueue();
  const { booking } = opened;
  const split = opened.suggestion_status === "split_party_confirm";
  const { checks, acceptance } = checklistFor(opened);
  const [ticked, setTicked] = useState<Set<string>>(new Set());
  const [error, setError] = useState("");
  const recorded = queue.confirmed.find((item) => item.booking_id === booking.booking_id);
  const recording = queue.confirmingId === booking.booking_id;
  const assigned = !allocation?.problems.length;
  const complete = assigned && [...checks, acceptance].every((item) => ticked.has(item));

  const toggle = (item: string) => (checked: boolean) =>
    setTicked((current) => {
      const next = new Set(current);
      if (checked) next.add(item);
      else next.delete(item);
      return next;
    });

  const record = () => {
    setError("");
    queue.confirm(booking.booking_id, allocation?.allocations).catch((failure: Error) => setError(failure.message));
  };

  const box = (item: string) => (
    <Checkbox key={item} label={item} checked={ticked.has(item)} onChange={toggle(item)} disabled={recording} />
  );

  if (recorded) return <Recorded confirmation={recorded} />;

  if (opened.suggestion_status === "no_option_found") {
    return (
      <aside className={styles.panel}>
        <h2 className={styles.title}>Nothing to confirm</h2>
        <p className={styles.subtitle}>No flight met the rules. The booking stays in the waiting list.</p>
      </aside>
    );
  }

  const submit = (
    <div className={styles.submit}>
      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      <Button block disabled={!complete || recording} onClick={record}>
        {recording ? "Recording…" : "Record confirmation"}
      </Button>
    </div>
  );

  if (split) {
    return (
      <aside className={`${styles.panel} ${styles.split}`}>
        <h2 className={styles.title}>Before you confirm</h2>
        <Callout tone="caution" size="dense" title={assigned ? "Travelers assigned" : "Traveler details needed"}>
          <p>
            {assigned
              ? "Read the allocation back to the family before you record it."
              : allocation?.problems[0].startsWith("Enter")
                ? "Confirm names, ages and relationships before assigning either flight."
                : allocation?.problems[0]}
          </p>
        </Callout>
        <fieldset className={styles.checks}>
          <legend className={styles.eyebrow}>Required before confirmation</legend>
          {checks.map(box)}
        </fieldset>
        <div className={styles.acceptance}>
          <p className={styles.lead}>The family has the final say.</p>
          <p className={styles.note}>Explain who travels on each flight and ask the family to accept the split.</p>
          {box(acceptance)}
        </div>
        {submit}
        <p className={styles.hint}>{assigned ? "Complete the checks to continue." : "Assign every traveler and complete the checks to continue."}</p>
      </aside>
    );
  }

  return (
    <aside className={styles.panel}>
      <h2 className={styles.title}>Before you confirm</h2>
      <p className={styles.subtitle}>Agent review</p>
      <div className={styles.body}>
        {booking.onward_connection_flight_no && (
          <Callout tone="caution" size="regular" title="Onward connection needs checking">
            <p>Verify {booking.onward_connection_flight_no} before offering this flight to the traveler.</p>
          </Callout>
        )}
        <div className={styles.checks}>
          {checks.map(box)}
          {box(acceptance)}
        </div>
      </div>
      <div className={styles.decision}>
        <p className={styles.lead}>This records your decision.</p>
        <p className={styles.noteLoose}>Complete the booking in Southwest’s own systems.</p>
      </div>
      {submit}
      <p className={styles.hint}>Complete all checks to continue</p>
    </aside>
  );
}

function Recorded({ confirmation }: { confirmation: Confirmation }) {
  return (
    <aside className={styles.panel} role="status">
      <h2 className={styles.title}>Confirmation recorded</h2>
      <p className={styles.subtitle}>
        {confirmation.booking_id} has left the waiting list. {confirmation.note}
      </p>
      <div className={styles.links}>
        <Link href={paths.queue}>Back to the queue</Link>
        <Link href={paths.log}>Open the confirmation log</Link>
      </div>
    </aside>
  );
}
