import type { ReactNode } from "react";
import styles from "./Callout.module.css";

interface Props {
  tone: "caution" | "positive" | "danger" | "neutral";
  title: string;
  children?: ReactNode;
  size?: "compact" | "regular" | "dense";
  role?: "alert" | "status";
}

export function Callout({ tone, title, children, size = "dense", role }: Props) {
  return (
    <div className={`${styles.callout} ${styles[tone]} ${styles[size]}`} role={role}>
      <p className={styles.title}>{title}</p>
      {children && <div className={styles.body}>{children}</div>}
    </div>
  );
}
