import { useCallback, useEffect, useRef, useState } from "react";
import {
  confirmBooking,
  getWaitingList,
  openBooking,
  type Confirmation,
  type FlightProposal,
  type OpenedBooking,
  type SuggestionStatus,
  type WaitingBooking,
  type WaitingFlight,
} from "./api";

const STATUS_TEXT: Record<SuggestionStatus, string> = {
  ready_to_confirm: "Ready to confirm",
  split_party_confirm: "Split party",
  no_option_found: "No option found",
};

const when = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

const people = (n: number) => `${n} passenger${n === 1 ? "" : "s"}`;

function StatusBadge({ status }: { status: SuggestionStatus }) {
  return (
    <span className={`badge ${status}`} title={STATUS_TEXT[status]}>
      {status}
    </span>
  );
}

function who(flight: WaitingFlight, partySize: number) {
  if (flight.seats_proposed === partySize) return partySize === 1 ? "Lead passenger" : `All ${partySize} together`;
  if (!flight.includes_lead_passenger) return people(flight.seats_proposed);
  const others = flight.seats_proposed - 1;
  return others ? `Lead passenger + ${others}, seated together` : "Lead passenger";
}

function SuggestionSummary({ row }: { row: WaitingBooking }) {
  if (row.suggestion_status === "no_option_found") return <span className="muted">No flight met the rules</span>;
  return (
    <>
      {row.suggested_flights.map((f) => (
        <div key={f.flight_no}>
          <strong>{f.flight_no}</strong> · {when(f.departure_datetime)}
          {row.suggested_flights.length > 1 && <span className="muted"> · {f.seats_proposed} of {row.party_size}</span>}
        </div>
      ))}
    </>
  );
}

function FlightCard({ flight, partySize }: { flight: FlightProposal; partySize: number }) {
  return (
    <div className="flight">
      <div className="flight-head">
        <span className="flight-no">{flight.flight_no}</span>
        <span>{who(flight, partySize)}</span>
      </div>
      <dl>
        <div><dt>Departs</dt><dd>{when(flight.departure_datetime)}</dd></div>
        <div><dt>Open seats</dt><dd>{flight.open_seats_total}</dd></div>
        <div><dt>Side by side</dt><dd>{flight.open_seats_adjacent_max}</dd></div>
        <div><dt>Status</dt><dd className={flight.flight_status === "delayed" ? "warn" : ""}>{flight.flight_status}</dd></div>
      </dl>
      {flight.weather_risk_flag && <p className="warn small">Weather risk flagged on this flight.</p>}
    </div>
  );
}

type Panel =
  | { kind: "empty" }
  | { kind: "loading"; id: string }
  | { kind: "error"; id: string; message: string }
  | { kind: "open"; data: OpenedBooking; confirmed?: Confirmation; confirming?: boolean; confirmError?: string };

export function App() {
  const [rows, setRows] = useState<WaitingBooking[] | null>(null);
  const [asOf, setAsOf] = useState("");
  const [listError, setListError] = useState("");
  const [panel, setPanel] = useState<Panel>({ kind: "empty" });
  const [busyRow, setBusyRow] = useState("");
  const [done, setDone] = useState<Confirmation[]>([]);
  const detail = useRef<HTMLElement>(null);

  const loadList = useCallback(() => {
    setListError("");
    getWaitingList()
      .then((list) => {
        setRows(list.bookings);
        setAsOf(list.as_of);
      })
      .catch((error: Error) => setListError(error.message));
  }, []);

  useEffect(loadList, [loadList]);

  const open = (id: string) => {
    setPanel({ kind: "loading", id });
    openBooking(id)
      .then((data) => setPanel({ kind: "open", data }))
      .catch((error: Error) => setPanel({ kind: "error", id, message: error.message }));
  };

  const confirm = async (id: string) => {
    setBusyRow(id);
    setPanel((p) => (p.kind === "open" && p.data.booking.booking_id === id ? { ...p, confirming: true, confirmError: "" } : p));
    try {
      const confirmation = await confirmBooking(id);
      setDone((list) => [confirmation, ...list]);
      setRows((list) => list?.filter((row) => row.booking_id !== id) ?? null);
      detail.current?.scrollTo({ top: 0 });
      setPanel((p) =>
        p.kind === "open" && p.data.booking.booking_id === id ? { kind: "open", data: p.data, confirmed: confirmation } : p,
      );
    } catch (error) {
      const message = (error as Error).message;
      setPanel((p) =>
        p.kind === "open" && p.data.booking.booking_id === id
          ? { ...p, confirming: false, confirmError: message }
          : { kind: "error", id, message },
      );
    } finally {
      setBusyRow("");
    }
  };

  const openId = panel.kind === "open" ? panel.data.booking.booking_id : panel.kind === "empty" ? "" : panel.id;

  return (
    <div className="page">
      <header>
        <div>
          <h1>Denver storm rebooking</h1>
          <p className="muted">
            The assistant suggests. Confirm records your decision; the flight is booked in Southwest's own systems.
          </p>
        </div>
        <div className="counts">
          <span><strong>{rows?.length ?? "–"}</strong> waiting</span>
          <span><strong>{done.length}</strong> confirmed this session</span>
          {asOf && <span className="muted">Availability as of {when(asOf)}</span>}
        </div>
      </header>

      <main>
        <section className="list" aria-label="Bookings waiting for rebooking">
          {listError && (
            <div className="notice error">
              {listError} <button onClick={loadList}>Try again</button>
            </div>
          )}
          {!rows && !listError && <p className="muted pad">Loading the waiting list…</p>}
          {rows && rows.length === 0 && <p className="muted pad">No bookings are waiting.</p>}
          {rows && rows.length > 0 && (
            <table>
              <thead>
                <tr>
                  <th>Booking</th>
                  <th>Lead passenger</th>
                  <th>Party</th>
                  <th>Route</th>
                  <th>Earliest departure</th>
                  <th>Suggested rebooking</th>
                  <th>Status</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr
                    key={row.booking_id}
                    className={row.booking_id === openId ? "selected" : ""}
                    onClick={() => open(row.booking_id)}
                  >
                    <td><button className="link" onClick={() => open(row.booking_id)}>{row.booking_id}</button></td>
                    <td>{row.lead_passenger_name}</td>
                    <td>{row.party_size}</td>
                    <td>{row.origin_airport} → {row.destination_airport}</td>
                    <td>{when(row.earliest_acceptable_departure)}</td>
                    <td><SuggestionSummary row={row} /></td>
                    <td><StatusBadge status={row.suggestion_status} /></td>
                    <td>
                      <button
                        className="confirm"
                        disabled={row.suggestion_status === "no_option_found" || busyRow === row.booking_id}
                        onClick={(event) => {
                          event.stopPropagation();
                          confirm(row.booking_id);
                        }}
                      >
                        {busyRow === row.booking_id ? "Confirming…" : "Confirm"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <aside className="detail" aria-label="Opened booking" ref={detail}>
          {panel.kind === "empty" && <p className="muted pad">Open a booking to see its flight, seats, waiver status and the reason.</p>}
          {panel.kind === "loading" && <p className="muted pad">Opening {panel.id}…</p>}
          {panel.kind === "error" && (
            <div className="notice error">
              {panel.id}: {panel.message} <button onClick={() => open(panel.id)}>Try again</button>
            </div>
          )}
          {panel.kind === "open" && (
            <Opened
              panel={panel}
              onConfirm={() => confirm(panel.data.booking.booking_id)}
            />
          )}
        </aside>
      </main>
    </div>
  );
}

function Opened({ panel, onConfirm }: { panel: Extract<Panel, { kind: "open" }>; onConfirm: () => void }) {
  const { data, confirmed } = panel;
  const { booking } = data;
  const option = data.options[0];
  const reason = data.explanation?.option_explanations["OPT-1"] ?? data.explanation?.summary;
  const noOption = data.suggestion_status === "no_option_found";

  return (
    <div className="opened">
      <div className="opened-head">
        <div>
          <h2>{booking.booking_id}</h2>
          <p>
            {booking.lead_passenger_name} · party of {booking.party_size} · {booking.origin_airport} → {booking.destination_airport}
          </p>
          <p className="muted small">Earliest acceptable departure {when(booking.earliest_acceptable_departure)}</p>
        </div>
        <StatusBadge status={data.suggestion_status} />
      </div>

      {confirmed && (
        <div className="notice success">
          <strong>Confirmed.</strong> Your decision is recorded and the booking has left the waiting list. {confirmed.note}
        </div>
      )}

      <div className={`waiver ${booking.waiver_eligible ? "yes" : "no"}`}>
        <strong>waiver_eligible: {String(booking.waiver_eligible)}</strong>
        <span>
          {booking.waiver_eligible
            ? "Storm waiver applies: no fare difference, no change fees."
            : `Outside the waiver: original ${booking.fare_class} fare rules apply.`}
        </span>
      </div>

      {noOption ? (
        <div className="notice">
          <strong>No flight met the rules.</strong>
          <ul>
            {[...data.escalation_reasons, ...data.unresolved_reasons].map((text) => <li key={text}>{text}</li>)}
          </ul>
          <p>There is nothing to confirm. Look for alternatives outside this page.</p>
        </div>
      ) : (
        <>
          {data.suggestion_status === "split_party_confirm" && (
            <p className="split-note">
              The party cannot sit side by side on one flight, so it is split across {option.flights.length} flights.
              Ask the family before confirming.
            </p>
          )}
          {option.flights.map((flight) => (
            <FlightCard key={flight.flight_no} flight={flight} partySize={booking.party_size} />
          ))}
        </>
      )}

      {reason && (
        <div className="reason">
          <h3>{data.explanation?.source === "openrouter" ? "Why the model suggests this" : "Reason (model unavailable, standard text)"}</h3>
          <p>{reason}</p>
        </div>
      )}

      {!noOption && (
        <>
          <p className="small muted">{option.fare_treatment.summary}</p>
          {booking.agent_note && <p className="small"><strong>Agent note:</strong> {booking.agent_note}</p>}
          {!confirmed && (
            <div className="actions">
              {panel.confirmError && <span className="warn">{panel.confirmError}</span>}
              <button className="confirm big" disabled={panel.confirming} onClick={onConfirm}>
                {panel.confirming ? "Confirming…" : "Confirm"}
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
