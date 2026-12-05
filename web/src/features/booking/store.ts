import { getReason, openBooking } from "../../api/client";
import type { OpenedBooking, Reason } from "../../api/types";

// Opened bookings and their reasons, kept for the session so that moving between the queue
// and the review page never asks the service (or the model) for the same thing twice.

const opened = new Map<string, Promise<OpenedBooking>>();
const reasons = new Map<string, Promise<Reason>>();

function remember<T>(cache: Map<string, Promise<T>>, id: string, load: () => Promise<T>) {
  let pending = cache.get(id);
  if (!pending) {
    pending = load();
    cache.set(id, pending);
    pending.catch(() => cache.delete(id)); // a failure is not remembered: the next attempt asks again
  }
  return pending;
}

export const loadBooking = (id: string) => remember(opened, id, () => openBooking(id));

export function loadReason(id: string) {
  const pending = remember(reasons, id, async () => (await loadBooking(id)).explanation ?? getReason(id));
  // The service's standard text means the model could not be reached: ask again next time.
  pending.then((reason) => reason.source === "fallback" && reasons.delete(id)).catch(() => {});
  return pending;
}

/** What the model wrote about the one suggestion shown, or its overall summary when there is none. */
export const reasonText = (reason: Reason) => Object.values(reason.option_explanations)[0] ?? reason.summary;
