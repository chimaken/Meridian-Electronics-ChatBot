"""Enforce which MCP tools may run for guests vs signed-in customers (defense in depth)."""

from __future__ import annotations

import copy
import logging
from typing import Any

from meridian.auth.models import CustomerAuth

logger = logging.getLogger(__name__)

# Browsing / PIN verification — allowed without a session customer_id
PUBLIC_TOOL_NAMES: frozenset[str] = frozenset(
    {
        "list_products",
        "get_product",
        "search_products",
        "verify_customer_pin",
    }
)

# Require Sign-in tab session (verified + customer_id)
PROTECTED_TOOL_NAMES: frozenset[str] = frozenset(
    {
        "list_orders",
        "get_order",
        "get_customer",
        "create_order",
    }
)


def is_session_authenticated(auth: CustomerAuth | None) -> bool:
    a = auth or CustomerAuth()
    return bool(a.verified and a.customer_id)


def filter_openrouter_tools(
    tools: list[dict[str, Any]],
    auth: CustomerAuth | None,
) -> list[dict[str, Any]]:
    """Guests only receive public tool definitions so the model cannot select account tools."""
    if is_session_authenticated(auth):
        return tools
    out: list[dict[str, Any]] = []
    for t in tools:
        fn = t.get("function") or {}
        name = fn.get("name") or ""
        if name in PUBLIC_TOOL_NAMES:
            out.append(t)
    return out


def prepare_tool_call(
    name: str,
    args: dict[str, Any],
    auth: CustomerAuth | None,
) -> tuple[bool, dict[str, Any], str]:
    """
    Returns (allow_mcp, args_to_send, synthetic_denial_message).

    If allow_mcp is False, skip MCP and show synthetic_denial_message as the tool result.
    """
    a = auth or CustomerAuth()
    merged: dict[str, Any] = copy.deepcopy(args) if args else {}
    authed = is_session_authenticated(a)

    if name in PUBLIC_TOOL_NAMES:
        return True, merged, ""

    if not authed:
        msg = (
            "This action needs a signed-in customer. Use the **Sign in** tab (email + PIN), then try again. "
            "Product search does not require sign-in."
        )
        return False, merged, msg

    cid = (a.customer_id or "").strip()

    if name == "list_orders":
        merged["customer_id"] = cid
        return True, merged, ""

    if name == "create_order":
        merged["customer_id"] = cid
        return True, merged, ""

    if name == "get_customer":
        merged["customer_id"] = cid
        return True, merged, ""

    if name in PROTECTED_TOOL_NAMES:
        return True, merged, ""

    logger.info("Forwarding unclassified MCP tool: %s", name)
    return True, merged, ""
