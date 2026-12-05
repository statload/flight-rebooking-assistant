import type { SuggestionStatus, WaitingBooking } from "../../api/types";
import { route } from "../../lib/format";

export interface Filters {
  search: string;
  route: string;
  partySize: string;
  status: "" | SuggestionStatus;
}

export const NO_FILTERS: Filters = { search: "", route: "", partySize: "", status: "" };

export function applyFilters(rows: WaitingBooking[], filters: Filters): WaitingBooking[] {
  const search = filters.search.trim().toLowerCase();
  return rows.filter(
    (row) =>
      (!search || row.booking_id.toLowerCase().includes(search) || row.lead_passenger_name.toLowerCase().includes(search)) &&
      (!filters.route || route(row.origin_airport, row.destination_airport) === filters.route) &&
      (!filters.partySize || String(row.party_size) === filters.partySize) &&
      (!filters.status || row.suggestion_status === filters.status),
  );
}

/** The routes and party sizes present in the queue, for the filter menus. */
export function filterChoices(rows: WaitingBooking[]) {
  const routes = [...new Set(rows.map((row) => route(row.origin_airport, row.destination_airport)))].sort();
  const partySizes = [...new Set(rows.map((row) => row.party_size))].sort((a, b) => a - b);
  return { routes, partySizes };
}
