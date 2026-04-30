# Product validation (manual — not auto-scored)

There is **no** separate eval runner: no pass/fail on tool calls, no LLM-as-judge, and no Langfuse/LangSmith score in this repo. **Good behavior** is inferred when:

1. **System prompt is followed** — answers ground in MCP tool output; order-listing rules are respected (see `src/meridian/agent/prompts.py`); account-sensitive flows defer to sign-in when appropriate.
2. **Tool policy holds** — guests only see public tools; protected tools require a signed-in session with `customer_id`; `customer_id` is forced for `list_orders`, `create_order`, and `get_customer` when signed in (`src/meridian/agent/tool_policy.py`).
3. **You exercise real flows** — use test identities from `docs/test_customers.md`, sign in, list orders, ask product questions, and watch **logs/traces** for MCP + OpenRouter (HF Space **Logs** tab, or local terminal).
4. **User feedback** — under **Chat**, a short prompt, optional one-line note, and **Good** / **Bad** record sentiment. Submissions are logged at **INFO** on `meridian.feedback` (e.g. Hugging Face **Logs**). Set **`MERIDIAN_FEEDBACK_LOG`** to append JSON lines to a file if you want offline review.

## Suggested manual checklist

| Area | What to try | What “good” looks like |
|------|-------------|-------------------------|
| Guest | Search/browse products without signing in | Uses public tools only; no fabricated orders |
| Sign-in | Email + PIN from `test_customers.md` | Banner shows email + `customer_id`; failed PIN stays signed out |
| Orders | “List my orders” after sign-in | Calls MCP with **your** `customer_id`, not another customer’s |
| Policy | Ask for another user’s orders without switching account | Denied or redirected per policy, not guessed |
| Grounding | Ask what’s in stock / order status | Numbers and IDs trace back to tool results, not invented |

## Where to look when something looks wrong

- **UI**: Sign-in tab state vs Chat replies (session auth).
- **Logs**: MCP connection errors (DNS, timeouts), OpenRouter 429/504, tool failures.
- **Code**: `meridian_system_prompt`, `filter_openrouter_tools` / `prepare_tool_call`, `ChatService.run_turn`.

This checklist complements automated tests under `tests/` (policy and prompts), which do **not** call live OpenRouter or MCP.
