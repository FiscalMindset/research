# Roadmap — phased toward the full vision

## Phase 1 — Foundation (current)
- Backend skeleton, venv, config.
- Observability store + token analyzer + tracer.
- Ollama adapter, streaming chat over SSE.
- Minimal LangGraph (router → chat) so the loop works end-to-end.
- Next.js chat shell with live streaming.

## Phase 2 — Multi-model + full graph
- Claude CLI + OpenCode CLI adapters; per-message model selection in UI.
- Full research graph: planner → retriever (arxiv/web) → synthesizer → ideator.
- Tool layer (arxiv, web search, paper parsing).

## Phase 3 — Deep observability dashboard
- Token-level timeline (latency per token, tokens/sec, drift).
- Semantic analysis: topic, novelty, sentiment, hallucination-risk heuristics.
- Cost + latency comparison across models for the same prompt.
- Langfuse self-hosted wired and mirrored.

## Phase 4 — Auto-research / idea engine (the differentiator)
- Ingest a corpus of papers (user-provided or arxiv pulls).
- Cross-paper gap analysis → candidate ideas scored on novelty × feasibility × market.
- "Money/innovation" ranking with rationale and next experiments.
- Karpathy-style autonomous loop: hypothesize → search → critique → refine.

## Phase 5 — Control & polish
- Full run replay, branching, prompt editing mid-graph.
- Guardrails, retries, fallbacks across models.
- Export reports (PDF/MD) of research + ideas.
