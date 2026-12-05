# Denver Storm Rebooking Assistant

![The rebooking queue with a split-party booking selected](docs/rebooking-queue.png)

A small suggestion service for contact-center agents rebooking customers after the Denver snowstorm.
Given a booking ID it returns validated flight options, the fare treatment, the bulletin clauses behind
them, and what the agent still has to verify.

**It only suggests.** It never books, charges, holds seats or sends notifications. The assistant
proposes, the agent asks the customer, and the customer must accept before anything changes.

- Python 3.12+, FastAPI
- React 19, TypeScript and Vite for the agent page
- Supabase (Postgres) holds the two supplied datasets
- OpenRouter writes the agent-facing wording, after the options have been validated in Python

Policy comes from the *Storm Travel Waiver Fare Rules Bulletin (Denver, November 2026)*. The rules the
suggestions were built against are in [REBOOKING_SPEC.md](REBOOKING_SPEC.md) (the acceptance criteria
call it `SPEC.md`).

Minutes readout (one page, Google Doc, open to anyone with the link):
[Denver Storm Rebooking Analysis](https://docs.google.com/document/d/1NxRcPR_yEKWbmQV-cmHWg56vDpmAmYa2B673HQtUzAk/edit?usp=sharing).
A copy is in [docs/denver_storm_rebooking_readout.md](docs/denver_storm_rebooking_readout.md).

## Layout

| Path | Purpose |
| --- | --- |
| `BUILD_PROMPT.md` | The prompt given to Claude Code to build the service |
| `app/policy.py` | Bulletin constants and clause texts |
| `app/matching.py` | Flight filtering, whole-party ranking, split allocation (deterministic) |
| `app/fares.py` | Fare treatment and the waiver documentation line (deterministic) |
| `app/service.py` | Routing, missing information, required confirmations |
| `app/explain.py` | OpenRouter call, validation of its output, fallback text |
| `app/repository.py` | Supabase reads |
| `app/security.py` | Rate limits, response headers, booking ID format |
| `app/main.py` | FastAPI endpoints |
| `supabase/migrations/` | Table definitions |
| `scripts/import_data.py` | Repeatable CSV import |
| `data/` | The two supplied CSVs, under the file names the spec uses |
| `web/src/styles/tokens.css` | Design tokens: the palette from the Figma file, and the roles components read |
| `web/src/components/` | Shared interface parts (button, badge, fields, header) |
| `web/src/features/` | One folder per screen: `queue`, `review`, `log`, and the `booking` logic they share |
| `web/src/api/`, `web/src/lib/` | Service client and types; formatting, routing |
| `handoff_acceptance_criteria.md` | What the page must do to be accepted |
| `tests/` | 90 service tests, run against the supplied data. The page has 18 more beside the code they cover (`*.test.ts`) |

## Install

```bash
uv sync            # creates .venv with runtime and test dependencies
```

## Configure

```bash
cp .env.example .env
```

| Variable | Value |
| --- | --- |
| `SUPABASE_URL` | Project URL, `https://<project-ref>.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | Server-side key (service role / secret key). The tables have RLS on with no policies, so the anon key cannot read them. |
| `OPENROUTER_API_KEY` | Key from openrouter.ai |
| `OPENROUTER_MODEL` | Optional, default `anthropic/claude-sonnet-5.5` |
| `OPENROUTER_TIMEOUT_SECONDS` | Optional, default `30` |
| `REBOOKING_AS_OF` | Optional request time, e.g. `2026-11-18T05:00:00`. Empty uses the real clock. See *Agent rebooking page*. |
| `ALLOWED_HOSTS` | Optional, default `127.0.0.1,localhost`. Host names the service answers for. |
| `RATE_LIMIT_PER_MINUTE` | Optional, default `120`. Requests per client per minute, all endpoints. |
| `MODEL_RATE_LIMIT_PER_MINUTE` | Optional, default `20`. The same, for endpoints that call the model or write. |

`.env` is git-ignored. Without the OpenRouter key the service still works and returns the fallback
explanation. Without Supabase the suggestion endpoint returns `503`.

## Database and import

1. Apply the two files in `supabase/migrations/` in name order (the data tables, then
   `rebooking_confirmations`): paste them into the Supabase
   SQL editor, or run `supabase db push` if you use the Supabase CLI with a linked project.
2. Load the data:

```bash
uv run python -m scripts.import_data            # upsert both CSVs
uv run python -m scripts.import_data --dry-run  # parse and report only
```

The import can be run again at any time: rows are upserted on `booking_id` / `flight_no`, and rows
that are no longer in the CSV are removed. Columns keep the CSV names; `waiver_eligible` is stored
exactly as supplied; `source_row` keeps every original value as text. Rows that do not parse are
reported and skipped, never repaired. With the supplied files it reports 140 bookings, 153 flights
and one rejected flight row (see *Data issues*).

## Run

```bash
uv run uvicorn app.main:app --reload
```

Interactive docs: http://127.0.0.1:8000/docs

## Check the setup

```bash
uv run python -m scripts.check_setup   # queries both Supabase tables and checks the OpenRouter key
```

## Agent rebooking page

Built to the Figma design *Denver Rebooking* (1440 × 1000 frames), from the decoded `.fig` file:
positions, sizes, colours and type are the file's own values. The queue lists every cancelled booking
still waiting (newest `cancellation_time` first), each with exactly one suggestion, its
`suggestion_status` and a Confirm button. Selecting a booking shows, on the same screen, the target
flight, its departure, `open_seats_total`, `open_seats_adjacent_max`, the waiver status and the reason
the model gave. Review booking opens the same suggestion with a checklist.

| Screen | Path | What it is for |
| --- | --- | --- |
| Rebooking queue | `/` | The waiting list with search and filters, and the selected booking beside it (`/?booking=BKG-10039` links to a selection). |
| Booking review | `/bookings/{booking_id}` | The suggestion, the fare treatment, the model's reason and a checklist. Record confirmation stays disabled until every check and the passenger's acceptance are ticked. A split party gets its own layout, and *Find a flight together* looks up flights that seat everyone side by side. |
| Confirmation log | `/confirmations` | What agents have recorded, newest first. |

The family of four (BKG-10050) after Confirm, labelled `split_party_confirm`, read back from
`rebooking_confirmations` in the live Supabase project:

![BKG-10050 confirmed as split_party_confirm](docs/confirmation-log.png)

A booking in review, and a split party in review:

![Booking review for BKG-10039](docs/booking-review.png)

![Split-party review for BKG-10066](docs/split-party-review.png)

Start the service and the page in two terminals:

```bash
uv run uvicorn app.main:app            # service on http://127.0.0.1:8000
cd web && npm install && npm run dev   # page on http://127.0.0.1:5173
```

The page calls only the rebooking service (`/api` is proxied to it). It needs no keys of its own.

| Endpoint | Purpose |
| --- | --- |
| `GET /waiting-bookings` | The waiting list with one suggestion and status per booking |
| `GET /waiting-bookings/{booking_id}` | The opened booking: flights, seats, fare treatment. Rules only, so it answers at once |
| `GET /waiting-bookings/{booking_id}/reason` | The model's reason for that suggestion |
| `GET /waiting-bookings/{booking_id}/together-flights` | Flights that pass the rules and have the whole party side by side |
| `POST /waiting-bookings/{booking_id}/confirm` | Records the agent's decision in `rebooking_confirmations`; the booking leaves the list. Nothing is booked. An optional `allocations` body names the travelers on each flight of a split; it is refused with `422` unless every proposed place is filled and the children travel together with an adult. |
| `GET /confirmations` | The recorded decisions |

Opening a booking used to wait 10 to 18 seconds for the model before showing anything. The flights,
seats and waiver status now come from the rules in about 0.2 seconds, and the reason is requested
separately and fills in when the model answers (about 5 seconds the first time, then cached). A reason
that fell back to the standard text is not cached, so the model is asked again next time.

### Design tokens

`web/src/styles/tokens.css` has two layers. The palette holds the 13 colours of the Figma collection
*Rebooking · Interface* under the names used there. Roles (`--color-text-muted`, `--color-accent`,
`--color-caution-soft`, the type, space and radius scales) say what a value is for. Components read
roles only. The values not in that collection are marked as such: the checkbox and button colours
from the file's component library, the red used for failed requests (the design has no error state),
and the pressed shade of the accent.

Where the page differs from the Figma file:

- **No Storm waiver screen.** The design has one. The acceptance criteria do not ask for it, so it was
  left out.
- **Traveler assignment.** The design draws each place of a split as "Not assigned". On the page each
  place takes a name and a type (adult, child, elderly). Record confirmation stays disabled until
  every place is filled and the allocation follows the split rules: children on one flight with a
  responsible adult, and an elderly traveler with them. The service checks the same rules again and
  stores the allocation with the confirmation.

- **Confirmation log.** The design has an Agent column and says "during this session". The service
  has no sign-in and the log is read from `rebooking_confirmations`, so the column shows the recorded
  `suggestion_status` and the log lists every recorded decision.
- **Rows come from the data.** The frames are drawn with ten sample rows; the page shows the queue as
  the service returns it, ten to a page.
- **States the design does not draw** (loading, a failed request, `no_option_found`, a recorded
  confirmation, a booking outside the waiver) reuse the same components and tokens.

Three things are added to the design because the acceptance criteria require them. Nothing in the
design moves to make room:

- **`suggestion_status` on each row**, in small type under the design's review state ("Ready to
  review", "Split review", "Connection check").
- **A Confirm button on each row**, beside the suggested flight, in that column's free space. The
  design confirms only from the review screen; both paths record the same decision.
- **"Why this option" in the inspector**, so the model's reason is on the same screen as the list. The
  design shows it on the review screen only.

The Southwest wordmark in the header is taken from the design file. This repository is a case study
and is not affiliated with Southwest Airlines.

### Claude Code instruction for the page

The key instruction (the full prompt is in [BUILD_PROMPT.md](BUILD_PROMPT.md)):

> Read `handoff_acceptance_criteria.md`, `REBOOKING_SPEC.md` and the existing service in `app/`. Build
> the agent rebooking page on top of that service and run it locally. [...] Flag any conflict between
> the criteria, the spec and the current code before you resolve it. [...] A React 19 page in
> TypeScript inside a `web` folder, on one screen. It calls only the rebooking service.

### Changes made to Claude Code's output

- Claude Code's first service split a party only when no flight had enough seats and returned up to
  four options per booking. For the page this was replaced with exactly one suggestion and the
  criteria's split rule (side-by-side seats on the best flight), so BKG-10050 shows
  `split_party_confirm` with three on WN1028 and one on WN1056.
- The page prompt first said "served by the FastAPI app". That line was changed to a React 19 page in
  TypeScript in `web/` before the build, because the handoff needs a React page.

How the single suggestion is chosen (`matching.single_proposal`):

- The best flight is the earliest flight that passes every rule and has a seat for everyone.
- `ready_to_confirm`: the whole party can sit side by side there (`open_seats_adjacent_max` covers the party).
- `split_party_confirm`: it cannot. The largest side-by-side group, including the lead passenger, goes
  on the best flight; the rest go on the next flight that passes the same rules and has seats for them.
  Never more passengers on a flight than it has open seats. Never confirmed automatically.
- `no_option_found`: no flight met the rules. The booking still opens and says why.

The flights are chosen by the deterministic rules; the OpenRouter model writes the reason, and its
text is validated as described below. No suggestion text is fixed in the page.

`REBOOKING_AS_OF`: the bulletin sends waiver requests made after 23 November 2026 to Revenue
Management (2.5). With the real clock every waiver booking is therefore `no_option_found`, with that
reason. To work the storm queue as it stood, set `REBOOKING_AS_OF` to a time inside the window.

## Test

```bash
uv run pytest                 # service
cd web && npm test            # page logic: filters, checklist, formatting, routes
cd web && npm run build       # type-check and production build
```

The tests need no credentials: they run the real rules against the supplied CSVs and a stubbed
OpenRouter transport.

## Security

The service holds a Supabase service-role key and an OpenRouter key, and is meant to run on the
agent's machine beside the page.

| Measure | Where |
| --- | --- |
| Keys stay server-side. The page has none and reaches the service through the dev proxy, so no CORS is opened. | `web/vite.config.ts` |
| Rate limits per client: 120 requests a minute overall, 20 a minute for endpoints that call the model or write. Over the limit returns `429` with `Retry-After`. | `app/security.py` |
| Only configured host names are answered (`ALLOWED_HOSTS`), which blocks DNS rebinding against a local service. | `app/main.py` |
| `booking_id` must match `BKG-` plus digits before any lookup. | `app/security.py` |
| Responses carry `nosniff`, `X-Frame-Options: DENY`, `no-store` and a `default-src 'none'` policy. The interactive docs are exempt from the last, because Swagger UI loads from a CDN. | `app/security.py` |
| Supabase errors are logged, not returned: the client sees "Supabase query failed", never the driver's message. | `app/repository.py` |
| The model sees no names, booking IDs or free-text notes, and its output is validated before use. | `app/explain.py` |
| The tables have RLS on with no policies, so the anon key reads nothing. | `supabase/migrations/` |

Not covered: there is no sign-in, so anyone who can reach the port can read the queue and record a
confirmation. The rate limiter is in memory and counts by client address, which is right for one
process on one machine and wrong behind several workers or a proxy.

## API

### `GET /health`

```json
{"status": "ok", "supabase": {"status": "ok"},
 "openrouter": {"status": "configured", "model": "anthropic/claude-sonnet-5.5", "note": "not called by the health check"}}
```

`status` is `degraded` when Supabase is not configured or the test query fails.

### `POST /rebooking-suggestions`

| Field | Required | Meaning |
| --- | --- | --- |
| `booking_id` | yes | e.g. `BKG-10018` |
| `as_of` | no | When the request is made. Defaults to now. **The waiver stopped accepting requests after 23 November 2026, so without `as_of` every eligible booking is now routed to Revenue Management.** Pass a November date to see proposals. |
| `passengers` | no | `[{"name": "...", "type": "adult" \| "child" \| "elderly"}]`, one per traveler. The data has no passenger rows, so the agent supplies them to get a named allocation. |
| `original_confirmation_number` | no | Used in the documentation line. The data has no such column. |
| `requested_origin_airport`, `requested_destination_airport` | no | Only when the customer asks for different airports. |
| `requested_departure_date` | no | Only when the customer asks for a specific day. |

```bash
curl -s -X POST http://127.0.0.1:8000/rebooking-suggestions \
  -H 'content-type: application/json' \
  -d '{
    "booking_id": "BKG-10018",
    "as_of": "2026-11-18T05:00:00",
    "passengers": [
      {"name": "Adult A", "type": "adult"}, {"name": "Adult B", "type": "adult"},
      {"name": "Child A", "type": "child"}, {"name": "Child B", "type": "child"}
    ]
  }'
```

Response, shortened (options 1 and 2 are whole-party flights WN1092 and WN1147; option 3 is the split):

```json
{
  "booking": {"booking_id": "BKG-10018", "party_size": 4, "origin_airport": "DEN",
              "destination_airport": "MCO", "fare_class": "Wanna Get Away",
              "fare_paid_usd": "1184.40", "waiver_eligible": true,
              "earliest_acceptable_departure": "2026-11-18T07:00:00",
              "agent_note": "Two children in party of 4."},
  "status": "proposals_ready",
  "route_to": "agent",
  "options": [
    {
      "option_id": "OPT-3", "rank": 3, "type": "split",
      "flights": [
        {"flight_no": "WN1027", "departure_datetime": "2026-11-18T17:45:00", "flight_status": "delayed",
         "weather_risk_flag": true, "open_seats_total": 3, "open_seats_adjacent_max": 1,
         "seats_proposed": 3,
         "travelers": [{"name": "Child A", "type": "child"}, {"name": "Child B", "type": "child"},
                       {"name": "Adult A", "type": "adult"}],
         "waiver_documentation_line": "STORM WAIVER DEN NOV26 BKG-10018"},
        {"flight_no": "WN1052", "departure_datetime": "2026-11-19T09:00:00", "flight_status": "delayed",
         "open_seats_total": 2, "seats_proposed": 1,
         "travelers": [{"name": "Adult B", "type": "adult"}],
         "waiver_documentation_line": "STORM WAIVER DEN NOV26 BKG-10018"}
      ],
      "allocation_status": "allocated",
      "seating": {"status": "requires_agent_verification",
                  "note": "No seat map in the data, so same-row seating is not confirmed. ..."},
      "fare_treatment": {"basis": "storm_waiver", "clauses": ["3.1", "3.2", "3.3", "3.4", "3.5", "3.6"],
                         "original_fare_paid_usd": "1184.40", "fare_difference_collected_usd": "0.00",
                         "fare_difference_refunded_usd": "0.00", "change_fee_usd": "0.00",
                         "same_day_change_charge_usd": "0.00"},
      "warnings": ["WN1027 is delayed (still usable under 2.3).", "...",
                   "Split party: needs the family's acceptance before any change."]
    }
  ],
  "escalation_reasons": [],
  "missing_information": [
    "Seat map: the data has seat counts only, so same-row seating must be verified by the agent.",
    "Original confirmation number: the data has no such column. The documentation line is drafted with booking_id BKG-10018; confirm it is the original confirmation number or supply it."
  ],
  "required_confirmations": [
    "Recheck live availability for every proposed flight: suggestions do not hold or reserve seats.",
    "...",
    "Ask the customer or family to accept the itinerary and any split. Only after acceptance may the agent approve booking, notification and documentation."
  ],
  "bulletin_clauses": [{"clause": "1.3", "text": "A booking qualifies only when ..."}],
  "excluded_flights": [{"flight_no": "WN1012", "open_seats_total": 0, "reasons": ["no open seats"]}],
  "explanation": {"source": "fallback", "fallback_reason": "OPENROUTER_API_KEY is not configured",
                  "summary": "3 validated option(s) for a party of 4 on DEN-MCO (storm waiver applies). ...",
                  "option_explanations": {"OPT-3": "Split: WN1027 departing 18 Nov 17:45 (delayed), 3 seat(s); ..."},
                  "booking_note": "Draft - ...\nRecord on each rebooked flight: STORM WAIVER DEN NOV26 BKG-10018",
                  "customer_notification_draft": "Draft - not sent. ..."},
  "disclaimer": "Suggestions only. Nothing has been booked, charged, held or sent. ..."
}
```

A booking outside the waiver (`{"booking_id": "BKG-10029", "as_of": "2026-11-18T05:00:00"}`) is
still routed to the agent, with the original fare rules:

```json
{
  "status": "proposals_ready", "route_to": "agent",
  "options": [{
    "flights": [{"flight_no": "WN1022", "fare_class_open": "Wanna Get Away", "base_fare_usd": "169.00", "seats_proposed": 2}],
    "fare_treatment": {
      "basis": "original_fare_class_rules", "clauses": ["4.1", "4.2", "4.4"],
      "original_fare_paid_usd": "312.40",
      "fare_difference_rule": "Collected if the open fare on the new flight is higher",
      "refund_rule": "Per standard fare rules",
      "indicative_open_fare_total_usd": "338.00",
      "indicative_additional_fare_usd": "25.60",
      "additional_fare_status": "requires verification",
      "requires_verification": ["Additional fare: the figure is indicative. ...", "..."]
    }
  }]
}
```

Other outcomes:

| Case | Result |
| --- | --- |
| Out-of-scope request (alternate airports; for eligible bookings also a request after 23 Nov or a departure outside 18-23 Nov) | `200`, `status: revenue_management_review`, no options, reasons in `escalation_reasons` |
| No valid flight or split | `200`, `status: unresolved`, `route_to: agent`, reasons in `unresolved_reasons` |
| Unknown booking ID | `404` |
| `passengers` does not match `party_size` | `422` |
| Supabase not configured or unreachable | `503` with the reason |
| OpenRouter down, unconfigured or returns unsupported text | `200` with validated options and `explanation.source: fallback` |

## How this follows REBOOKING_SPEC.md

| Spec | Implementation |
| --- | --- |
| Assistant proposes, agent approves | Suggestion endpoints only read. Confirm records the agent's decision and nothing else. Every response lists `required_confirmations`, ending with the family's acceptance. |
| `waiver_eligible` is final (1.3-1.4) | The flag is imported as-is and only ever read. A `false` flag switches the fare branch; it never rejects or escalates. |
| Same airport pair, at or after `earliest_acceptable_departure`, enough seats, `scheduled`/`delayed` only | `matching.flight_violations` runs on every flight on the route; only flights for the booking's own airport pair are read. Rejected flights are listed with reasons in `excluded_flights`. |
| Checks apply to every proposed flight | Split flights come from the same filtered list; a test asserts every flight of every option for all 140 bookings. |
| Ranking: same flight and same row, then earliest | Whole-party flights first (those whose `open_seats_adjacent_max` covers the party ahead of the rest), each tier by departure. A split is added only when it leaves before the first whole-party flight. |
| Never infer adjacency | Seating is always `requires_agent_verification` for parties of two or more: there is no seat map. |
| Split rules | All children travel on one flight with a responsible adult; an elderly traveler travelling with a child stays in that group; a child is never placed without an adult. If no combination works the result is `unresolved`. |
| Name every traveler; never invent ages | Names and types are used only when the agent supplies them. Otherwise the split shows seat counts and asks for the details. `agent_note` is shown, never parsed. |
| Routing to Revenue Management (2.5, 4.3) | Alternate airports, requests after 23 Nov, departures outside 18-23 Nov. No options are produced for these. |
| Eligible fares (3.1-3.6) | `fare_paid_usd` carried over, zero difference either way, zero change charges, original benefits kept, same treatment and the documentation line on each split flight. |
| Not eligible (4) | The 4.1 rule for the original fare class, an indicative additional fare marked `requires verification`, no documentation line. |
| Loyalty tier (4.2) | Not an input to the fare code; a test confirms it changes nothing. |
| No invented inventory, prices, connections | Seats proposed never exceed `open_seats_total` and a flight appears once per option. Onward connections, refunds and change charges are returned as items to verify. |
| Draft notes and notifications | Written by the model (or the fallback) and labelled as drafts. Nothing is sent. |

### Language model boundaries

The model receives only the validated result: route, party size, fare class, the approved flights and
the fare summary. It does not receive names, the booking ID, loyalty tier or the free-text agent note;
travelers appear as `Traveler 1 (adult)`. Its reply is rejected, and the fallback used, if it is not
valid JSON, changes `waiver_eligible` or `status`, omits or adds an option, mentions a flight number
that is not an approved option, mentions a dollar amount that is not in the deterministic result, or
writes the waiver documentation line itself (the code adds that line).

## Conflicts between the acceptance criteria and the spec, and the choices made

1. **When to split.** The spec originally split a party only when no flight had enough seats. The
   criteria require a split when the best flight cannot seat the party side by side (party of 4, three
   seats together). **Choice: the page follows the criteria**, because that is what the handoff test
   checks, and `REBOOKING_SPEC.md` (Split Parties) was updated to say so. The cost is that splits are
   common: 64 of 140 bookings in the supplied data are `split_party_confirm`, including couples who
   could fly on one flight in separate seats. Every split therefore tells the agent to ask the family,
   and nothing is confirmed automatically. `POST /rebooking-suggestions` still lists the whole-party
   alternatives for the same booking.
2. **Children.** The page's split has no passenger details, so it cannot apply the spec's rule that
   children stay with a responsible adult. The lead passenger is placed with the larger group and the
   agent is told to ask the family.
3. **"Each suggestion comes from the model."** The model writes the reason; it does not pick flights.
4. **File name.** The criteria refer to `SPEC.md`; the file is `REBOOKING_SPEC.md`.
5. **No natural `no_option_found`.** With availability as of 18 November every booking has an option.
   The state is covered by tests and appears with a later `REBOOKING_AS_OF`.

## Data issues, conflicts and assumptions

Found while inspecting the supplied files. None was filled in by guessing.

1. **The availability file is cut off.** It ends mid-row at line 155 (`WN1154,LAS,DEN,2026`). That row is
   rejected. The 153 complete rows cover 18-21 November only, so there is no inventory for 22-23
   November although the window runs to the 23rd.
2. **File names.** The spec and bulletin name `cancelled_bookings_denver_storm.csv` and
   `flight_seat_availability.csv`; the files supplied were named differently. They are stored in
   `data/` under the spec's names, contents unchanged.
3. **No confirmation number.** The bulletin's documentation line needs the original confirmation
   number; the bookings file has only `booking_id`. The line is drafted with `booking_id`, flagged in
   `missing_information`, and replaced when the agent passes `original_confirmation_number`.
4. **No passenger rows and no seat map.** Only the lead name, party size and a free-text note exist.
   `open_seats_adjacent_max` is a count, not a seat map.
5. **Fare data for non-covered bookings.** The bulletin speaks of "the open fare on the new flight" and
   "standard fare rules". The data has `base_fare_usd` (unit not stated) and no standard fare rules.
   The additional fare shown assumes `base_fare_usd` is per passenger and `fare_paid_usd` is the party
   total; it is labelled indicative and `requires verification`. Refunds and change charges are not
   calculated.
6. **Window for non-covered bookings.** The spec lists the 18-23 November window and the 23 November
   request cut-off without saying which bookings they bind. The bulletin puts both in the waiver
   section and says non-covered bookings must meet 2.2-2.4 (4.3). The bulletin is followed: the window
   and cut-off apply to eligible bookings only. Please confirm.
7. **No time zones.** All datetimes are compared as written. `as_of` is treated the same way.
8. **Onward connections.** `onward_connection_flight_no` values are not in the availability file, so
   connections are flagged for the agent, not checked.
9. **Infants.** `travels_with_infant` does not say whether the infant is counted in `party_size`.
10. **Elderly travelers.** The spec covers one child with an elderly traveler. The same grouping is
    applied when there are several children. With no children there is no rule, so none is applied.
11. **Seat holds.** The readout recommends seat holds; the spec says not to promise them. None are made.

## Verification status

- Verified locally: 90 service tests and 18 page tests pass; the page type-checks and builds; the migration applies (twice) to a real PostgreSQL instance and
  accepts the full import payload; the server starts and reports missing configuration correctly.
- Verified live: import through the Supabase API (run twice), reads from the service, and OpenRouter
  explanations passing validation. The first page was run in Chrome against the live project: BKG-10050
  opened, Confirm recorded the decision in `rebooking_confirmations`, and the list went from 140 to 139.
  The redesigned page was run the same way for every screen; no further confirmation was recorded
  with it, so its Confirm path is covered by the service tests and the earlier live run.
- Not done: the five timed itineraries. That is Rosalind's acceptance run.
