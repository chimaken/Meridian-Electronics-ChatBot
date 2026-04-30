"""PIN verification against the Meridian MCP server (same transport as the agent)."""

from __future__ import annotations

import logging
import re
from typing import Any

from meridian.auth.models import CustomerAuth
from meridian.config import Settings, get_settings
from meridian.mcp.client import MCPClient

logger = logging.getLogger(__name__)

_UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


def _extract_customer_id(tool_text: str) -> str | None:
    m = _UUID_RE.search(tool_text or "")
    return m.group(0) if m else None


async def verify_customer_pin_mcp(
    email: str,
    pin: str,
    settings: Settings | None = None,
) -> CustomerAuth:
    """Call MCP tool `verify_customer_pin`; parse `customer_id` when present."""
    settings = settings or get_settings()
    email_n = email.strip()
    pin_n = pin.strip()
    if not email_n or not pin_n:
        return CustomerAuth(verified=False, email=email_n or None)

    client = MCPClient(
        server_url=settings.mcp_server_url,
        connect_timeout_s=settings.mcp_connect_timeout_s,
        read_timeout_s=settings.mcp_read_timeout_s,
    )
    args: dict[str, Any] = {"email": email_n, "pin": pin_n}

    try:
        async with client.connect() as session:
            result = await MCPClient.call_tool(session, "verify_customer_pin", args)
    except Exception as exc:  # noqa: BLE001
        logger.exception("verify_customer_pin MCP call failed")
        return CustomerAuth(verified=False, email=email_n)

    text = MCPClient.tool_result_to_text(result)
    if getattr(result, "isError", False):
        logger.info("PIN verification failed (tool error): %s", text[:300])
        return CustomerAuth(verified=False, email=email_n)

    cid = _extract_customer_id(text)
    return CustomerAuth(verified=True, customer_id=cid, email=email_n)
