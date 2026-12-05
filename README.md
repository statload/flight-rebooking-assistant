# Denver Storm Rebooking Assistant

Rebooking suggestion service for the Denver storm queue: Python, FastAPI, Supabase and OpenRouter.
Product decisions are in [REBOOKING_SPEC.md](REBOOKING_SPEC.md).

**Status: project setup.** Supabase and OpenRouter are configured through environment variables and
the database schema is in place. The service code follows.

## Configuration

Secrets live in a local `.env` file, which is git-ignored. `.env.example` lists the variables:

| Variable | Value |
| --- | --- |
| `SUPABASE_URL` | Project URL, `https://<project-ref>.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | Server-side key (service role / secret key). The tables have RLS on with no policies, so the anon key cannot read them. |
| `OPENROUTER_API_KEY` | Key from openrouter.ai |
| `OPENROUTER_MODEL` | Optional, default `anthropic/claude-sonnet-5.5` |
| `OPENROUTER_TIMEOUT_SECONDS` | Optional, default `30` |

```bash
uv sync
cp .env.example .env      # then fill in the three keys
```

## Database

`supabase/migrations/20261205000000_create_rebooking_tables.sql` creates the two tables,
`cancelled_bookings` and `flight_seat_availability`. Their columns mirror the two supplied CSVs.
Apply it in the Supabase SQL editor, or with `supabase db push` on a linked project.

## Check the setup

```bash
uv run python -m scripts.check_setup
```

It queries both Supabase tables and asks OpenRouter to confirm the key. It prints no secrets and
exits non-zero if anything is missing.
