-- Denver storm rebooking assistant: source tables.
-- Columns mirror the two supplied CSVs one-to-one (same names, nothing added
-- except source_row, which keeps the original CSV values verbatim).
-- Datetimes are stored WITHOUT time zone because the CSVs carry no zone.

create table if not exists public.cancelled_bookings (
    booking_id                   text primary key,
    party_size                   integer not null check (party_size > 0),
    lead_passenger_name          text not null,
    cancelled_flight_no          text not null,
    origin_airport               text not null check (origin_airport ~ '^[A-Z]{3}$'),
    destination_airport          text not null check (destination_airport ~ '^[A-Z]{3}$'),
    scheduled_departure          timestamp not null,
    cancellation_time            timestamp not null,
    fare_class                   text not null,
    fare_paid_usd                numeric(10, 2) not null check (fare_paid_usd >= 0),
    -- The eligibility decision (bulletin 1.3-1.4). Imported as-is, never recomputed.
    waiver_eligible              boolean not null,
    onward_connection_flight_no  text,
    has_checked_bags             boolean not null,
    needs_wheelchair_assist      boolean not null,
    travels_with_infant          boolean not null,
    loyalty_tier                 text not null,
    hotel_voucher_issued         boolean not null,
    earliest_acceptable_departure timestamp not null,
    agent_note                   text,
    source_row                   jsonb not null
);

create table if not exists public.flight_seat_availability (
    flight_no                text primary key,
    origin_airport           text not null check (origin_airport ~ '^[A-Z]{3}$'),
    destination_airport      text not null check (destination_airport ~ '^[A-Z]{3}$'),
    departure_datetime       timestamp not null,
    arrival_datetime         timestamp not null,
    aircraft_type            text not null,
    open_seats_total         integer not null check (open_seats_total >= 0),
    open_seats_adjacent_max  integer not null check (open_seats_adjacent_max >= 0),
    fare_class_open          text not null,
    base_fare_usd            numeric(10, 2) not null check (base_fare_usd >= 0),
    flight_status            text not null check (flight_status in ('scheduled', 'delayed', 'cancelled')),
    weather_risk_flag        boolean not null,
    source_row               jsonb not null,
    check (open_seats_adjacent_max <= open_seats_total)
);

create index if not exists flight_seat_availability_route_idx
    on public.flight_seat_availability (origin_airport, destination_airport, departure_datetime);

-- Server-side access only: RLS on, no policies. The service role bypasses RLS.
alter table public.cancelled_bookings enable row level security;
alter table public.flight_seat_availability enable row level security;
