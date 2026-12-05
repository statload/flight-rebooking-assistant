# Build prompt

The prompt given to Claude Code to load the data and build this service. It was given together with
the two CSVs (now in `data/`), the *Storm Travel Waiver Fare Rules Bulletin (Denver, November 2026)*
and [REBOOKING_SPEC.md](REBOOKING_SPEC.md).

---

Build a working rebooking suggestion service in this repository using Python, FastAPI, Supabase and OpenRouter.

Treat the waiver bulletin as the authority for policy and the spec as the source for product decisions. Inspect the actual CSV columns before designing the database. Do not invent fields, availability, prices or policy rules. Flag any conflicts or missing information.

Implement the service, not just a plan.

1. Database and setup
- Create Supabase migrations and a repeatable import script for both CSVs.
- Preserve booking identifiers, original values and the waiver_eligible flag.
- Configure Supabase and OpenRouter through environment variables.
- Include .env.example with placeholders and exclude real secrets from Git.
- If credentials are unavailable, finish everything that can be built and tested locally, then tell me exactly what to configure. Never claim an integration works without testing it.

2. Flight matching
- Implement eligibility and flight filtering in deterministic Python code, not in the language model.
- Never reassess or override waiver_eligible.
- Enforce the original origin/destination airports, applicable travel window, earliest_acceptable_departure, flight status and sufficient capacity.
- Exclude cancelled flights; scheduled and delayed flights may be used.
- Apply the checks to every flight in a split proposal.
- Route out-of-scope requests according to the bulletin.
- Do not reject or automatically escalate a booking just because waiver_eligible is false.
- Do not allocate the same available seat twice within a proposal. Suggestions do not reserve inventory; recheck availability before any future booking action.

3. Families and split parties
- Prioritize the whole family on the same flight and in the same row.
- Do not infer adjacent seating from a seat count. If seat-map data is missing, mark seating as requiring agent verification.
- When splitting is necessary, keep multiple children together with a responsible adult.
- With one child and an elderly traveler, keep both with another responsible adult.
- Show each traveler's proposed flight when passenger-level data is available. Otherwise request the missing details; never invent ages or relationships.
- The assistant proposes, the agent asks the family, and the family must accept before any change.
- If no suitable split exists, return an unresolved result for the agent.

4. Fare rules
- For eligible bookings, preserve the original fare paid and fare-class benefits. Apply no fare difference in either direction and no change or same-day charges.
- Prepare the required waiver documentation line with the original confirmation number for each rebooked flight.
- For non-eligible bookings, apply the original fare-class rules and show any additional fare for confirmation. Do not add the waiver documentation line.
- If required prices or standard fare rules are missing, return "requires verification" rather than guessing.
- Loyalty status must not change the bulletin's fare treatment.

5. OpenRouter
- Use OpenRouter to explain validated options and draft agent-facing summaries and booking notes.
- The model must not change eligibility, invent flights, calculate unsupported fares or override validation.
- Validate model responses against the approved candidate flights and deterministic results.
- Send only the data needed for the explanation; avoid unnecessary passenger identifiers.
- If OpenRouter fails or returns invalid output, return the validated options with a clear fallback explanation.

6. API
- Provide a health endpoint and an endpoint that accepts a booking ID and returns rebooking suggestions.
- Return structured JSON with flight options, passenger allocation where known, fare treatment, relevant bulletin clauses, missing information, escalation reasons and required confirmations.
- Handle unknown booking IDs and unavailable dependencies clearly.
- This is a suggestion service: do not execute bookings, charge passengers or send notifications.

7. Tests and handoff
- Test eligible and non-eligible bookings, date boundaries, earliest departure, alternate airports, cancelled flights, insufficient seats, family splits, missing data and invalid model output.
- Use the supplied datasets for realistic examples.
- Include installation, import, configuration, run and test instructions in README.md, with example API requests and responses.
- Include a short explanation of how the implementation follows REBOOKING_SPEC.md.
- Run the tests, fix failures and report what was verified, what remains unverified and any assumptions.
- Keep the implementation small and readable. No frontend is required.

Start by inspecting the repository and attached files, then implement the service end to end. Ask me only for genuinely blocking information or credentials.

---

## Page prompt

Given after the service was built, with `handoff_acceptance_criteria.md`.

Read `handoff_acceptance_criteria.md`, `REBOOKING_SPEC.md` and the existing service in `app/`. Build the agent rebooking page on top of that service and run it locally. Reuse `app/config.py`, the Supabase tables and the existing matching, fare and explanation code. Flag any conflict between the criteria, the spec and the current code before you resolve it.

Service
- Add an endpoint that lists every cancelled booking still waiting, read from Supabase, newest `cancellation_time` first.
- Each booking gets exactly one suggestion and a `suggestion_status`: `ready_to_confirm`, `split_party_confirm` or `no_option_found`.
- Flights are still chosen by the deterministic code. The short reason comes from the OpenRouter call and is validated as today. No suggestion text is hard-coded in the page.
- Split rule from the criteria: when the best flight cannot seat the party side by side, seat the largest adjacent group, including the lead passenger, on that flight, and place the rest on another flight that passes the same checks. Never assign more passengers to a flight than it has open seats.
- Add a Confirm endpoint that records the agent's confirmation against the booking in Supabase (new migration). A confirmed booking leaves the waiting list. Nothing is ever confirmed automatically, and nothing is booked.

Page
- A React 19 page in TypeScript inside a `web` folder, on one screen. It calls only the rebooking service. No second screen, tab or tool.
- Each row: `booking_id`, `lead_passenger_name`, `party_size`, `origin_airport`, `destination_airport`, `earliest_acceptable_departure`, the suggestion, its status, and a Confirm button.
- Opening a booking shows, on the same screen: target `flight_no`, `departure_datetime`, `open_seats_total`, `open_seats_adjacent_max`, whether `waiver_eligible` is true, and the model's short reason.
- A split shows who sits together on which flight, and the other passenger's `flight_no` and `departure_datetime`.
- A `no_option_found` booking still opens and says plainly that no flight met the rules. No empty panel, no endless spinner.

Run and verify
- Start the service and the page locally and open it in a browser.
- Check a `ready_to_confirm`, a `split_party_confirm` (party of 4, best flight with `open_seats_adjacent_max` of 3) and a `no_option_found` booking, then click Confirm and check the row leaves the list.
- Add tests for the list order, the three statuses, the split rule and Confirm.
- Update the README: how to run the service and the page, environment variable names only, a pointer to the spec, and a screenshot of the confirmed split. No keys anywhere in the repo.
- Report what you verified, what you could not, and any assumptions.
