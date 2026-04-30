# Test customers (assessment / MCP fixtures)

Use these with `verify_customer_pin` (email + 4-digit PIN). Intended for demos and automated evaluation — not production secrets.

| Email | PIN |
|-------|-----|
| donaldgarcia@example.net | 7912 |
| michellejames@example.com | 1520 |
| laurahenderson@example.org | 1488 |
| spenceamanda@example.org | 2535 |
| glee@example.net | 4582 |
| williamsthomas@example.net | 4811 |
| justin78@example.net | 9279 |
| jason31@example.com | 1434 |
| samuel81@example.com | 4257 |
| williamleon@example.net | 9928 |

Example prompt: “Sign me in as michellejames@example.com” — the assistant should collect or use the PIN `1520` with `verify_customer_pin`.
