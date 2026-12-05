import { useMemo, useState } from "react";
import { useQueue } from "../../app/QueueContext";
import { Callout } from "../../components/Callout";
import { LoadError, Loading } from "../../components/PageState";
import { Pagination } from "../../components/Pagination";
import { shortDateTime } from "../../lib/format";
import { BookingInspector, EmptyInspector } from "./BookingInspector";
import { applyFilters, filterChoices, NO_FILTERS, type Filters } from "./filters";
import { QueueFilters } from "./QueueFilters";
import styles from "./QueuePage.module.css";
import { QueueTable } from "./QueueTable";

const PAGE_SIZE = 10;

export function QueuePage() {
  const queue = useQueue();
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [page, setPage] = useState(1);
  const [failure, setFailure] = useState<{ bookingId: string; message: string } | null>(null);

  const rows = queue.rows ?? [];
  const choices = useMemo(() => filterChoices(rows), [rows]);
  const matching = useMemo(() => applyFilters(rows, filters), [rows, filters]);
  const pageCount = Math.max(1, Math.ceil(matching.length / PAGE_SIZE));
  const current = Math.min(page, pageCount); // the last page can empty out as bookings are confirmed
  const visible = matching.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE);

  const confirm = (bookingId: string) => {
    setFailure(null);
    queue.select(bookingId);
    queue.confirm(bookingId).catch((error: Error) => setFailure({ bookingId, message: error.message }));
  };

  const changeFilters = (next: Filters) => {
    setFilters(next);
    setPage(1);
  };

  return (
    <div className={styles.canvas}>
      <div className={styles.page}>
        <main className={styles.main}>
          <h1 className={styles.title}>Rebooking queue</h1>
          <p className={styles.counts}>
            <strong>{queue.rows ? `${rows.length} waiting` : "Loading"}</strong>
            <span>{queue.confirmed.length} confirmed this session</span>
            {queue.asOf && <span className={styles.snapshot}>Seat snapshot · {shortDateTime(queue.asOf)}</span>}
          </p>

          <QueueFilters filters={filters} routes={choices.routes} partySizes={choices.partySizes} onChange={changeFilters} />

          {queue.error && <LoadError message={queue.error} onRetry={queue.reload} />}
          {!queue.rows && !queue.error && <Loading label="Loading the waiting list…" />}

          {failure && (
            <div className={styles.failure}>
              <Callout tone="danger" title={`${failure.bookingId} was not recorded`} role="alert">
                <p>{failure.message}</p>
              </Callout>
            </div>
          )}

          {queue.rows && (
            <>
              {visible.length > 0 ? (
                <QueueTable
                  rows={visible}
                  selectedId={queue.selectedId}
                  confirmingId={queue.confirmingId}
                  onSelect={queue.select}
                  onConfirm={confirm}
                />
              ) : (
                <p className={styles.none}>{rows.length ? "No waiting booking matches these filters." : "No bookings are waiting."}</p>
              )}
              <footer className={styles.footer}>
                <p>
                  Showing {visible.length} of {matching.length} bookings
                </p>
                <Pagination page={current} pageCount={pageCount} onChange={setPage} />
              </footer>
            </>
          )}
        </main>

        {queue.selectedId ? (
          <BookingInspector
            key={queue.selectedId}
            bookingId={queue.selectedId}
            recorded={queue.confirmed.some((item) => item.booking_id === queue.selectedId)}
          />
        ) : <EmptyInspector />}
      </div>
    </div>
  );
}
