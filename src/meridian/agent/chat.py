"""Orchestration: OpenRouter + MCP tools (no UI concerns)."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from meridian.agent.prompts import meridian_system_prompt
from meridian.agent.tool_policy import filter_openrouter_tools, prepare_tool_call
from meridian.auth.models import CustomerAuth
from meridian.config import Settings, get_settings
from meridian.llm.openrouter import OpenRouterClient, OpenRouterError
from meridian.mcp.client import MCPClient, mcp_tool_specs_for_llm

logger = logging.getLogger(__name__)


def _mcp_network_user_message(exc: BaseException, mcp_url: str) -> str | None:
    """If exc (or a nested ExceptionGroup) is httpx MCP connectivity, return a user-facing string."""
    if isinstance(exc, httpx.ConnectError):
        logger.warning("MCP unreachable (connect): %s", exc)
        return (
            "Cannot reach the Meridian order service (network/DNS). Check your internet connection, "
            f"VPN/firewall, and `MCP_SERVER_URL` in `.env` (currently `{mcp_url}`). "
            f"Details: {exc}"
        )
    if isinstance(exc, BaseExceptionGroup):
        for sub in exc.exceptions:
            msg = _mcp_network_user_message(sub, mcp_url)
            if msg is not None:
                return msg
        return None
    if isinstance(exc, httpx.RequestError):
        logger.warning("MCP request error: %s", exc)
        return f"Meridian MCP request failed: {exc}"
    return None


def _gradio_history_to_messages(history: list[list[str | None]]) -> list[dict[str, Any]]:
    """Convert Gradio Chatbot `history` (tuples) to OpenAI-style messages (no system)."""
    out: list[dict[str, Any]] = []
    for turn in history:
        if not turn or len(turn) < 2:
            continue
        u, a = turn[0], turn[1]
        if u is not None and str(u).strip():
            out.append({"role": "user", "content": str(u)})
        if a is not None and str(a).strip():
            out.append({"role": "assistant", "content": str(a)})
    return out


class ChatService:
    """One agent turn: may include multiple LLM rounds for tool use."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._mcp = MCPClient(
            server_url=self._settings.mcp_server_url,
            connect_timeout_s=self._settings.mcp_connect_timeout_s,
            read_timeout_s=self._settings.mcp_read_timeout_s,
        )
        self._llm = OpenRouterClient(
            api_key=self._settings.openrouter_api_key,
            base_url=self._settings.openrouter_base_url,
            model=self._settings.openrouter_model,
            http_referer=self._settings.openrouter_http_referer,
            app_name=self._settings.openrouter_app_name,
            timeout_s=self._settings.openrouter_timeout_s,
            max_retries_429=self._settings.openrouter_429_max_retries,
            base_delay_429_s=self._settings.openrouter_429_base_delay_s,
        )

    async def run_turn(
        self,
        user_message: str,
        history: list[list[str | None]],
        *,
        auth: CustomerAuth | None = None,
    ) -> str:
        """Return assistant text for one new user message (blocking until complete)."""
        prior = _gradio_history_to_messages(history)
        system_text = meridian_system_prompt(auth)
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_text},
            *prior,
            {"role": "user", "content": user_message},
        ]

        mcp_url = self._settings.mcp_server_url
        try:
            async with self._mcp.connect() as session:
                tools_list = await MCPClient.list_tools(session)
                tools = filter_openrouter_tools(mcp_tool_specs_for_llm(tools_list), auth)

                for _round_i in range(self._settings.agent_max_tool_rounds):
                    try:
                        data = await self._llm.chat_completion(
                            messages=messages,
                            tools=tools,
                            temperature=self._settings.llm_temperature,
                        )
                    except OpenRouterError as exc:
                        return str(exc)

                    choice = (data.get("choices") or [{}])[0]
                    msg = choice.get("message") or {}
                    role = msg.get("role") or "assistant"
                    content = msg.get("content")
                    tool_calls = msg.get("tool_calls")

                    if tool_calls:
                        messages.append(
                            {
                                "role": role,
                                "content": content,
                                "tool_calls": tool_calls,
                            }
                        )
                        for tc in tool_calls:
                            fn = tc.get("function") or {}
                            name = fn.get("name") or ""
                            raw_args = fn.get("arguments") or "{}"
                            try:
                                args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                            except json.JSONDecodeError:
                                args = {}
                                logger.warning("Bad tool JSON for %s: %s", name, raw_args[:200])
                            call_id = tc.get("id") or ""
                            allow, merged_args, denial = prepare_tool_call(name, args, auth)
                            if not allow:
                                text_out = denial
                            else:
                                try:
                                    result = await MCPClient.call_tool(session, name, merged_args)
                                    text_out = MCPClient.tool_result_to_text(result)
                                except Exception as exc:  # noqa: BLE001
                                    logger.exception("MCP tool failure: %s", name)
                                    text_out = f"Tool error ({name}): {exc}"
                            messages.append(
                                {
                                    "role": "tool",
                                    "tool_call_id": call_id,
                                    "content": text_out,
                                }
                            )
                        continue

                    # Final natural-language reply
                    if isinstance(content, str) and content.strip():
                        return content.strip()
                    if isinstance(content, list):
                        return json.dumps(content)[:8000]
                    return "(No response text from model.)"

                return "Stopped after maximum tool rounds — try a simpler request."
        except Exception as exc:
            msg = _mcp_network_user_message(exc, mcp_url)
            if msg is not None:
                return msg
            raise
