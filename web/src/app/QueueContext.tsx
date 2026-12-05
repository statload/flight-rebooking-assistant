import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { confirmBooking, getWaitingList } from "../api/client";
import type { Confirmation, FlightAllocation, WaitingBooking } from "../api/types";

interface Queue {
  /** null while the first load is running. */
  rows: WaitingBooking[] | null;
  asOf: string;
  error: string;
  reload: () => void;
  /** Confirmations recorded from this browser session, newest first. */
  confirmed: Confirmation[];
  confirmingId: string;
  /** Records the agent's decision, with the traveler allocation of a split when there is one.
   *  Rejects with the service's message if it could not be recorded. */
  confirm: (bookingId: string, allocations?: FlightAllocation[]) => Promise<Confirmation>;
  selectedId: string;
  select: (bookingId: string) => void;
}

const QueueContext = createContext<Queue | null>(null);

// The selected booking is kept in the address (/?booking=BKG-10039) so a view can be linked to.
const SELECTED_PARAM = "booking";

function selectedFromAddress(): string {
  const id = new URLSearchParams(window.location.search).get(SELECTED_PARAM) ?? "";
  return /^BKG-\d+$/.test(id) ? id : "";
}

export function QueueProvider({ children }: { children: ReactNode }) {
  const [rows, setRows] = useState<WaitingBooking[] | null>(null);
  const [asOf, setAsOf] = useState("");
  const [error, setError] = useState("");
  const [confirmed, setConfirmed] = useState<Confirmation[]>([]);
  const [confirmingId, setConfirmingId] = useState("");
  const [selectedId, setSelectedId] = useState(selectedFromAddress);

  const select = useCallback((bookingId: string) => {
    setSelectedId(bookingId);
    const address = new URL(window.location.href);
    address.searchParams.set(SELECTED_PARAM, bookingId);
    window.history.replaceState(null, "", address);
  }, []);

  const reload = useCallback(() => {
    setError("");
    getWaitingList().then(
      (list) => {
        setRows(list.bookings);
        setAsOf(list.as_of);
      },
      (failure: Error) => setError(failure.message),
    );
  }, []);

  useEffect(reload, [reload]);

  const confirm = useCallback(async (bookingId: string, allocations?: FlightAllocation[]) => {
    setConfirmingId(bookingId);
    try {
      const confirmation = await confirmBooking(bookingId, allocations);
      setConfirmed((list) => [confirmation, ...list]);
      setRows((list) => list?.filter((row) => row.booking_id !== bookingId) ?? null);
      return confirmation;
    } finally {
      setConfirmingId("");
    }
  }, []);

  const value = useMemo(
    () => ({ rows, asOf, error, reload, confirmed, confirmingId, confirm, selectedId, select }),
    [rows, asOf, error, reload, confirmed, confirmingId, confirm, selectedId, select],
  );
  return <QueueContext.Provider value={value}>{children}</QueueContext.Provider>;
}

export function useQueue(): Queue {
  const queue = useContext(QueueContext);
  if (!queue) throw new Error("useQueue must be used inside QueueProvider");
  return queue;
}
