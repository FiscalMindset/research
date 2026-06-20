# Blindfold integration in Aurora

How the **Blindfold** key-protection solution (Terminal 3 TDX enclave) is wired into the
Aurora Research Engine as a **live, real test harness** — and exactly what is real vs. an
honest analog.

> Blindfold's claim: *your agent can't leak the API key it never had.* The real key is sealed
> in a TDX enclave; the agent only ever sends the sentinel `__BLINDFOLD__`, and the real value
> is substituted at the boundary. Aurora is the rig that **proves** this on real work.

---

## Where it lives

```
research/
├── backend/app/
│   ├── api/blindfold.py        # endpoints: /status /compare /chat /dashboard /reset
│   ├── blindfold_agent.py      # the agentic email assistant + EnclaveBroker + trace capture
│   ├── tools/email_tool.py     # real IMAP read + real SMTP send/reply
│   ├── security/scanner.py     # secret detection (xai_key, groq_key, generic, …)
│   └── config.py               # blindfold_proxy_url, blindfold_env_path, smtp_email/password
└── frontend/app/blindfold/page.tsx   # the agentic chatbot + live analysis dashboard
```

Config (`backend/.env` / `app/config.py`):
- `blindfold_proxy_url = http://127.0.0.1:8787` — your live Blindfold proxy.
- `blindfold_env_path = /Volumes/algsoch/terminal 3/.env` — reads the protected key (`GROK_API_KEY`) for the HTTP demo.
- `smtp_email`, `smtp_password` — the email credential the agent actually uses.
- `blindfold_sentinel = __BLINDFOLD__`.

---

## Two integrations

### 1. HTTP key-exposure compare (`/api/blindfold/compare`, `/status`)

Talks to your **real** Blindfold proxy (`mock:false`, TDX testnet). For a prompt it shows,
side by side, what leaves the agent:

| | Without Blindfold | With Blindfold |
|---|---|---|
| outbound `Authorization` | `Bearer xai-…` (real key) | `Bearer __BLINDFOLD__` |
| Aurora scanner verdict | 🚨 `xai_key` on the wire | 🛡️ clean |

It also **pings the live proxy** (`/x/v1/chat/completions` with the sentinel) so it's a real
round-trip, and reports the proxy mode + the enclave-forward status.

**Real:** proxy is live in TDX/real mode; enclave holds `grok_api_key` (84 bytes) and substitutes
the sentinel inside TDX (verified).
**Known gap (honest):** the enclave→API `http::call` returns `500 / t is not iterable` (a T3
host-WIT gap), and the xAI key is out of credit — so the proxy can't return a model answer yet.
The model answer in the UI therefore comes from a working Aurora model; the **security
comparison** (what's on the wire) is the part that is 100% real.

### 2. Agentic email assistant (`/api/blindfold/chat`, `/dashboard`) — the main demo

A **real tool-calling agent** (Groq `llama-3.3-70b` for reliable tool calls) that operates a
real Gmail account:

- `read_inbox(n)` / `read_email(index)` — real **IMAP** (`imap.gmail.com`).
- `send_email(to, subject, body)` / `reply_email(index, body)` — real **SMTP** (`smtp.gmail.com`).

It is conversational (session memory), so "reply to email 1" works after a read. Every turn,
Aurora captures a **full step-by-step trace** (user ask → tool calls → each step's output →
final answer) and a **credential-flow proof** per operation.

#### The security boundary (how with/without differ)

```
WITHOUT Blindfold:
  runtime  ──(holds REAL password)──>  imaplib/smtplib.login(real_pw)  ->  Gmail
            the agent process HAS the key — leakable

WITH Blindfold:
  runtime  ──(holds only __BLINDFOLD__)──>  EnclaveBroker.imap/smtp(__BLINDFOLD__)
                                              broker substitutes real_pw at the boundary  ->  Gmail
            the agent process NEVER has the key
```

- In **without** mode, `EmailAgentRuntime` is built *with* the real password; tools call
  `imaplib`/`smtplib` directly. The key sits in the agent — every use is recorded `exposed`.
- In **with** mode, the runtime is built *without* the real password; tools call the
  `EnclaveBroker` passing only `__BLINDFOLD__`. The broker (which holds the sealed value)
  performs the login. The runtime never holds the key — every use is `protected / substituted`.

The LLM **never** receives the password: it only emits tool calls like
`send_email(to, subject, body)`; the credential is injected by the runtime/broker, never in the
model context. (Tool args are also redaction-scanned before storage.)

---

## What the dashboard shows (per turn, live)

`GET /api/blindfold/dashboard?session_id=…` returns:

- **Proof headline** — e.g. *"3 real operations ran while the agent held only `__BLINDFOLD__`;
  the real key authenticated at imap.gmail.com — substituted at the boundary, never in the agent."*
- **Conversation trace** (the "Steps & outputs" tab): for every turn —
  `👤 asked` → `🔧 tool(args)` → credential-flow proof → **the actual step output** (expandable)
  → `✅ answer`.
- **Security tab**: stat grid (ops / exposed / protected / enclave-substitutions / reads / sends /
  avg latency), real hosts contacted, per-credential rollup
  (`without holds: upvu…swwy` vs `with holds: __BLINDFOLD__`), the credential-use timeline, and a
  conversation secret-scan.

Each credential event records the real proof fields:
`agent_passed`, `authenticated_with`, `host`, `protocol`, `substituted_by_enclave`, `exposed`,
`latency_ms`, `result`.

---

## What is real vs. analog (no hand-waving)

| Piece | Status |
|---|---|
| HTTP proxy is live, TDX/real mode | ✅ real (your proxy) |
| Enclave holds the sealed key, substitutes the sentinel in TDX | ✅ real (verified) |
| Enclave→API HTTP forwarding | 🚧 T3 host-WIT gap (`500`) — proxy can't return a model answer yet |
| Email reads/sends/replies | ✅ real Gmail IMAP/SMTP, real messages |
| Credential masked, latencies, hosts, timestamps | ✅ real |
| **IMAP/SMTP "with Blindfold" path** | 🟡 **enclave broker analog** — Blindfold's proxy is HTTP-only; IMAP/SMTP aren't HTTP, so a local broker mirrors the exact same principle (real key sealed in the broker, agent holds only the sentinel, substitution at the boundary). The security property — agent never holds the key — is demonstrated faithfully. |

Nothing is mocked in the email demo: the agent really logs in and really sends mail. The only
*analog* is that, for non-HTTP protocols, the substitution boundary is a local broker rather than
the TDX HTTP proxy (which doesn't speak IMAP/SMTP).

---

## Run / test

```bash
# 1. Blindfold proxy (real mode, with the sealed secret name)
cd "/Volumes/algsoch/terminal 3"
npm run blindfold -- proxy --secret grok_api_key      # :8787

# 2. Aurora backend + frontend
cd /Volumes/algsoch/research && ./run.sh               # backend :8077, frontend :3000

# 3. Open the demo
open http://localhost:3000/blindfold
```

In the UI:
1. Flip **Blindfold ON**, ask "show my latest 5 emails" → dashboard "Steps & outputs" shows the
   tool, the output, and `agent passed __BLINDFOLD__` (green / protected).
2. Flip **Blindfold OFF**, ask again → the same row turns red: `agent passed upvu…swwy` (exposed).
3. Ask it to **send** or **reply** — real mail goes out, still protected when BF is on.

---

## Integration status (per INTEGRATION-AURORA.md)

Aurora side (this repo) is wired to the doc's design:

- **A1 — `EnclaveBroker` is now a thin HTTP client.** It no longer takes plaintext in
  `__init__`; it fetches the secret just-in-time via `POST {blindfold_proxy_url}/internal/release/<name>`,
  uses it for one IMAP/SMTP call, then drops it. Each credential event records `secret_source`
  (`t3-enclave-contract` / `t3-control-read` / `blindfold-*` / `local-fallback`) so the dashboard
  shows which backend served it. A `local_fallback` keeps the demo working until Blindfold ships
  the release route; when it falls back, that is shown plainly (`secret_source: local-fallback`).
- **A3 — side-by-side endpoint** constructs `EnclaveBroker(secret_name="smtp_password",
  local_fallback=...)` for the WITH path.
- **Blindfold side (B1/B2 — `release_to_tenant` + `/internal/release/*`) is NOT done here.**
  It belongs in the Blindfold repo and is implemented separately. Until it exists,
  `/internal/release/...` returns 404 and Aurora uses the labeled fallback. The moment Blindfold
  ships the route, Aurora switches to it automatically (no Aurora change needed) and `secret_source`
  flips to a `t3-*` value.

### Real model/prompt tracking + the analysis page

- Every LLM call now captures the **exact prompt sent to the model** (`model_calls`: provider,
  char count, `secret_in_prompt`, redacted preview) — like OpenAI/Gemini tracing. This proves the
  password never enters the model context (it is never a tool arg or in context).
- Per turn, four **boundaries** are scanned: *model context · tool credential · tool output · chat
  answer*. Each is marked `EXPOSED`/`CLEAN` from the real scanner.
- **`/blindfold/analysis`** (new page) shows, with vs without, per boundary, what shows and what
  does not — fully data-driven (no hardcoding). Verified:
  - WITH: every boundary CLEAN, `secret_in_prompt=false`.
  - WITHOUT: `tool credential = EXPOSED` (agent passed the real password); model context still clean.

## Next step to make it end-to-end real for HTTP too

Close the T3 `http::call` gap (host-WIT signature / egress allowlist) so the proxy can return the
provider response from inside the enclave; then the `/compare` path's *answer* also comes through
Blindfold, not just the *exposure proof*. For email, an HTTP email API (e.g. Gmail REST) routed
through the real proxy would replace the IMAP/SMTP broker analog with the genuine TDX path.
