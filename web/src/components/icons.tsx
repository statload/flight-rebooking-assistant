// Stroke icons as drawn in the design file. They take the current text colour.

const base = { fill: "none", stroke: "currentColor", strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true } as const;

export const SearchIcon = () => (
  <svg width="18" height="18" viewBox="0 0 18 18" strokeWidth="1.5" {...base}>
    <circle cx="8" cy="8" r="6" />
    <path d="m12.5 12.5 3 3" />
  </svg>
);

export const ChevronDownIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" strokeWidth="1.33" {...base}>
    <path d="m4 6 4 4 4-4" />
  </svg>
);

export const CheckIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" strokeWidth="1.6" {...base}>
    <path d="m3.5 8.5 3 3 6-7" />
  </svg>
);
