import { AppHeader } from "../components/AppHeader";
import { Link } from "../components/Link";
import { ConfirmationLogPage } from "../features/log/ConfirmationLogPage";
import { QueuePage } from "../features/queue/QueuePage";
import { ReviewPage } from "../features/review/ReviewPage";
import { parse, paths, usePathname } from "../lib/router";
import { QueueProvider } from "./QueueContext";

export function App() {
  const route = parse(usePathname());
  return (
    <QueueProvider>
      <AppHeader page={route.page} />
      {route.page === "queue" && <QueuePage />}
      {route.page === "review" && <ReviewPage key={route.bookingId} bookingId={route.bookingId} />}
      {route.page === "log" && <ConfirmationLogPage />}
      {route.page === "not-found" && (
        <main style={{ padding: "var(--space-8)" }}>
          <h1>Page not found</h1>
          <Link href={paths.queue}>Back to the rebooking queue</Link>
        </main>
      )}
    </QueueProvider>
  );
}
