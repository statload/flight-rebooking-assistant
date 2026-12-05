import type { SuggestionStatus } from "../../api/types";

export interface ReviewLabel {
  text: string;
  /** What the agent has to look at first. Drives the colour of the label. */
  attention: "none" | "connection" | "split";
}

/** The review state shown on a queue row and on the booking's badge. */
export function reviewLabel(status: SuggestionStatus, onwardConnection: string | null | undefined): ReviewLabel {
  if (status === "no_option_found") return { text: "No option found", attention: "none" };
  if (status === "split_party_confirm") return { text: "Split review", attention: "split" };
  if (onwardConnection) return { text: "Connection check", attention: "connection" };
  return { text: "Ready to review", attention: "none" };
}
