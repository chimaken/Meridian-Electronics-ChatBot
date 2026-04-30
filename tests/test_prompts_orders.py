"""Prompt content: orders/listings guidance and authentication blocks."""

from __future__ import annotations

from meridian.agent.prompts import MERIDIAN_SYSTEM_PROMPT, meridian_system_prompt
from meridian.auth.models import CustomerAuth


def test_orders_guidance_in_base_prompt() -> None:
    assert "list_orders" in MERIDIAN_SYSTEM_PROMPT
    assert "Ground every count" in MERIDIAN_SYSTEM_PROMPT
    assert "do not infer totals" in MERIDIAN_SYSTEM_PROMPT.lower()
    assert "Avoid walls of UUIDs" in MERIDIAN_SYSTEM_PROMPT


def test_signed_in_prompt_includes_customer_id_placeholder() -> None:
    auth = CustomerAuth(
        verified=True,
        customer_id="11111111-1111-1111-1111-111111111111",
        email="a@example.com",
    )
    text = meridian_system_prompt(auth)
    assert "Session authentication" in text
    assert "a@example.com" in text
    assert "11111111-1111-1111-1111-111111111111" in text
    assert "list_orders" in text


def test_anonymous_prompt_mentions_sign_in() -> None:
    text = meridian_system_prompt(CustomerAuth())
    assert "not signed in" in text.lower() or "Not signed in" in text
