"""Gradio frontend — delegates all logic to `ChatService`."""

from __future__ import annotations

import inspect
import json
import logging
import os
from typing import Any

# Configure before importing Gradio (it uses httpx for telemetry / startup noise).
logging.basicConfig(level=logging.INFO, force=True)
for _name in (
    "httpx",
    "httpcore",
    "httpcore.http11",
    "httpcore.connection",
    "urllib3",
    "mcp",
    "mcp.client",
    "mcp.client.streamable_http",
):
    logging.getLogger(_name).setLevel(logging.WARNING)

import gradio as gr

from meridian.agent.chat import ChatService
from meridian.auth.models import CustomerAuth
from meridian.auth.verify import verify_customer_pin_mcp
from meridian.config import get_settings
from meridian.llm.openrouter import OpenRouterError
from meridian.ui.feedback import record_user_feedback

logger = logging.getLogger(__name__)

# Store JSON in gr.State (not dict): arbitrary-object schemas break gradio_client api_info on HF (~6.x).
_AUTH_INITIAL_JSON = json.dumps(CustomerAuth().as_dict())


def _chatbot_messages(*, height: int = 420) -> gr.Chatbot:
    """OpenAI-style dict history: Gradio 5 requires ``type='messages'``; Gradio 6+ uses messages by default."""
    try:
        major = int(gr.__version__.split(".", 1)[0])
    except (ValueError, IndexError):
        major = 5
    if major >= 6:
        return gr.Chatbot(height=height)
    return gr.Chatbot(height=height, type="messages")


def _auth_banner_markdown(auth: CustomerAuth) -> str:
    if auth.verified and auth.email:
        cid = auth.customer_id or "—"
        return f"Signed in · **{auth.email}** · `{cid}`"
    return ""


def _logout_auth() -> tuple[str, str]:
    fresh = CustomerAuth()
    return json.dumps(fresh.as_dict()), _auth_banner_markdown(fresh)


def _parse_auth_json(raw: str) -> dict[str, Any]:
    if not raw or not str(raw).strip():
        return {}
    try:
        out = json.loads(raw)
        return out if isinstance(out, dict) else {}
    except json.JSONDecodeError:
        return {}


async def _login(email: str, pin: str, previous_json: str) -> tuple[str, str]:
    settings = get_settings()
    prev = CustomerAuth.from_dict(_parse_auth_json(previous_json))
    auth = await verify_customer_pin_mcp(email or "", pin or "", settings)
    if not auth.verified:
        err = "Sign-in failed — check email and PIN."
        if prev.verified:
            return json.dumps(prev.as_dict()), f"{_auth_banner_markdown(prev)}\n\n{err}"
        return json.dumps(prev.as_dict()), err
    return json.dumps(auth.as_dict()), _auth_banner_markdown(auth)


def _message_content_to_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    return str(content)[:12000]


def _coerce_history_to_tuples(history: Any) -> list[list[str | None]]:
    """Collapse Gradio `messages` dicts into [user, assistant] pairs for the agent."""
    if not history:
        return []
    first = history[0]
    if isinstance(first, dict) and "role" in first:
        pairs: list[list[str | None]] = []
        pending_user: str | None = None
        for m in history:
            role = m.get("role")
            text = _message_content_to_text(m.get("content"))
            if role == "user":
                pending_user = text
            elif role == "assistant" and pending_user is not None:
                pairs.append([pending_user, text])
                pending_user = None
        return pairs
    return history  # type: ignore[return-value]


def _append_turn_for_gradio_message_format(
    history: Any, user_text: str, assistant_text: str
) -> list[dict[str, Any]]:
    """Gradio Chatbot `postprocess` expects OpenAI-style `messages` (role + content), not tuple pairs."""
    hist = list(history) if history else []
    if hist and isinstance(hist[0], dict) and "role" in hist[0]:
        return [
            *hist,
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": assistant_text},
        ]
    turns = _coerce_history_to_tuples(hist)
    out: list[dict[str, Any]] = []
    for u, a in turns:
        out.append({"role": "user", "content": str(u or "")})
        out.append({"role": "assistant", "content": str(a or "")})
    out.extend(
        [
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": assistant_text},
        ]
    )
    return out


async def _respond(message: str, history: Any, auth_json: str) -> tuple[str, Any]:
    if not message or not str(message).strip():
        return "", history
    hist = list(history) if history else []
    turns = _coerce_history_to_tuples(hist)
    auth = CustomerAuth.from_dict(_parse_auth_json(auth_json))
    try:
        settings = get_settings()
        svc = ChatService(settings)
        reply = await svc.run_turn(message.strip(), turns, auth=auth)
    except OpenRouterError as exc:
        logger.warning("OpenRouter: %s", exc)
        reply = str(exc)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Chat turn failed")
        reply = f"Something went wrong: {exc}"
    out = _append_turn_for_gradio_message_format(hist, message.strip(), reply)
    return "", out


def _submit_feedback(rating: str, comment: str) -> str:
    """Sync handler for inline Good / Bad feedback under the chat."""
    try:
        return record_user_feedback(rating or "Not specified", comment or "")
    except OSError as exc:
        logger.warning("Feedback file write failed: %s", exc)
        return (
            "Thanks — we still logged your feedback to the server log. "
            f"(Optional file write failed: {exc})"
        )


def _feedback_good(note: str) -> str:
    return _submit_feedback("Good", note)


def _feedback_bad(note: str) -> str:
    return _submit_feedback("Bad", note)


def build_ui() -> gr.Blocks:
    """Construct the Gradio app (used by `app.py` for Hugging Face Spaces `demo` binding)."""
    get_settings()

    # Reduce Gradio phone-home noise when supported (no-op on older Gradio).
    os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "0")

    with gr.Blocks(title="Meridian Electronics — Support") as demo:
        auth_state = gr.State(_AUTH_INITIAL_JSON)

        with gr.Tabs():
            with gr.Tab("Sign in"):
                auth_banner = gr.Markdown(_auth_banner_markdown(CustomerAuth()))
                login_email = gr.Textbox(
                    label="Email",
                    placeholder="you@example.com",
                    lines=1,
                    elem_id="meridian-login-email",
                )
                login_pin = gr.Textbox(
                    label="PIN",
                    placeholder="••••",
                    lines=1,
                    max_length=8,
                    elem_id="meridian-login-pin",
                )
                with gr.Row():
                    login_btn = gr.Button("Sign in", variant="primary")
                    logout_btn = gr.Button("Sign out", variant="secondary")

            with gr.Tab("Chat"):
                chatbot = _chatbot_messages(height=420)
                msg = gr.Textbox(
                    label="Message",
                    placeholder="e.g. List my orders",
                    lines=2,
                )
                with gr.Row():
                    submit = gr.Button("Send", variant="primary")
                    clear = gr.Button("Clear chat")

                gr.Markdown("**How was this assistant?** Quick tap helps us improve.")
                fb_note = gr.Textbox(
                    label="Optional note",
                    lines=1,
                    placeholder="Anything specific? (optional)",
                )
                with gr.Row():
                    fb_good = gr.Button("Good", variant="primary")
                    fb_bad = gr.Button("Bad", variant="stop")
                fb_status = gr.Markdown("")

        login_btn.click(_login, [login_email, login_pin, auth_state], [auth_state, auth_banner])
        logout_btn.click(_logout_auth, outputs=[auth_state, auth_banner])

        submit.click(_respond, [msg, chatbot, auth_state], [msg, chatbot])
        msg.submit(_respond, [msg, chatbot, auth_state], [msg, chatbot])

        def _clear() -> tuple[str, list]:
            return "", []

        clear.click(_clear, outputs=[msg, chatbot], queue=False)

        fb_good.click(_feedback_good, [fb_note], [fb_status], queue=False)
        fb_bad.click(_feedback_bad, [fb_note], [fb_status], queue=False)

    return demo


def main(demo: gr.Blocks | None = None) -> None:
    """Run the server. Pass a pre-built `demo` to avoid rebuilding (e.g. from root `app.py`)."""
    app = demo if demo is not None else build_ui()
    port = int(os.environ.get("PORT", "7860"))
    root = os.environ.get("GRADIO_ROOT_PATH", "").strip()
    on_hf_spaces = os.environ.get("SYSTEM") == "spaces"

    launch_kw: dict[str, Any] = {
        "server_name": "0.0.0.0",
        "server_port": port,
        "inbrowser": False,
        "share": False,
    }
    if root:
        launch_kw["root_path"] = root

    sig = inspect.signature(app.launch)
    if "show_api" in sig.parameters:
        launch_kw["show_api"] = False
    elif "footer_links" in sig.parameters:
        launch_kw["footer_links"] = []
    # Spaces: skip localhost reachability check without GRADIO_SHARE (avoids tunnel warning).
    if "_frontend" in sig.parameters and on_hf_spaces:
        launch_kw["_frontend"] = False
    if "ssr_mode" in sig.parameters:
        launch_kw["ssr_mode"] = False

    app.queue()
    app.launch(**launch_kw)


if __name__ == "__main__":
    main()
