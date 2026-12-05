import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    supabase_url: str
    supabase_service_role_key: str
    openrouter_api_key: str
    openrouter_model: str
    openrouter_timeout_seconds: float
    # Optional fixed request time (naive ISO datetime). Empty = the real clock.
    rebooking_as_of: str = ""


def get_settings() -> Settings:
    load_dotenv()
    return Settings(
        supabase_url=os.getenv("SUPABASE_URL", "").strip(),
        supabase_service_role_key=os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip(),
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY", "").strip(),
        openrouter_model=os.getenv("OPENROUTER_MODEL", "").strip() or "anthropic/claude-sonnet-5.5",
        openrouter_timeout_seconds=float(os.getenv("OPENROUTER_TIMEOUT_SECONDS", "").strip() or 30),
        rebooking_as_of=os.getenv("REBOOKING_AS_OF", "").strip(),
    )
