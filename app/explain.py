"""OpenRouter wording for results that are already validated.

The model only writes prose. Its output is checked against the deterministic result and
discarded in favour of a plain fallback if it is unavailable or says anything unsupported.
"""

import json
import re
from decimal import Decimal, InvalidOperation

import httpx

from app.config import Settings
from app.models import Explanation, SuggestionResponse
from app.policy import DOCUMENTATION_PREFIX

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MAX_TEXT_LENGTH = 2000
# OpenRouter reserves credit for the whole cap before the call, so a generous cap can be refused
# on a low balance. The four texts together run to about 500 tokens.
MAX_OUTPUT_TOKENS = 800

SYSTEM_PROMPT = """You write short agent-facing text for an airline rebooking desk.
You are given a validated result as JSON. It is final: do not change eligibility, routing, flights,
seats or fares, and do not add flights, prices, times, seat assignments, policy or promises.
Mention only flight numbers and dollar amounts that appear in the input. Do not write the waiver
documentation line; the system adds it. Nothing has been booked: describe proposals, not actions taken.
Reply with one JSON object and nothing else:
{"waiver_eligible": <copy from input>, "status": <copy from input>,
 "summary": "<2-4 sentences for the agent>",
 "option_explanations": {"<option_id>": "<1-3 sentences>", ... one entry per option in the input},
 "booking_note": "<draft note for the booking record, to be saved only after the customer accepts>",
 "customer_notification_draft": "<draft message, to be sent by the agent only after acceptance>"}"""


def model_input(result: SuggestionResponse) -> dict:
    """Only what the wording needs. No names, booking id, loyalty tier or free-text notes."""
    b = result.booking
    return {
        "status": result.status,
        "route_to": result.route_to,
        "waiver_eligible": b.waiver_eligible,
        "party_size": b.party_size,
        "route": f"{b.origin_airport}-{b.destination_airport}",
        "original_fare_class": b.fare_class,
        "options": [
            {
                "option_id": o.option_id,
                "type": o.type,
                "flights": [
                    {
                        "flight_no": f.flight_no,
                        "departure": f.departure_datetime.isoformat(),
                        "arrival": f.arrival_datetime.isoformat(),
                        "status": f.flight_status,
                        "weather_risk_flag": f.weather_risk_flag,
                        "seats_proposed": f.seats_proposed,
                        "open_seats_total": f.open_seats_total,
                        "open_seats_adjacent_max": f.open_seats_adjacent_max,
                        "travelers": _labels(result, f.travelers),
                        "includes_lead_passenger": f.includes_lead_passenger,
                    }
                    for f in o.flights
                ],
                "seating": o.seating.status,
                "fare_treatment": o.fare_treatment.summary,
                "warnings": o.warnings,
            }
            for o in result.options
        ],
        "escalation_reasons": result.escalation_reasons,
        "unresolved_reasons": result.unresolved_reasons,
        "missing_information": [_scrub(result, text) for text in result.missing_information],
    }


def _labels(result: SuggestionResponse, travelers) -> list[str] | None:
    """'Traveler 2 (child)' instead of names."""
    if travelers is None:
        return None
    names = [p.name for o in result.options for f in o.flights for p in (f.travelers or [])]
    order = list(dict.fromkeys(names))
    return [f"Traveler {order.index(p.name) + 1} ({p.type})" for p in travelers]


def _scrub(result: SuggestionResponse, text: str) -> str:
    return text.replace(result.booking.booking_id, "[booking id]")


def validate(raw: str, result: SuggestionResponse) -> dict:
    """Return the parsed model output, or raise ValueError saying what is unsupported."""
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"not valid JSON ({exc.msg})") from exc
    if not isinstance(data, dict):
        raise ValueError("not a JSON object")

    if data.get("waiver_eligible") is not result.booking.waiver_eligible:
        raise ValueError("waiver_eligible does not match the booking's flag")
    if data.get("status") != result.status:
        raise ValueError("status does not match the deterministic result")

    explanations = data.get("option_explanations")
    approved = {o.option_id for o in result.options}
    if not isinstance(explanations, dict) or set(explanations) != approved:
        raise ValueError("option_explanations must cover exactly the approved options")

    texts = [data.get("summary"), data.get("booking_note"), data.get("customer_notification_draft")]
    texts += list(explanations.values())
    if not all(isinstance(t, str) and 0 < len(t) <= MAX_TEXT_LENGTH for t in texts):
        raise ValueError("a text field is missing, empty or too long")
    prose = "\n".join(texts)

    flights = {f.flight_no for o in result.options for f in o.flights}
    if result.booking.onward_connection_flight_no:  # named in missing_information, never as an option
        flights.add(result.booking.onward_connection_flight_no)
    mentioned = {m.replace(" ", "") for m in re.findall(r"\bWN ?\d+\b", prose)}
    if mentioned - flights:
        raise ValueError(f"mentions flights that are not approved: {sorted(mentioned - flights)}")

    allowed = {Decimal(0), result.booking.fare_paid_usd}
    for o in result.options:
        allowed.update(f.base_fare_usd for f in o.flights)
        for amount in (o.fare_treatment.indicative_open_fare_total_usd, o.fare_treatment.indicative_additional_fare_usd):
            if amount is not None:
                allowed.add(amount)
    for match in re.findall(r"(?:\$|USD)\s?([\d,]+(?:\.\d+)?)", prose):
        try:
            amount = Decimal(match.replace(",", ""))
        except InvalidOperation:
            raise ValueError(f"unreadable amount {match!r}") from None
        if amount not in allowed:
            raise ValueError(f"mentions an amount that is not in the deterministic result: {match}")

    if "STORM WAIVER" in prose.upper():
        raise ValueError("wrote the waiver documentation line, which only the system may add")
    return data


def fallback(result: SuggestionResponse, reason: str) -> Explanation:
    b = result.booking
    route = f"{b.origin_airport}-{b.destination_airport}"
    if result.status == "revenue_management_review":
        summary = "Not processed by agents: send to Revenue Management for manual review. " + " ".join(
            result.escalation_reasons
        )
    elif result.status == "unresolved":
        summary = "Unresolved, back to the agent. " + " ".join(result.unresolved_reasons)
    else:
        basis = "storm waiver applies" if b.waiver_eligible else "outside the waiver, original fare rules apply"
        summary = (
            f"{len(result.options)} validated option(s) for a party of {b.party_size} on {route} ({basis}). "
            "Nothing is booked or held; the customer must accept before any change."
        )
    per_option = {}
    for o in result.options:
        flights = "; ".join(
            f"{f.flight_no} departing {f.departure_datetime:%d %b %H:%M} ({f.flight_status}), "
            f"{f.seats_proposed} seat(s)"
            for f in o.flights
        )
        per_option[o.option_id] = f"{'Split' if o.type == 'split' else 'Whole party'}: {flights}. {o.fare_treatment.summary}"
    note = "Draft - complete after the customer accepts. " + summary
    return Explanation(
        source="fallback",
        fallback_reason=reason,
        summary=summary,
        option_explanations=per_option,
        booking_note=_with_documentation(result, note),
        customer_notification_draft=(
            "Draft - not sent. "
            + ("Your rebooking request has been passed to a specialist team for review."
               if result.status == "revenue_management_review"
               else "We are still looking for a suitable flight for you."
               if result.status == "unresolved"
               else f"We have found rebooking options for your {route} trip; your agent will confirm the details with you.")
        ),
    )


def _with_documentation(result: SuggestionResponse, note: str) -> str:
    """Append the 3.6 line deterministically (eligible bookings with options only)."""
    lines = {f.waiver_documentation_line for o in result.options for f in o.flights if f.waiver_documentation_line}
    if not lines:
        return note
    return f"{note}\nRecord on each rebooked flight: {lines.pop()}"


def explain(result: SuggestionResponse, settings: Settings, client: httpx.Client | None = None) -> Explanation:
    if not settings.openrouter_api_key:
        return fallback(result, "OPENROUTER_API_KEY is not configured")
    try:
        response = (client or httpx).post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
            json={
                "model": settings.openrouter_model,
                "temperature": 0,
                "max_tokens": MAX_OUTPUT_TOKENS,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": json.dumps(model_input(result))},
                ],
            },
            timeout=settings.openrouter_timeout_seconds,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        return fallback(result, f"OpenRouter request failed: {type(exc).__name__}")
    try:
        data = validate(content if isinstance(content, str) else "", result)
    except ValueError as exc:
        return fallback(result, f"Model output rejected: {exc}")
    return Explanation(
        source="openrouter",
        model=settings.openrouter_model,
        summary=data["summary"],
        option_explanations=data["option_explanations"],
        booking_note=_with_documentation(result, data["booking_note"]),
        customer_notification_draft=data["customer_notification_draft"],
    )
