"""Load both CSVs into Supabase. Safe to run repeatedly.

    uv run python -m scripts.import_data
    uv run python -m scripts.import_data --dry-run        # parse and report only
    uv run python -m scripts.import_data --bookings path.csv --flights path.csv

Rows are upserted on their identifier, and rows no longer present in the CSV are
deleted, so the tables always mirror the files. Rows that fail to parse are
reported on stderr and skipped, never repaired.
"""

import argparse
import sys
from pathlib import Path

from app.config import get_settings
from app.csv_loader import ParsedCsv, parse_bookings, parse_flights
from app.repository import BOOKINGS_TABLE, FLIGHTS_TABLE, create_supabase_client

DATA = Path(__file__).resolve().parent.parent / "data"


def payload(parsed: ParsedCsv) -> list[dict]:
    return [
        row.model_dump(mode="json") | {"source_row": source}
        for row, source in zip(parsed.rows, parsed.source_rows)
    ]


def sync(client, table: str, key: str, rows: list[dict]) -> None:
    for start in range(0, len(rows), 200):
        client.table(table).upsert(rows[start : start + 200], on_conflict=key).execute()
    keep = ",".join(f'"{row[key]}"' for row in rows)
    client.table(table).delete().filter(key, "not.in", f"({keep})").execute()
    print(f"{table}: {len(rows)} rows in sync")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bookings", default=DATA / "cancelled_bookings_denver_storm.csv")
    parser.add_argument("--flights", default=DATA / "flight_seat_availability.csv")
    parser.add_argument("--dry-run", action="store_true", help="parse and report without writing")
    args = parser.parse_args()

    bookings, flights = parse_bookings(args.bookings), parse_flights(args.flights)
    print(f"bookings: {len(bookings.rows)} valid rows; flights: {len(flights.rows)} valid rows")
    for line in bookings.rejected + flights.rejected:
        print(f"WARNING rejected row, not imported: {line}", file=sys.stderr)

    if not args.dry_run:
        client = create_supabase_client(get_settings())
        sync(client, BOOKINGS_TABLE, "booking_id", payload(bookings))
        sync(client, FLIGHTS_TABLE, "flight_no", payload(flights))
    return 0


if __name__ == "__main__":
    sys.exit(main())
