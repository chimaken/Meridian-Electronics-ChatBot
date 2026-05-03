---
title: Meridian Electronics — Support
emoji: 🛒
colorFrom: blue
colorTo: indigo
sdk: gradio
sdk_version: 6.9.0
app_file: app.py
python_version: 3.11.9
pinned: false
---

# Meridian Electronics — Customer Support Chatbot

Production-shaped prototype for the AI Engineer assessment: **Gradio** UI, **OpenRouter** (HTTP via `httpx` only), **MCP** tools against Meridian’s order backend ([repo](https://github.com/chimaken/Meridian-Electronics-ChatBot)).

**Manual product checks** (no auto eval runner): see `docs/product_validation.md`.

## Layout

| Layer | Path |
|-------|------|
| UI (Gradio only) | `src/meridian/ui/gradio_app.py` |
| Agent orchestration | `src/meridian/agent/` |
| LLM (OpenRouter, no SDK) | `src/meridian/llm/openrouter.py` |
| MCP client | `src/meridian/mcp/client.py` |
| Config | `src/meridian/config.py` |

Architecture overview: `docs/architecture.md`.

## MCP tools (inventory)

The server exposes product search/list, customer lookup, PIN verification, order list/detail, and `create_order`. Use `python scripts/list_mcp_tools.py --json` to refresh schemas from the live endpoint.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
# Always use editable install from this repo so `meridian` matches your source (not stale site-packages).
pip install -e .
copy .env.example .env
# set OPENROUTER_API_KEY and MCP_SERVER_URL
**Prefer:** `python app.py` from the repo root — `app.py` puts `src/` first on `sys.path` so you always get **this** UI (sign-in tab + chat), not an old `site-packages` install.

You can still use `meridian-chat` after `pip install -e .`, but if the UI looks wrong, use `python app.py`.
```

If you previously ran `pip install .` without `-e`, remove the old copy (`pip uninstall meridian-chatbot`) and reinstall with `pip install -e .` so code changes apply immediately.

**OpenRouter 429 / 504 / timeouts:** increase `OPENROUTER_TIMEOUT_S` in `.env` (default 180s), retry, or choose a faster `OPENROUTER_MODEL`. The UI maps provider errors to chat text so MCP sessions still close cleanly.

**Test customers (email + PIN)** for `verify_customer_pin`: see `docs/test_customers.md`.

**Authentication:** The UI has **Email**, **PIN**, and **Sign in** — it calls MCP `verify_customer_pin`, stores `customer_id` (parsed from tool output) in session state, and injects that into the LLM system prompt so orders and history use the signed-in customer. **Sign out** clears the session.

## Tests

```bash
pip install -e ".[dev]"
python -m pytest tests -q
```

If `pip install -e` fails on Windows script overwrite errors, run with `PYTHONPATH=src` from the repo root: `set PYTHONPATH=src` then `python -m pytest tests -q`.

## Deploy to Hugging Face Spaces

1. **Create a Space** (Gradio, blank or from this repo). Push this repository or connect GitHub.
2. **README frontmatter** — The YAML block at the top of this `README.md` sets `sdk: gradio`, `app_file: app.py`, and Python **3.11** (matches `requires-python` in `pyproject.toml`). Adjust `title` / colors if you like.
3. **Files** — Root `app.py` prepends `src/` to `sys.path` and defines a global `demo` for the Gradio SDK; `requirements.txt` lists runtime deps (same set as `pyproject.toml`).
4. **Secrets / variables** — In the Space **Settings → Repository secrets**, add at least:
   - `OPENROUTER_API_KEY`
   - `MCP_SERVER_URL`  
   Optional: `OPENROUTER_MODEL`, `OPENROUTER_TIMEOUT_S`, etc. (see `.env.example`). Do not commit real keys; the app reads configuration from the environment the same way as local `.env`.
5. **Hardware** — CPU basic tier is usually enough; raise tier if chat turns time out.
6. **Run** — Spaces set `PORT` automatically; `app.py` uses `main(demo)` so the UI is built once.
7. **Asyncio noise in logs** — Lines like `Exception ignored in: <function BaseEventLoop.__del__ ...> ValueError: Invalid file descriptor: -1` often appear when Gradio/uvicorn tears down temporary event loops in Docker/Linux. They are usually **benign** if the Space shows **Running** and the UI loads. They are unrelated to the older `get_api_info` / schema errors.

After deploy, run through `docs/product_validation.md` and use test customers from `docs/test_customers.md`.

### Push this folder to a new Space (Git)

1. [Create a Space](https://huggingface.co/new-space): **Gradio** SDK, name it (e.g. `meridian-support`), create.
2. In the Space **Settings → Repository secrets**, add `OPENROUTER_API_KEY` and `MCP_SERVER_URL` (same values as local `.env`), then **Save and rebuild** if the app already tried to start without them.
3. In this repo (with `main` branch and a commit), add the Space as `origin` and push (use a [HF access token](https://huggingface.co/settings/tokens) with **write** as the password when Git asks):

   ```bash
   git remote add origin https://huggingface.co/spaces/<YOUR_USER>/<YOUR_SPACE_NAME>
   git push -u origin main
   ```

4. Open the Space URL, wait for **Building** → **Running**, then test (Sign in, Chat, Good/Bad feedback). Use **Logs** for MCP/OpenRouter issues.

## OpenRouter

API: `POST {OPENROUTER_BASE_URL}/chat/completions` with `httpx` only. Pick a **cost-effective** model via `OPENROUTER_MODEL` (e.g. flash/mini class).

## Tooling script

```bash
python scripts/list_mcp_tools.py
python scripts/list_mcp_tools.py --json
```

## Screenshot

![Meridian Electronics Chatbot Interface](screenshots/app_preview.png)

*The Gradio interface featuring the integrated Sign-in tab (MCP PIN verification) and the active customer support chat session.*
