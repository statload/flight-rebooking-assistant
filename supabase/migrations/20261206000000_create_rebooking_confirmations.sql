-- Agent confirmations recorded from the rebooking page.
-- A row means "an agent confirmed this suggestion". It is not a booking: the
-- flight is booked in Southwest's own systems. A confirmed booking leaves the
-- waiting list.

create table if not exists public.rebooking_confirmations (
    booking_id         text primary key references public.cancelled_bookings (booking_id),
    confirmed_at       timestamptz not null default now(),
    suggestion_status  text not null check (suggestion_status in ('ready_to_confirm', 'split_party_confirm')),
    -- The suggestion exactly as the agent saw it (flights, seats, fare treatment, reason).
    suggestion         jsonb not null
);

alter table public.rebooking_confirmations enable row level security;
