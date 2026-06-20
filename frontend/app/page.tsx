"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import AssistantMessage, { AssistantTurn, Step } from "@/components/AssistantMessage";
import ModelPicker from "@/components/ModelPicker";
import ObservabilityPanel, {
  LiveMetrics,
  LiveToken,
  SpanView,
} from "@/components/ObservabilityPanel";
import SecurityPanel from "@/components/SecurityPanel";
import TracesPanel from "@/components/TracesPanel";
import { Exposure, fetchModels, fetchStats, ModelInfo, streamChat } from "@/lib/api";

type Msg = { role: "user"; content: string } | AssistantTurn;

const EMPTY_METRICS: LiveMetrics = {
  tps: 0, entropy: 0, vocab: 0, burstiness: 0, tpsSeries: [], entropySeries: [],
};

const SUGGESTIONS = [
  "What is a novel research idea to make money in on-device LLM inference?",
  "Analyze the github repo octocat/Hello-World",
  "Explain attention in transformers simply",
];

export default function Home() {
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [modelId, setModelId] = useState<string>("");
  const [sessionId] = useState(() => `s_${Math.random().toString(36).slice(2, 10)}`);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [stats, setStats] = useState<any>(null);

  // live observability
  const [traceId, setTraceId] = useState<string | null>(null);
  const [route, setRoute] = useState<string | null>(null);
  const [spans, setSpans] = useState<SpanView[]>([]);
  const [tokens, setTokens] = useState<LiveToken[]>([]);
  const [metrics, setMetrics] = useState<LiveMetrics>(EMPTY_METRICS);
  const [liveExposures, setLiveExposures] = useState<Exposure[]>([]);
  const [usage, setUsage] = useState<any>(null);
  const [tab, setTab] = useState<"observe" | "security" | "traces">("observe");
  const [newExposure, setNewExposure] = useState(0);
  const [panelOpen, setPanelOpen] = useState(false); // mobile drawer

  const spanNames = useRef<Record<string, string>>({});
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetchModels().then((d) => {
      setModels(d.models);
      setModelId(d.default);
    });
    refreshStats();
  }, []);

  const refreshStats = () => fetchStats().then(setStats).catch(() => {});

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  async function send(text?: string) {
    const msg = (text ?? input).trim();
    if (!msg || streaming) return;
    setInput("");
    setMessages((m) => [
      ...m,
      { role: "user", content: msg },
      { role: "assistant", steps: [], route: null, done: false },
    ]);

    setTraceId(null);
    setRoute(null);
    setSpans([]);
    setTokens([]);
    setMetrics(EMPTY_METRICS);
    setLiveExposures([]);
    setUsage(null);
    spanNames.current = {};
    setStreaming(true);

    try {
      await streamChat({ message: msg, session_id: sessionId, model_id: modelId }, handleEvent);
    } catch (e: any) {
      patchAssistant((a) => ({
        ...a,
        steps: [
          ...a.steps,
          { id: "err", name: "error", kind: "node", content: `[stream error: ${e?.message || e}]`, status: "error" },
        ],
      }));
    } finally {
      setStreaming(false);
      markDone();
      refreshStats();
    }
  }

  function patchAssistant(fn: (a: AssistantTurn) => AssistantTurn) {
    setMessages((m) => {
      const copy = [...m];
      const last = copy[copy.length - 1];
      if (last && last.role === "assistant") copy[copy.length - 1] = fn(last);
      return copy;
    });
  }

  function markDone() {
    patchAssistant((a) => ({
      ...a,
      done: true,
      steps: a.steps.map((s) => (s.status === "running" ? { ...s, status: "ok" } : s)),
    }));
  }

  function upsertStep(spanId: string, patch: Partial<Step>, base?: Partial<Step>) {
    patchAssistant((a) => {
      const idx = a.steps.findIndex((s) => s.id === spanId);
      if (idx === -1) {
        return {
          ...a,
          steps: [
            ...a.steps,
            {
              id: spanId,
              name: base?.name || "step",
              kind: base?.kind || "node",
              content: "",
              status: "running",
              ...base,
              ...patch,
            } as Step,
          ],
        };
      }
      const steps = [...a.steps];
      steps[idx] = { ...steps[idx], ...patch };
      return { ...a, steps };
    });
  }

  function handleEvent(ev: any) {
    switch (ev.event) {
      case "meta":
        setTraceId(ev.trace_id);
        break;
      case "span_start": {
        spanNames.current[ev.span_id] = ev.name;
        if (ev.name === "chat") setRoute("chat");
        if (ev.name === "planner") setRoute("research");
        if (ev.name === "github_fetch" || ev.name === "github_analyst") setRoute("github");
        upsertStep(ev.span_id, {}, { name: ev.name, kind: ev.kind, status: "running" });
        setSpans((s) => [
          ...s,
          { id: ev.span_id, name: ev.name, kind: ev.kind, model: ev.model, status: "running", tokenCount: 0 },
        ]);
        break;
      }
      case "token": {
        setMessages((m) => {
          const copy = [...m];
          const last = copy[copy.length - 1];
          if (last && last.role === "assistant") {
            const steps = [...last.steps];
            const idx = steps.findIndex((s) => s.id === ev.span_id);
            if (idx !== -1) {
              steps[idx] = { ...steps[idx], content: steps[idx].content + (ev.text || "") };
            } else {
              // defensive: token arrived before/without span_start — create the step now
              steps.push({
                id: ev.span_id,
                name: spanNames.current[ev.span_id] || "answer",
                kind: "model",
                content: ev.text || "",
                status: "running",
              });
            }
            copy[copy.length - 1] = { ...last, steps };
          }
          return copy;
        });
        setTokens((t) => {
          const next = [...t, { text: ev.text, token_type: ev.token_type, idx: ev.idx }];
          return next.length > 4000 ? next.slice(-4000) : next;
        });
        setMetrics((mx) => ({
          tps: ev.tokens_per_sec ?? mx.tps,
          entropy: ev.entropy ?? mx.entropy,
          vocab: ev.vocab_size ?? mx.vocab,
          burstiness: mx.burstiness,
          tpsSeries: [...mx.tpsSeries, ev.tokens_per_sec ?? 0].slice(-80),
          entropySeries: [...mx.entropySeries, ev.entropy ?? 0].slice(-80),
        }));
        setSpans((s) =>
          s.map((sp) => (sp.id === ev.span_id ? { ...sp, tokenCount: ev.idx ?? sp.tokenCount } : sp))
        );
        break;
      }
      case "step_note":
        upsertStep(ev.span_id, { note: ev.text }, { name: ev.name, kind: "tool", status: "running" });
        break;
      case "span_end":
        upsertStep(ev.span_id, { status: ev.status });
        setSpans((s) =>
          s.map((sp) =>
            sp.id === ev.span_id
              ? { ...sp, status: ev.status, summary: ev.summary, tokenCount: ev.summary?.count ?? sp.tokenCount }
              : sp
          )
        );
        if (ev.summary?.burstiness != null) {
          setMetrics((mx) => ({ ...mx, burstiness: ev.summary.burstiness }));
        }
        break;
      case "usage":
        setUsage(ev);
        break;
      case "exposure":
        setLiveExposures((x) => [
          {
            id: Date.now() + Math.random(),
            trace_id: ev.trace_id,
            sink: ev.sink,
            provider: ev.provider,
            location: ev.location,
            severity: ev.severity,
            kind: ev.kind,
            masked: ev.masked,
            context: ev.context,
            created_at: Date.now(),
          } as Exposure,
          ...x,
        ]);
        if (ev.severity === "critical" || ev.severity === "high") setNewExposure((n) => n + 1);
        break;
      case "trace_end":
        markDone();
        break;
    }
  }

  const sidePanel = (
    <div className="flex flex-col h-full bg-aurora-panel/30">
      <div className="flex items-center gap-1 px-3 pt-3">
        {(["observe", "security", "traces"] as const).map((t) => (
          <button
            key={t}
            onClick={() => {
              setTab(t);
              if (t === "security") setNewExposure(0);
            }}
            className={`px-3 py-1.5 text-xs font-medium rounded-t-lg flex items-center gap-1.5 ${
              tab === t
                ? "bg-aurora-panel text-aurora-text border-x border-t border-aurora-border"
                : "text-aurora-muted hover:text-aurora-text"
            }`}
          >
            {t === "observe" ? "Observability" : t === "security" ? "Security" : "Traces"}
            {t === "security" && newExposure > 0 && tab !== "security" && (
              <span className="h-4 min-w-4 px-1 rounded-full bg-red-500 text-white text-[10px] flex items-center justify-center live-dot">
                {newExposure}
              </span>
            )}
          </button>
        ))}
      </div>
      <div className="flex-1 min-h-0 p-4 border-t border-aurora-border">
        {tab === "observe" && (
          <ObservabilityPanel
            traceId={traceId}
            route={route}
            spans={spans}
            tokens={tokens}
            metrics={metrics}
            streaming={streaming}
            usage={usage}
          />
        )}
        {tab === "security" && <SecurityPanel liveExposures={liveExposures} />}
        {tab === "traces" && <TracesPanel />}
      </div>
    </div>
  );

  return (
    <main className="h-screen flex flex-col overflow-hidden">
      {/* Header */}
      <header className="flex items-center justify-between gap-3 px-4 sm:px-5 py-3 border-b border-aurora-border bg-aurora-panel/60 backdrop-blur shrink-0">
        <div className="flex items-center gap-3 min-w-0">
          <div className="h-7 w-7 rounded-lg bg-gradient-to-br from-aurora-accent to-aurora-accent2 shrink-0" />
          <div className="min-w-0">
            <h1 className="text-sm font-semibold leading-tight truncate">Aurora Research Engine</h1>
            <p className="hidden sm:block text-[11px] text-aurora-muted leading-tight">
              agentic · multi-model · fully observable
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 sm:gap-4">
          {stats && (
            <div className="hidden md:flex items-center gap-3 text-[11px] text-aurora-muted font-mono">
              <span>{stats.traces} traces</span>
              <span>{stats.tokens} tokens</span>
            </div>
          )}
          <Link
            href="/blindfold"
            className="rounded-lg border border-emerald-500/40 text-emerald-300 px-2.5 py-1.5 text-xs hover:bg-emerald-500/10 whitespace-nowrap"
          >
            🛡️ Blindfold
          </Link>
          <ModelPicker models={models} value={modelId} onChange={setModelId} />
          {/* panel toggle (mobile/tablet) */}
          <button
            onClick={() => setPanelOpen((o) => !o)}
            className="lg:hidden rounded-lg border border-aurora-border px-2.5 py-1.5 text-xs hover:border-aurora-accent relative"
          >
            Panel
            {newExposure > 0 && (
              <span className="absolute -top-1 -right-1 h-3.5 w-3.5 rounded-full bg-red-500 text-white text-[9px] flex items-center justify-center">
                {newExposure}
              </span>
            )}
          </button>
        </div>
      </header>

      {/* Body */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_420px] min-h-0">
        {/* Chat */}
        <section className="flex flex-col min-h-0 lg:border-r border-aurora-border">
          <div ref={scrollRef} className="flex-1 overflow-y-auto px-3 sm:px-5 py-6">
            <div className="max-w-3xl mx-auto space-y-5">
              {messages.length === 0 && (
                <div className="text-center mt-12 sm:mt-20 space-y-4">
                  <h2 className="text-lg font-semibold">Ask a research question</h2>
                  <p className="text-sm text-aurora-muted max-w-xl mx-auto">
                    Plain questions get a direct answer. Ask about{" "}
                    <span className="text-aurora-accent">ideas, papers, innovation, or money</span>{" "}
                    and Aurora runs a live pipeline: plan → search → synthesize → ideate. Mention a{" "}
                    <span className="text-aurora-accent2">github repo</span> to analyze it.
                  </p>
                  <div className="flex flex-col gap-2 max-w-md mx-auto pt-2">
                    {SUGGESTIONS.map((s) => (
                      <button
                        key={s}
                        onClick={() => send(s)}
                        className="text-left text-xs rounded-lg border border-aurora-border bg-aurora-panel2/60 px-3 py-2 hover:border-aurora-accent transition"
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((m, i) =>
                m.role === "user" ? (
                  <div key={i} className="flex justify-end">
                    <div className="max-w-[88%] rounded-2xl px-4 py-2.5 text-sm bg-aurora-accent text-white whitespace-pre-wrap leading-relaxed">
                      {m.content}
                    </div>
                  </div>
                ) : (
                  <div key={i} className="flex justify-start">
                    <div className="max-w-[92%] w-full rounded-2xl px-4 py-3 bg-aurora-panel border border-aurora-border">
                      <AssistantMessage turn={m} streaming={streaming && i === messages.length - 1} />
                    </div>
                  </div>
                )
              )}
            </div>
          </div>

          {/* Composer */}
          <div className="border-t border-aurora-border p-3 bg-aurora-panel/40 shrink-0">
            <div className="flex items-end gap-2 max-w-3xl mx-auto">
              <textarea
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    send();
                  }
                }}
                rows={1}
                placeholder="Ask anything…  (Shift+Enter for newline)"
                className="flex-1 resize-none bg-aurora-panel2 border border-aurora-border rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-aurora-accent max-h-40"
              />
              <button
                onClick={() => send()}
                disabled={streaming || !input.trim()}
                className="rounded-xl bg-aurora-accent disabled:opacity-40 px-5 py-3 text-sm font-medium hover:brightness-110 transition shrink-0"
              >
                {streaming ? "…" : "Send"}
              </button>
            </div>
          </div>
        </section>

        {/* Right sidebar (docked on lg) */}
        <aside className="hidden lg:flex flex-col min-h-0">{sidePanel}</aside>
      </div>

      {/* Mobile drawer */}
      {panelOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex">
          <div className="flex-1 bg-black/50" onClick={() => setPanelOpen(false)} />
          <div className="w-[88%] max-w-md h-full border-l border-aurora-border bg-aurora-bg shadow-2xl">
            <div className="flex justify-between items-center px-3 py-2 border-b border-aurora-border">
              <span className="text-xs font-medium text-aurora-muted">Panels</span>
              <button onClick={() => setPanelOpen(false)} className="text-aurora-muted text-sm px-2">
                ✕
              </button>
            </div>
            <div className="h-[calc(100%-37px)]">{sidePanel}</div>
          </div>
        </div>
      )}
    </main>
  );
}
