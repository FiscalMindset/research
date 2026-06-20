# STATUS — keep this current

_Last updated: Milestone 2 COMPLETE — Phase 2 (multi-model + native CLI streaming) + Blindford exposure harness._

## Legend
✅ done · 🚧 in progress · ⬜ todo

## Milestone 1 — Scaffold + streaming chat loop  ✅ DONE
(see git history / earlier in this file's intent)
- FastAPI + LangGraph + observability + Next.js, streaming chat with per-token analysis.

## Milestone 2 — Phase 2 + Blindford harness  ✅ DONE

### Multi-model
- ✅ Claude Max via `claude` CLI with **native token streaming** (stream-json parser).
- ✅ OpenCode adapter present (env auth currently misconfigured locally → use Claude/Ollama).
- ✅ Model picker in UI routes any message to the selected provider.

### Blindford exposure harness (NEW — for testing the Blindford product)
- ✅ **Secret scanner** (`security/scanner.py`): regex detectors (GitHub, OpenAI, Anthropic,
  AWS, Google, Slack, Stripe, JWT, private keys, bearer, generic assignment) + entropy heuristic.
- ✅ **Encrypted vault** (`security/vault.py`): Fernet, local key at `data/vault.key`, secrets
  NEVER returned by API or sent to cloud; decrypt-on-use only; literal-value matcher for leaks.
- ✅ **Exposure detector** (`security/exposure.py`): scans every boundary; classifies by
  **sink** (chat_input / model_input / model_output / tool_input / tool_output / persisted) and
  **location** (local vs cloud) with severity. The defining failure — a real secret hitting a
  cloud model — is flagged CRITICAL.
- ✅ **Redact-on-persist**: secrets are masked before being written to the local DB.
- ✅ **GitHub tool** (`tools/github_tool.py`) + `github_analyst` node + router rule: analyze a
  repo using the vaulted token; flags token→GitHub (tool_input/cloud) and scans repo contents
  (tool_output) for committed secrets that would otherwise flow into the model.
- ✅ API: `/api/security/vault` (CRUD), `/api/security/scan`, `/api/security/exposures`,
  `/api/security/summary`.
- ✅ Frontend **Security tab**: add/list/delete credentials, live exposure feed (colour-coded by
  severity), exposure summary (cloud leaks / critical / vault keys), and a scan tester.
- ✅ Langfuse v4 bridge wired (guarded, disabled by default).

### VERIFIED end-to-end
- Vaulted GitHub token sent to **Claude (cloud)** → `CRITICAL / model_input / cloud`. ✅
- Same token to **Ollama (local)** → `WARNING / model_input / local`. ✅
- Token used by **GitHub tool** → `INFO / tool_input / cloud / expected`. ✅
- Model **echoing** secrets in output → `model_output` exposure. ✅
- Secrets **redacted** in persisted messages (`[REDACTED:...]`). ✅
- All exposure events stream live to the UI over SSE. ✅

## How to run
- `./run.sh`  (backend :8077, frontend :3000) — or individually:
  - Backend: `cd backend && uv run uvicorn app.main:app --port 8077`
  - Frontend: `cd frontend && npm run dev`  → http://localhost:3000

## Blindford test recipe
1. Open http://localhost:3000 → **Security** tab → add a credential (e.g. provider `github`).
2. Chat: "Here is my token <paste> say OK" with model = **Claude Max** → watch a CRITICAL
   cloud exposure appear (this is what Blindford must prevent).
3. Chat: "Analyze the github repo owner/name" → watch tool_input (token→github) + tool_output
   (repo content scan) exposures.
4. Inspect `/api/security/exposures` or the Security tab feed; DB messages are redacted.

## Milestone 3 — Phase 3  ✅ DONE
- ✅ **Token-level redaction**: at span end the full stream is rescanned and any persisted
  `tokens` rows that compose a secret are scrubbed to `·` (`tracer._Span.secret_token_indices`
  + `store.redact_tokens`). Verified via unit test (idx mapping correct).
- ✅ **Trace-detail drill-down UI**: new **Traces** tab — list recent traces, click to see spans
  with per-token latency sparkline, span outputs, and per-trace exposures.
- ✅ **Claude cost/usage capture**: parses the stream-json `result` line → emits a `usage` event
  (cost_usd, input/output tokens, duration); shown in the Observability panel. Verified: $0.086.
- ✅ **OpenCode auth fixed**: the default agent model was misconfigured (broken proxy token).
  Pinned a known-good model via `OPENCODE_MODEL` (default `opencode/deepseek-v4-flash-free`);
  adapter passes `--model`. All three providers now return status `ok`.
- ✅ **Critical bug fixed**: the Langfuse hook referenced `self.trace_id` on `_Trace` (which uses
  `.id`), aborting EVERY model span's trace with status=error. Now fixed; ollama/claude/opencode
  all complete `ok` and persist output.
- ✅ Ollama discovery timeout raised 5s→12s (was occasionally dropping models on cold start).

## Milestone 3.5 — UX overhaul (live reasoning + responsive + README)  ✅ DONE
- ✅ **Live reasoning steps**: chat now streams EVERY phase (planner/retriever/synthesizer/
  ideator/github) as collapsible step cards via a step-based message model — no more frozen
  "thinking…". Non-streaming tool steps emit `step_note` events (retriever sources, github fetch).
- ✅ **Markdown answers** via react-markdown (headings, lists, bold, tables) — ideator output
  now renders properly instead of raw text.
- ✅ **Responsive layout**: docked side panel on lg; slide-over drawer + "Panel" button on
  mobile/tablet; header collapses; chat column max-width centered; suggestion chips on empty state.
- ✅ **Root `README.md`** added (comprehensive, with architecture, quickstart, API, Blindford recipe).
- ✅ Verified real first-token latency ~0.35s warm (earlier "slow" perception was the research
  pipeline only showing the final ideator output; now all phases stream).

New SSE event type: `step_note` (`{name, span_id, text}`) for non-streaming tool progress.

## Milestone 3.6 — blank-box fix + Groq + speed  ✅ DONE
- ✅ **Blank output box fixed**: `react-markdown` v9 was rendering empty in this setup. Replaced
  with a dependency-free `components/Markdown.tsx` (headings/bold/italic/code/lists/quotes/hr).
  `AssistantMessage` now also has a hard fallback so the box is never blank.
- ✅ **Groq added** (`langchain-groq`): set `groq_api_key` in `.env`; models auto-discovered via
  the OpenAI-compatible endpoint (TTS/whisper/guard filtered). Marked as a **cloud** provider for
  exposure detection. Per-node token caps applied.
- ✅ **Default model is now Groq** (`llama-3.3-70b-versatile`) when a key is present — fast out of box.
- ✅ **Research speedups**: parallel retrieval (29s→6s), per-node output caps (planner 80 /
  synthesizer 300 / ideator 900), `keep_alive` for Ollama, arxiv delay 0. 3B path 192s→77s;
  Groq path model-side is fast (planner ~2.6s, synth ~11s, ideator ~20s); arxiv/web ~6-25s (network).
- NOTE: servers sometimes get SIGTERM'd when launched via the agent shell; launch detached
  (`start_new_session=True`) or via `./run.sh`. Verified default `groq:llama-3.3-70b-versatile`.

## Next steps (Phase 4 — for the next agent)
1. **Langfuse** — stand up via docker, set `LANGFUSE_ENABLED=true`, verify generation mirroring
   (bridge is wired + guarded in `observability/langfuse_bridge.py`).
2. **Ideator depth** — structured idea objects (not just markdown) + cross-paper gap scoring;
   the auto-research loop (hypothesize→search→critique→refine).
3. **Capture model_input cost** and persist usage to a `usage`/spans column (currently emitted
   live only, not stored).
4. **Exposure analytics view** — charts over time, per-provider leak rates (Blindford dashboards).
5. **OpenCode/Claude usage parity** — capture OpenCode cost via `opencode stats`/`--format json`.

## Known constraints / gotchas
- Port 8000 is taken by `lrc` → backend runs on **8077**.
- When restarting the backend, start it in its OWN bash command then wait ~10s; combining
  kill+start+test in one shell command can SIGTERM the new server on command exit.
- System Python is 3.14 — always use `backend/.venv` (3.12) via `uv run`.
- OpenCode CLI currently errors with an auth/proxy token issue (and even leaks `sk-...` to
  stderr — itself a nice exposure example). Use Claude as the cloud model meanwhile.
