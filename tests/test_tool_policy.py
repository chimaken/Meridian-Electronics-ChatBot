"""Tool policy: guest vs signed-in and forced customer_id."""

from __future__ import annotations

from meridian.agent.tool_policy import (
    PUBLIC_TOOL_NAMES,
    filter_openrouter_tools,
    is_session_authenticated,
    prepare_tool_call,
)
from meridian.auth.models import CustomerAuth


def _tool(name: str) -> dict:
    return {"type": "function", "function": {"name": name, "description": "x", "parameters": {"type": "object"}}}


def test_guest_only_sees_public_tools_in_filter() -> None:
    tools = [_tool(n) for n in ("list_products", "list_orders", "verify_customer_pin")]
    guest = CustomerAuth()
    filt = filter_openrouter_tools(tools, guest)
    names = {t["function"]["name"] for t in filt}
    assert names == {"list_products", "verify_customer_pin"}


def test_signed_in_sees_all_tools() -> None:
    tools = [_tool(n) for n in ("list_products", "list_orders")]
    auth = CustomerAuth(
        verified=True,
        customer_id="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
        email="u@example.com",
    )
    assert filter_openrouter_tools(tools, auth) == tools


def test_guest_denied_list_orders() -> None:
    ok, args, denial = prepare_tool_call(
        "list_orders",
        {"status": "submitted"},
        CustomerAuth(),
    )
    assert ok is False
    assert "Sign in" in denial


def test_guest_allowed_verify_pin() -> None:
    ok, args, denial = prepare_tool_call(
        "verify_customer_pin",
        {"email": "a@b.com", "pin": "1234"},
        CustomerAuth(),
    )
    assert ok is True
    assert denial == ""


def test_signed_in_forces_customer_id_on_list_orders() -> None:
    cid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    ok, args, denial = prepare_tool_call(
        "list_orders",
        {"status": None},
        CustomerAuth(verified=True, customer_id=cid, email="u@example.com"),
    )
    assert ok is True
    assert args.get("customer_id") == cid


def test_signed_in_forces_customer_id_on_create_order() -> None:
    cid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    ok, args, denial = prepare_tool_call(
        "create_order",
        {"customer_id": "wrong-id", "items": []},
        CustomerAuth(verified=True, customer_id=cid, email="u@example.com"),
    )
    assert ok is True
    assert args.get("customer_id") == cid


def test_session_authenticated_requires_uuid() -> None:
    assert is_session_authenticated(CustomerAuth()) is False
    assert is_session_authenticated(CustomerAuth(verified=True, customer_id="", email="x")) is False
    assert (
        is_session_authenticated(
            CustomerAuth(verified=True, customer_id="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee", email="x")
        )
        is True
    )


def test_public_tool_names_cover_catalog_and_pin() -> None:
    assert "verify_customer_pin" in PUBLIC_TOOL_NAMES
    assert "list_products" in PUBLIC_TOOL_NAMES
