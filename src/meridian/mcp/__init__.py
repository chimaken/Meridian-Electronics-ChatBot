"""MCP (Model Context Protocol) integration — Streamable HTTP to Meridian order server."""

from meridian.mcp.client import MCPClient, mcp_tool_specs_for_llm

__all__ = ["MCPClient", "mcp_tool_specs_for_llm"]
