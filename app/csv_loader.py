"""Strict parsing of the two supplied CSVs.

A row that does not parse is rejected and reported, never repaired or guessed.
"""

import csv
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from app.models import Booking, Flight

BOOKING_COLUMNS = list(Booking.model_fields)
FLIGHT_COLUMNS = list(Flight.model_fields)

_BOOL_COLUMNS = {
    "waiver_eligible",
    "has_checked_bags",
    "needs_wheelchair_assist",
    "travels_with_infant",
    "hotel_voucher_issued",
    "weather_risk_flag",
}
_OPTIONAL_COLUMNS = {"onward_connection_flight_no", "agent_note"}


@dataclass
class ParsedCsv:
    rows: list = field(default_factory=list)  # Booking or Flight
    source_rows: list[dict] = field(default_factory=list)  # original strings, same order
    rejected: list[str] = field(default_factory=list)


def _parse(path: Path, model, columns: list[str]) -> ParsedCsv:
    result = ParsedCsv()
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            raise ValueError(f"{path.name}: expected columns {columns}, found {reader.fieldnames}")
        for line_no, raw in enumerate(reader, start=2):
            try:
                if None in raw or any(value is None for value in raw.values()):
                    raise ValueError("wrong number of fields")
                values = {}
                for key, text in raw.items():
                    if key in _BOOL_COLUMNS:
                        if text not in ("true", "false"):
                            raise ValueError(f"{key} must be 'true' or 'false', found {text!r}")
                        values[key] = text == "true"
                    elif key in _OPTIONAL_COLUMNS:
                        values[key] = text or None
                    elif text == "":
                        raise ValueError(f"{key} is empty")
                    else:
                        values[key] = text
                result.rows.append(model(**values))
                result.source_rows.append(dict(raw))
            except (ValueError, ValidationError) as exc:
                reason = str(exc).splitlines()[0]
                result.rejected.append(f"{path.name} line {line_no}: {reason} | row: {raw}")
    return result


def parse_bookings(path: str | Path) -> ParsedCsv:
    return _parse(Path(path), Booking, BOOKING_COLUMNS)


def parse_flights(path: str | Path) -> ParsedCsv:
    return _parse(Path(path), Flight, FLIGHT_COLUMNS)
