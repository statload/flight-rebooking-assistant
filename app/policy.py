"""Constants taken from the Storm Travel Waiver Fare Rules Bulletin (Denver, November 2026).

Nothing here is computed or inferred: every value is a clause of the bulletin.
"""

from datetime import date

WINDOW_START = date(2026, 11, 18)  # 2.1
WINDOW_END = date(2026, 11, 23)  # 2.1, 2.5
USABLE_STATUSES = ("scheduled", "delayed")  # 2.3
DOCUMENTATION_PREFIX = "STORM WAIVER DEN NOV26"  # 3.6

CLAUSES = {
    "1.3": "A booking qualifies only when it is flagged waiver_eligible = true. A booking flagged "
    "waiver_eligible = false is outside the waiver and is handled under Section 4, whatever its route or date.",
    "1.4": "Agents do not re-assess eligibility. The flag in the cancelled bookings file is the decision.",
    "2.1": "Rebooked travel must depart between 18 November 2026 and 23 November 2026 inclusive.",
    "2.2": "The rebooked itinerary must keep the original origin and destination airport pair. "
    "Alternate-airport requests are out of scope for this waiver.",
    "2.3": "A rebooked flight is usable only if its flight_status is not cancelled "
    "(flights marked scheduled or delayed may be used).",
    "2.4": "A rebooked flight's departure_datetime must be at or after the booking's "
    "earliest_acceptable_departure. Earlier flights may not be offered, even if seats are open.",
    "2.5": "Rebooking requests made after 23 November 2026, requests for travel departing outside the "
    "window in 2.1, and alternate-airport requests under 2.2 are not processed by agents. "
    "They go to Revenue Management for manual review.",
    "3.1": "No fare difference is applied to a waiver-eligible rebooking, in either direction.",
    "3.2": "The original booking's fare_paid_usd carries over unchanged (in USD) to the rebooked itinerary.",
    "3.3": "The rebooked flight's fare_class_open need not match the original fare_class. "
    "The customer keeps the benefits of the original fare class.",
    "3.4": "Change fees and same-day change charges are not applied to waiver-eligible rebookings.",
    "3.5": "Members of one party may be rebooked on more than one flight when inventory does not allow the "
    "party to travel together. Each member keeps the fare treatment in 3.1 to 3.4. "
    "Every flight used must meet Section 2.",
    "3.6": "On confirming a waiver rebooking, the agent records the documentation line "
    "STORM WAIVER DEN NOV26 followed by the original confirmation number. For a split party, the same "
    "line and original confirmation number are recorded on each rebooked flight.",
    "4.1": "Bookings flagged waiver_eligible = false keep the change and fare-difference rules of their "
    "original fare_class. Section 3 does not apply to them.",
    "4.2": "Loyalty tier does not change fare-difference treatment under this bulletin, "
    "for eligible or non-covered bookings.",
    "4.3": "Non-covered bookings must still use flights that meet clauses 2.2 to 2.4. "
    "Requests outside those limits go to Revenue Management for manual review.",
    "4.4": "The documentation line in 3.6 is not recorded on non-covered bookings.",
}

# 4.1 table, keyed by the original fare_class. The "standard fare rules" the table
# points to are not part of the supplied material.
NON_COVERED_RULES = {
    "Wanna Get Away": {
        "change_permitted": True,
        "fare_difference": "Collected if the open fare on the new flight is higher",
        "refund_of_unused_value": "Per standard fare rules",
    },
    "Wanna Get Away Plus": {
        "change_permitted": True,
        "fare_difference": "Collected if the open fare on the new flight is higher",
        "refund_of_unused_value": "Per standard fare rules",
    },
    "Anytime": {
        "change_permitted": True,
        "fare_difference": "Collected if higher",
        "refund_of_unused_value": "Refundable per standard rules",
    },
    "Business Select": {
        "change_permitted": True,
        "fare_difference": "Collected if higher",
        "refund_of_unused_value": "Refundable per standard rules",
    },
}


def clauses(*ids: str) -> list[dict]:
    return [{"clause": i, "text": CLAUSES[i]} for i in ids]
