"""Check that Supabase and OpenRouter are configured and reachable. Prints no secrets.

    uv run python -m scripts.check_setup
"""

import sys

import httpx

from app.config import get_settings

TABLES = ("cancelled_bookings", "flight_seat_availability")


def main() -> int:
    settings = get_settings()
    ok = True

    if not (settings.supabase_url and settings.supabase_service_role_key):
        print("supabase: NOT CONFIGURED (set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY)")
        ok = False
    else:
        from supabase import create_client

        client = create_client(settings.supabase_url, settings.supabase_service_role_key)
        for table in TABLES:
            try:
                count = client.table(table).select("*", count="exact", head=True).execute().count
                print(f"supabase: {table} reachable, {count} rows")
            except Exception as exc:
                print(f"supabase: {table} FAILED ({type(exc).__name__}: {exc})")
                ok = False

    if not settings.openrouter_api_key:
        print("openrouter: NOT CONFIGURED (set OPENROUTER_API_KEY)")
        ok = False
    else:
        response = httpx.get(
            "https://openrouter.ai/api/v1/key",
            headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
            timeout=settings.openrouter_timeout_seconds,
        )
        if response.status_code == 200:
            print(f"openrouter: key accepted, model {settings.openrouter_model}")
        else:
            print(f"openrouter: key REJECTED (HTTP {response.status_code})")
            ok = False

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
