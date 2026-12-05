// The service sends wall-clock datetimes with no time zone, as in the supplied CSVs
// ("2026-11-19T16:30:00"). They are shown as written, never shifted to the browser's zone.

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

function parts(iso: string) {
  const [date, time = ""] = iso.split("T");
  const [year, month, day] = date.split("-").map(Number);
  return { year, month: MONTHS[month - 1], day, time: time.slice(0, 5) };
}

/** 16:30 */
export const clock = (iso: string) => parts(iso).time;

/** 19 Nov */
export const shortDate = (iso: string) => {
  const { day, month } = parts(iso);
  return `${day} ${month.slice(0, 3)}`;
};

/** 19 Nov, 16:30 */
export const shortDateTime = (iso: string) => `${shortDate(iso)}, ${clock(iso)}`;

/** 19 November 2026 */
export const longDate = (iso: string) => {
  const { day, month, year } = parts(iso);
  return `${day} ${month} ${year}`;
};

/** 19 November */
export const dayAndMonth = (iso: string) => {
  const { day, month } = parts(iso);
  return `${day} ${month}`;
};

/** 18 Nov 2026, 05:00 */
export const datedTime = (iso: string) => {
  const { day, month, year, time } = parts(iso);
  return `${day} ${month.slice(0, 3)} ${year}, ${time}`;
};

/** A recorded timestamp (UTC from the database) in the agent's own time zone. */
export const recordedAt = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export const travelers = (count: number) => `${count} traveler${count === 1 ? "" : "s"}`;

export const usd = (amount: string) => `USD ${Number(amount).toFixed(2)}`;

export const dollars = (amount: string) => `$${Number(amount).toFixed(2)}`;

export const route = (from: string, to: string) => `${from} → ${to}`;
