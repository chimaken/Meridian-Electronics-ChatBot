# Architecture

Meridian customer support chatbot: LLM + MCP (Streamable HTTP), no direct database access from the app.

## Product validation

There is no separate automated “eval runner” in-repo. For how we judge good LM/product behavior manually (grounding, tool policy, test flows), see `product_validation.md`.

## Minimal stack (prototype — HF / Render)

```mermaid
flowchart TB
  U[User] --> UI[Chat UI]
  UI --> AG[Agent — cost‑tier LLM]
  AG --> LLM[LLM API]
  AG --> MCP_C[MCP client]
  MCP_C <-->|HTTP| MCP_S[MCP server]
```

## Request path (one turn)

```mermaid
sequenceDiagram
  participant U as User
  participant UI as UI
  participant AG as Agent
  participant LLM as LLM
  participant MC as MCP client
  participant S as MCP server
  U->>UI: message
  UI->>AG: turn
  AG->>LLM: plan / tools
  LLM-->>AG: tool calls
  AG->>MC: call_tool
  MC->>S: Streamable HTTP
  S-->>MC: result
  MC-->>AG: data
  AG->>LLM: answer
  LLM-->>AG: text
  AG-->>UI: reply
  UI-->>U: response
```

## AWS (scalable path)

Same app; infra via Terraform + Git. CI builds images (tag = git SHA), deploys to ECS or App Runner; secrets in AWS; logs/metrics in CloudWatch; LLM/MCP still external.

```mermaid
flowchart LR
  Git[Git repo] --> CI[CI/CD]
  CI --> AWS[ECR + runtime + state S3]
  App[Container] --> LLM[LLM API]
  App --> MCP_URL[MCP server URL]
```

