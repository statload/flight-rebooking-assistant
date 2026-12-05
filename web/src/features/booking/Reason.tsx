import { LoadError, TextSkeleton } from "../../components/PageState";
import { useAsync } from "../../lib/useAsync";
import { loadReason, reasonText } from "./store";
import styles from "./Reason.module.css";

/** The model's short reason for the suggestion. It loads on its own, after the facts are on screen. */
export function Reason({ bookingId }: { bookingId: string }) {
  const reason = useAsync(() => loadReason(bookingId), bookingId);

  if (reason.state === "loading") return <TextSkeleton label="The model is writing the reason" />;
  if (reason.state === "error") return <LoadError message={reason.message} onRetry={reason.retry} />;
  return (
    <div className={styles.reason}>
      <p>{reasonText(reason.data)}</p>
      {reason.data.source === "fallback" && <p className={styles.source}>The model was unavailable, so this is the service's standard text.</p>}
    </div>
  );
}
