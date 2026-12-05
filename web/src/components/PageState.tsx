import { Button } from "./Button";
import { Callout } from "./Callout";
import styles from "./PageState.module.css";

export function Loading({ label }: { label: string }) {
  return (
    <p className={styles.loading} role="status">
      {label}
    </p>
  );
}

export function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <Callout tone="danger" title="This could not be loaded" role="alert">
      <p>{message}</p>
      <Button variant="secondary" className={styles.retry} onClick={onRetry}>
        Try again
      </Button>
    </Callout>
  );
}

/** Placeholder lines for text that is still being written. */
export function TextSkeleton({ lines = 3, label }: { lines?: number; label: string }) {
  return (
    <div className={styles.skeleton} role="status" aria-label={label}>
      {Array.from({ length: lines }, (_, index) => (
        <span key={index} />
      ))}
    </div>
  );
}
