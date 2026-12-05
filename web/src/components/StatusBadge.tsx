import type { ReactNode } from "react";
import styles from "./StatusBadge.module.css";

export type Tone = "positive" | "caution" | "neutral";

export function StatusBadge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return <span className={`${styles.badge} ${styles[tone]}`}>{children}</span>;
}

/** A flight's status with its dot: a pill on the review page, plain text in the inspector. */
export function FlightStatus({ status, pill }: { status: string; pill?: boolean }) {
  const tone = status === "scheduled" ? styles.positive : styles.caution;
  return (
    <span className={`${styles.flight} ${tone} ${pill ? styles.pill : styles.plain}`}>
      <span className={styles.dot} />
      {status.charAt(0).toUpperCase() + status.slice(1)}
    </span>
  );
}
