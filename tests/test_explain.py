"""OpenRouter output is validated against the deterministic result; anything else falls back."""

import json

import httpx
import pytest

from app.config import Settings
from app.explain import explain, model_input, validate
from tests.conftest import suggest

SETTINGS = Settings("", "", "test-key", "test/model", 5)


def good_output(result) -> dict:
    return {
        "waiver_eligible": result.booking.waiver_eligible,
        "status": result.status,
        "summary": "Three validated options; the earliest whole-party flight is WN1092.",
        "option_explanations": {o.option_id: f"Uses {o.flights[0].flight_no}." for o in result.options},
        "booking_note": "Draft: party of 4 rebooked after customer acceptance.",
        "customer_notification_draft": "Draft: your new flight details are below.",
    }


def client_returning(content, status=200) -> httpx.Client:
    def handler(request):
        if status != 200:
            return httpx.Response(status, json={"error": "boom"})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_valid_output_is_used_and_documentation_line_is_added_by_code():
    result = suggest("BKG-10003")
    explanation = explain(result, SETTINGS, client_returning(json.dumps(good_output(result))))
    assert explanation.source == "openrouter" and explanation.model == "test/model"
    assert explanation.booking_note.endswith("STORM WAIVER DEN NOV26 BKG-10003")


def test_non_eligible_note_has_no_documentation_line():
    result = suggest("BKG-10029")
    output = good_output(result) | {"summary": "Original fare rules apply; indicative extra fare $25.60."}
    explanation = explain(result, SETTINGS, client_returning(json.dumps(output)))
    assert explanation.source == "openrouter"
    assert "STORM WAIVER" not in explanation.booking_note


@pytest.mark.parametrize(
    "change, reason",
    [
        ({"summary": "Take WN1012, it leaves earlier."}, "not approved"),  # real flight, but has no seats
        ({"summary": "Try WN4242 instead."}, "not approved"),  # invented flight
        ({"waiver_eligible": False}, "waiver_eligible"),
        ({"status": "revenue_management_review"}, "status"),
        ({"summary": "A fare difference of $85.00 applies."}, "amount"),
        ({"booking_note": "STORM WAIVER DEN NOV26 XYZ999"}, "documentation line"),
        ({"option_explanations": {"OPT-1": "Only this one."}}, "approved options"),
        ({"option_explanations": {"OPT-1": "a", "OPT-2": "b", "OPT-3": "c", "OPT-9": "extra"}}, "approved options"),
        ({"summary": ""}, "text field"),
    ],
)
def test_invalid_model_output_falls_back_to_validated_options(change, reason):
    result = suggest("BKG-10003")
    explanation = explain(result, SETTINGS, client_returning(json.dumps(good_output(result) | change)))
    assert explanation.source == "fallback"
    assert reason in explanation.fallback_reason
    assert set(explanation.option_explanations) == {o.option_id for o in result.options}
    assert "WN1092" in explanation.option_explanations["OPT-1"]


def test_non_json_output_falls_back():
    explanation = explain(suggest("BKG-10003"), SETTINGS, client_returning("Sure! Here are your options..."))
    assert explanation.source == "fallback" and "not valid JSON" in explanation.fallback_reason


def test_openrouter_error_falls_back():
    explanation = explain(suggest("BKG-10003"), SETTINGS, client_returning("", status=500))
    assert explanation.source == "fallback" and "OpenRouter request failed" in explanation.fallback_reason


def test_missing_api_key_falls_back_without_calling_out():
    explanation = explain(suggest("BKG-10003"), Settings("", "", "", "test/model", 5))
    assert explanation.source == "fallback" and "not configured" in explanation.fallback_reason


def test_fenced_json_is_accepted():
    result = suggest("BKG-10003")
    assert validate("```json\n" + json.dumps(good_output(result)) + "\n```", result)


def test_model_input_carries_no_passenger_identifiers(family):
    result = suggest("BKG-10018", passengers=family)
    sent = json.dumps(model_input(result))
    for secret in ("W. Achterberg", "BKG-10018", "Adult A", "Child B", "Two children", "loyalty"):
        assert secret not in sent
    assert "Traveler 1 (adult)" in sent and "Traveler 3 (child)" in sent  # roles only


def test_fallback_for_revenue_management_and_unresolved():
    late = suggest("BKG-10002", requested_destination_airport="HOU")
    explanation = explain(late, Settings("", "", "", "m", 5))
    assert "Revenue Management" in explanation.summary and explanation.option_explanations == {}


def test_onward_connection_number_from_the_booking_may_be_mentioned():
    result = suggest("BKG-10029")  # onward connection WN3115 is flagged for the agent
    output = good_output(result) | {"summary": "Verify the onward connection WN3115 before confirming."}
    assert validate(json.dumps(output), result)
