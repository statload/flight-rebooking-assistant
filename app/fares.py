"""Deterministic fare treatment. Loyalty tier is deliberately not an input (4.2)."""

from decimal import Decimal

from app.matching import Leg
from app.models import REQUIRES_VERIFICATION, Booking, FareTreatment
from app.policy import DOCUMENTATION_PREFIX, NON_COVERED_RULES

ZERO = Decimal("0.00")


def documentation_line(booking: Booking, confirmation_number: str | None) -> str | None:
    """3.6 line for eligible bookings; None for non-covered bookings (4.4)."""
    if not booking.waiver_eligible:
        return None
    return f"{DOCUMENTATION_PREFIX} {confirmation_number or booking.booking_id}"


def fare_treatment(booking: Booking, legs: list[Leg]) -> FareTreatment:
    if booking.waiver_eligible:
        split = len(legs) > 1
        return FareTreatment(
            basis="storm_waiver",
            clauses=["3.1", "3.2", "3.3", "3.4"] + (["3.5"] if split else []) + ["3.6"],
            original_fare_class=booking.fare_class,
            original_fare_paid_usd=booking.fare_paid_usd,
            summary=(
                f"Original fare of USD {booking.fare_paid_usd} carries over unchanged. No fare difference "
                f"is collected or refunded, no change fee and no same-day change charge. "
                f"{booking.fare_class} benefits are kept whatever fare class is open on the new flight"
                + (", for every member of the split party." if split else ".")
            ),
            fare_difference_collected_usd=ZERO,
            fare_difference_refunded_usd=ZERO,
            change_fee_usd=ZERO,
            same_day_change_charge_usd=ZERO,
        )

    rule = NON_COVERED_RULES.get(booking.fare_class)
    if rule is None:
        return FareTreatment(
            basis="original_fare_class_rules",
            clauses=["4.1", "4.2", "4.4"],
            original_fare_class=booking.fare_class,
            original_fare_paid_usd=booking.fare_paid_usd,
            summary=f"Fare class {booking.fare_class!r} is not in the bulletin's 4.1 table: {REQUIRES_VERIFICATION}.",
            additional_fare_status=REQUIRES_VERIFICATION,
            requires_verification=[f"Fare rules for fare class {booking.fare_class!r} (not in bulletin 4.1)."],
        )

    open_total = sum((leg.flight.base_fare_usd * leg.seats for leg in legs), ZERO)
    additional = max(open_total - booking.fare_paid_usd, ZERO)
    open_classes = sorted({leg.flight.fare_class_open for leg in legs})
    verify = [
        "Additional fare: the figure is indicative. It assumes base_fare_usd is the per-passenger open "
        "fare and fare_paid_usd is the total for the party; the data does not state either. "
        "Price the change on the fare screen before quoting.",
        "Change fee or same-day charge under the original fare class: standard fare rules were not supplied.",
        f"Refund of unused value ({rule['refund_of_unused_value']}): standard fare rules were not supplied.",
    ]
    if open_classes != [booking.fare_class]:
        verify.append(
            f"Open fare class on the proposed flight(s) is {', '.join(open_classes)}, not the original "
            f"{booking.fare_class}; the price in the original fare class is not in the data."
        )
    return FareTreatment(
        basis="original_fare_class_rules",
        clauses=["4.1", "4.2", "4.4"],
        original_fare_class=booking.fare_class,
        original_fare_paid_usd=booking.fare_paid_usd,
        summary=(
            f"Outside the waiver: original {booking.fare_class} rules apply. Change permitted. "
            f"Fare difference: {rule['fare_difference']}. "
            + (
                f"Indicative additional fare USD {additional} - {REQUIRES_VERIFICATION} and the "
                "customer's explicit confirmation before any change."
                if additional > 0
                else f"Indicative open fare is not higher than the fare paid, so no additional fare is "
                f"indicated - {REQUIRES_VERIFICATION}."
            )
            + " No waiver documentation line."
        ),
        fare_difference_rule=rule["fare_difference"],
        refund_rule=rule["refund_of_unused_value"],
        indicative_open_fare_total_usd=open_total,
        indicative_additional_fare_usd=additional,
        additional_fare_status=REQUIRES_VERIFICATION,
        requires_verification=verify,
    )
