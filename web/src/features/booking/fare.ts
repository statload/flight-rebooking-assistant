import type { OpenedBooking } from "../../api/types";
import { dollars, usd } from "../../lib/format";

export const waiverLabel = (eligible: boolean) => (eligible ? "Storm waiver applies" : "Outside the storm waiver");

/** What happens to the fare, by waiver status. The amount is always the original fare paid. */
export function fareLines({ booking, options }: OpenedBooking): { amount: string; points: string[]; footnote: string } {
  const amount = usd(booking.fare_paid_usd);
  if (booking.waiver_eligible) {
    return {
      amount,
      points: ["No fare difference or change fees", `${booking.fare_class} benefits retained`],
      footnote: "No lower-fare difference is refunded",
    };
  }
  const extra = options[0]?.fare_treatment.indicative_additional_fare_usd;
  return {
    amount,
    points: [
      `Original ${booking.fare_class} fare rules apply`,
      extra && Number(extra) > 0 ? `Indicative additional fare ${usd(extra)}` : "Any additional fare needs pricing",
    ],
    footnote: "Confirm any additional fare with the traveler before the change",
  };
}

/** The shorter fare block of the queue's inspector. */
export function inspectorFare({ booking, options }: OpenedBooking): { amount: string; headline: string; detail: string } {
  const amount = dollars(booking.fare_paid_usd);
  if (booking.waiver_eligible) {
    return {
      amount,
      headline: "Original fare retained · No extra charge",
      detail: `${booking.fare_class} benefits retained. No change fee or lower-fare refund.`,
    };
  }
  const extra = options[0]?.fare_treatment.indicative_additional_fare_usd;
  return {
    amount,
    headline: `Original fare paid · ${booking.fare_class} rules apply`,
    detail:
      extra && Number(extra) > 0
        ? `Indicative additional fare ${dollars(extra)}. Confirm it with the traveler.`
        : "Any additional fare needs pricing and the traveler's agreement.",
  };
}

/** Why a booking has no suggestion, as the service states it. */
export const noOptionReasons = (opened: OpenedBooking) => [...opened.escalation_reasons, ...opened.unresolved_reasons];
