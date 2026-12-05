import type { SuggestionStatus } from "../../api/types";
import { SearchField, Select } from "../../components/Field";
import { travelers } from "../../lib/format";
import type { Filters } from "./filters";
import styles from "./QueueFilters.module.css";

interface Props {
  filters: Filters;
  routes: string[];
  partySizes: number[];
  onChange: (filters: Filters) => void;
}

const STATUSES: SuggestionStatus[] = ["ready_to_confirm", "split_party_confirm", "no_option_found"];

export function QueueFilters({ filters, routes, partySizes, onChange }: Props) {
  const set = (change: Partial<Filters>) => onChange({ ...filters, ...change });
  return (
    <div className={styles.filters} role="search">
      <SearchField label="Search booking or passenger" value={filters.search} onChange={(search) => set({ search })} />
      <Select
        label="Route"
        value={filters.route}
        onChange={(route) => set({ route })}
        options={[{ value: "", label: "All routes" }, ...routes.map((value) => ({ value, label: value }))]}
      />
      <Select
        label="Party size"
        value={filters.partySize}
        onChange={(partySize) => set({ partySize })}
        options={[{ value: "", label: "All party sizes" }, ...partySizes.map((size) => ({ value: String(size), label: travelers(size) }))]}
      />
      <Select
        label="Status"
        value={filters.status}
        onChange={(status) => set({ status: status as Filters["status"] })}
        options={[{ value: "", label: "All statuses" }, ...STATUSES.map((value) => ({ value, label: value }))]}
      />
    </div>
  );
}
