#!/usr/bin/env python3
"""Connect to the Meridian order MCP (Streamable HTTP) and list tools.

Usage:
  set MCP_SERVER_URL in .env or environment, then:
  python scripts/list_mcp_tools.py
  python scripts/list_mcp_tools.py --json
  python scripts/list_mcp_tools.py --include-resources
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from typing import Any

import httpx
from dotenv import load_dotenv

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


def _schema_to_jsonable(schema: Any) -> Any:
    if schema is None:
        return None
    if hasattr(schema, "model_dump"):
        return schema.model_dump(mode="json")
    if isinstance(schema, dict):
        return schema
    try:
        return json.loads(schema)  # type: ignore[arg-type]
    except (TypeError, json.JSONDecodeError):
        return str(schema)


def _streams_pair(streams: Any) -> tuple[Any, Any]:
    """Support both 2- and 3-tuple yields from `streamable_http_client`."""
    if isinstance(streams, (list, tuple)) and len(streams) >= 2:
        return streams[0], streams[1]
    raise TypeError(f"Unexpected streamable_http_client yield: {type(streams)}")


async def run(
    *,
    url: str,
    as_json: bool,
    include_resources: bool,
    include_prompts: bool,
    connect_timeout: float,
    read_timeout: float,
) -> int:
    # Tighter HTTP timeouts so a bad URL fails fast instead of hanging.
    timeout = httpx.Timeout(read_timeout, connect=connect_timeout)
    async with httpx.AsyncClient(timeout=timeout) as http_client:
        async with streamable_http_client(url, http_client=http_client) as streams:
            read_stream, write_stream = _streams_pair(streams)
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

                tools_result = await session.list_tools()
                tools = list(tools_result.tools)

                resources_payload: list[dict[str, Any]] = []
                prompts_payload: list[dict[str, Any]] = []

                if include_resources:
                    res = await session.list_resources()
                    for r in res.resources:
                        resources_payload.append(
                            {
                                "uri": str(r.uri),
                                "name": getattr(r, "name", None),
                                "description": getattr(r, "description", None),
                                "mimeType": getattr(r, "mimeType", None),
                            }
                        )

                if include_prompts:
                    try:
                        pr = await session.list_prompts()
                        for p in pr.prompts:
                            prompts_payload.append(
                                {
                                    "name": p.name,
                                    "description": getattr(p, "description", None),
                                }
                            )
                    except Exception as exc:  # noqa: BLE001 — optional capability
                        prompts_payload.append({"_error": f"list_prompts unsupported or failed: {exc}"})

                tools_payload = [
                    {
                        "name": t.name,
                        "description": (t.description or "").strip(),
                        "inputSchema": _schema_to_jsonable(getattr(t, "inputSchema", None)),
                    }
                    for t in tools
                ]

                if as_json:
                    out: dict[str, Any] = {
                        "mcpServerUrl": url,
                        "tools": tools_payload,
                    }
                    if include_resources:
                        out["resources"] = resources_payload
                    if include_prompts:
                        out["prompts"] = prompts_payload
                    print(json.dumps(out, indent=2))
                    return 0

                print(f"MCP server: {url}\n")
                print(f"Tools ({len(tools)}):\n")
                for t in tools:
                    print(f"  • {t.name}")
                    if t.description:
                        for line in t.description.strip().splitlines():
                            print(f"      {line}")
                    schema = _schema_to_jsonable(getattr(t, "inputSchema", None))
                    if schema:
                        print("    inputSchema:")
                        print(json.dumps(schema, indent=6))
                    print()

                if include_resources and resources_payload:
                    print(f"Resources ({len(resources_payload)}):\n")
                    for r in resources_payload:
                        print(f"  • {r.get('uri')}")
                    print()

                if include_prompts and prompts_payload:
                    print("Prompts:\n")
                    print(json.dumps(prompts_payload, indent=2))
                    print()

                return 0


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="List tools from Meridian MCP (Streamable HTTP).")
    parser.add_argument(
        "--url",
        default=os.environ.get("MCP_SERVER_URL", "").strip(),
        help="MCP endpoint (default: env MCP_SERVER_URL)",
    )
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    parser.add_argument(
        "--include-resources",
        action="store_true",
        help="Also list MCP resources (if supported).",
    )
    parser.add_argument(
        "--include-prompts",
        action="store_true",
        help="Also list MCP prompts (if supported).",
    )
    parser.add_argument(
        "--connect-timeout",
        type=float,
        default=15.0,
        help="HTTP connect timeout in seconds (default: 15).",
    )
    parser.add_argument(
        "--read-timeout",
        type=float,
        default=60.0,
        help="HTTP read timeout in seconds (default: 60).",
    )
    args = parser.parse_args()

    if not args.url:
        print(
            "Missing MCP URL. Set MCP_SERVER_URL or pass --url.\n"
            "Example: copy .env.example to .env and set MCP_SERVER_URL.",
            file=sys.stderr,
        )
        sys.exit(2)

    try:
        code = asyncio.run(
            run(
                url=args.url.rstrip("/"),
                as_json=args.json,
                include_resources=args.include_resources,
                include_prompts=args.include_prompts,
                connect_timeout=args.connect_timeout,
                read_timeout=args.read_timeout,
            )
        )
    except Exception as exc:  # noqa: BLE001
        print(f"Connection failed: {exc}", file=sys.stderr)
        sys.exit(1)
    else:
        raise SystemExit(code)


if __name__ == "__main__":
    main()
