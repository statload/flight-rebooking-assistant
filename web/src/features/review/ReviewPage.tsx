import type { OpenedBooking } from "../../api/types";
import { Link } from "../../components/Link";
import { LoadError, Loading } from "../../components/PageState";
import { datedTime } from "../../lib/format";
import { paths } from "../../lib/router";
import { useAsync } from "../../lib/useAsync";
import { loadBooking } from "../booking/store";
import styles from "./ReviewPage.module.css";
import { SingleReview } from "./SingleReview";
import { SplitReview } from "./SplitReview";

export function ReviewPage({ bookingId }: { bookingId: string }) {
  const opened = useAsync(() => loadBooking(bookingId), bookingId);
  const split = opened.state === "ready" && opened.data.suggestion_status === "split_party_confirm";

  return (
    <main className={styles.page}>
      <div className={styles.top}>
        <nav className={split ? styles.breadcrumbSplit : styles.breadcrumb} aria-label="Breadcrumb">
          <Link href={paths.queue}>All bookings</Link>
          {"  /  "}
          {bookingId}
          {split && "  /  Split review"}
        </nav>
        {opened.state === "ready" && <p className={styles.snapshot}>Availability snapshot · {datedTime(opened.data.as_of)}</p>}
      </div>
      {opened.state === "loading" && <Loading label={`Opening ${bookingId}…`} />}
      {opened.state === "error" && <LoadError message={opened.message} onRetry={opened.retry} />}
      {opened.state === "ready" && <Review opened={opened.data} />}
    </main>
  );
}

function Review({ opened }: { opened: OpenedBooking }) {
  return opened.suggestion_status === "split_party_confirm" ? <SplitReview opened={opened} /> : <SingleReview opened={opened} />;
}
