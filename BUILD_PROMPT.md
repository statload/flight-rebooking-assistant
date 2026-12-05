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
