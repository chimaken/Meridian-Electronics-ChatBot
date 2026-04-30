"""OpenRouter chat completions using `httpx` only (no vendor SDK)."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx


class OpenRouterError(Exception):
    """OpenRouter returned an error or rate limit; safe to show to the user."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        self.status_code = status_code
        super().__init__(message)


def _error_detail(resp: httpx.Response) -> str:
    try:
        data = resp.json()
        err = data.get("error")
        if isinstance(err, dict):
            return str(err.get("message") or err)[:800]
        return str(err or data)[:800]
    except Exception:
        return (resp.text or "")[:800]


class OpenRouterClient:
    """POST https://openrouter.ai/api/v1/chat/completions — OpenAI-compatible payload."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        http_referer: str | None = None,
        app_name: str | None = None,
        timeout_s: float = 120.0,
        max_retries_429: int = 3,
        base_delay_429_s: float = 1.5,
    ) -> None:
        self._api_key = api_key
        self._base = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout_s
        self._headers: dict[str, str] = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        if http_referer:
            self._headers["HTTP-Referer"] = http_referer
        if app_name:
            self._headers["X-Title"] = app_name
        self._max_retries_429 = max(0, max_retries_429)
        self._base_delay_429_s = max(0.1, base_delay_429_s)

    async def chat_completion(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools
        if tool_choice is not None:
            payload["tool_choice"] = tool_choice

        url = f"{self._base}/chat/completions"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp: httpx.Response | None = None
            attempts = self._max_retries_429 + 1
            for attempt in range(attempts):
                try:
                    resp = await client.post(url, headers=self._headers, json=payload)
                except httpx.TimeoutException as exc:
                    raise OpenRouterError(
                        "OpenRouter request timed out. Try again, increase OPENROUTER_TIMEOUT_S, "
                        "or use a smaller / faster model."
                    ) from exc
                except httpx.RequestError as exc:
                    raise OpenRouterError(
                        f"Network error calling OpenRouter: {exc}. Check your connection and try again."
                    ) from exc

                if resp.status_code != 429:
                    break
                if attempt >= attempts - 1:
                    raise OpenRouterError(
                        "OpenRouter rate limit (HTTP 429). Wait a minute, reduce usage, or switch "
                        f"OPENROUTER_MODEL to another tier (e.g. a cheaper / higher-capacity slug). "
                        f"Detail: {_error_detail(resp)}",
                        status_code=429,
                    )
                retry_after_header = resp.headers.get("Retry-After") or resp.headers.get("retry-after")
                if retry_after_header:
                    try:
                        delay_s = float(retry_after_header)
                    except ValueError:
                        delay_s = self._base_delay_429_s * (2**attempt)
                else:
                    delay_s = self._base_delay_429_s * (2**attempt)
                delay_s = min(max(delay_s, 0.5), 60.0)
                await asyncio.sleep(delay_s)

            assert resp is not None

            if resp.status_code in (502, 503, 504):
                raise OpenRouterError(
                    f"OpenRouter gateway error (HTTP {resp.status_code}). "
                    "Upstream timed out or is unavailable — retry shortly or pick another model. "
                    f"Detail: {_error_detail(resp)}",
                    status_code=resp.status_code,
                )
            if resp.status_code >= 400:
                raise OpenRouterError(
                    f"OpenRouter request failed (HTTP {resp.status_code}): {_error_detail(resp)}",
                    status_code=resp.status_code,
                )
            try:
                return resp.json()
            except Exception as exc:
                raise OpenRouterError(
                    f"Invalid JSON from OpenRouter: {exc}",
                    status_code=resp.status_code,
                ) from exc
