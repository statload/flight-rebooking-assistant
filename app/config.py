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
    # Host names the service answers for (the Host header), to stop DNS rebinding.
    allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost")
    # Requests per client per minute: all endpoints, and the ones that call the model or write.
    rate_limit_per_minute: int = 120
    model_rate_limit_per_minute: int = 20


def _hosts(value: str) -> tuple[str, ...]:
    return tuple(host.strip() for host in value.split(",") if host.strip())


def get_settings() -> Settings:
    load_dotenv()
    return Settings(
        supabase_url=os.getenv("SUPABASE_URL", "").strip(),
        supabase_service_role_key=os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip(),
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY", "").strip(),
        openrouter_model=os.getenv("OPENROUTER_MODEL", "").strip() or "anthropic/claude-sonnet-5.5",
        openrouter_timeout_seconds=float(os.getenv("OPENROUTER_TIMEOUT_SECONDS", "").strip() or 30),
        rebooking_as_of=os.getenv("REBOOKING_AS_OF", "").strip(),
        allowed_hosts=_hosts(os.getenv("ALLOWED_HOSTS", "")) or ("127.0.0.1", "localhost"),
        rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MINUTE", "").strip() or 120),
        model_rate_limit_per_minute=int(os.getenv("MODEL_RATE_LIMIT_PER_MINUTE", "").strip() or 20),
    )
