"""Async MCP client over Streamable HTTP (protocol handled by `mcp`; transport uses httpx)."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import CallToolResult, Tool

try:
    from mcp.types import TextContent as _TextContent
except ImportError:  # pragma: no cover
    _TextContent = None  # type: ignore[misc, assignment]


def _schema_to_dict(schema: Any) -> dict[str, Any]:
    if schema is None:
        return {"type": "object", "properties": {}}
    if hasattr(schema, "model_dump"):
        return schema.model_dump(mode="json")
    if isinstance(schema, dict):
        return schema
    return {"type": "object", "properties": {}}


def mcp_tool_specs_for_llm(tools: list[Tool]) -> list[dict[str, Any]]:
    """Convert MCP tool definitions to OpenRouter/OpenAI `tools` JSON shape."""
    out: list[dict[str, Any]] = []
    for t in tools:
        params = _schema_to_dict(getattr(t, "inputSchema", None))
        desc = (t.description or "").strip()
        out.append(
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": desc[:16000],
                    "parameters": params,
                },
            }
        )
    return out


def _streams_pair(streams: Any) -> tuple[Any, Any]:
    if isinstance(streams, (list, tuple)) and len(streams) >= 2:
        return streams[0], streams[1]
    raise TypeError(f"Unexpected streamable_http_client yield: {type(streams)}")


class MCPClient:
    """Thin wrapper around MCP `ClientSession` for Meridian's Streamable HTTP endpoint."""

    def __init__(self, *, server_url: str, connect_timeout_s: float, read_timeout_s: float) -> None:
        self._url = server_url.rstrip("/")
        self._timeout = httpx.Timeout(read_timeout_s, connect=connect_timeout_s)

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[ClientSession]:
        async with httpx.AsyncClient(timeout=self._timeout) as http_client:
            async with streamable_http_client(self._url, http_client=http_client) as streams:
                read_stream, write_stream = _streams_pair(streams)
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    yield session

    @staticmethod
    async def list_tools(session: ClientSession) -> list[Tool]:
        result = await session.list_tools()
        return list(result.tools)

    @staticmethod
    async def call_tool(session: ClientSession, name: str, arguments: dict[str, Any]) -> CallToolResult:
        return await session.call_tool(name, arguments=arguments)

    @staticmethod
    def tool_result_to_text(result: CallToolResult) -> str:
        parts: list[str] = []
        for block in result.content:
            if _TextContent is not None and isinstance(block, _TextContent):
                parts.append(block.text or "")
            elif getattr(block, "type", None) == "text":
                parts.append(getattr(block, "text", "") or "")
            else:
                parts.append(json.dumps(block.model_dump(mode="json"), default=str))
        text = "\n".join(parts).strip()
        if text:
            return text
        if result.isError:
            return "Tool returned an error flag with no text content."
        return "(empty tool result)"
