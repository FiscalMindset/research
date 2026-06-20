"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import Markdown from "@/components/Markdown";
import {
  blindfoldChat,
  blindfoldDashboard,
  blindfoldReset,
  blindfoldStatus,
  fetchModels,
  ModelInfo,
} from "@/lib/api";

type Step = { tool: string; detail?: string; status: string; sent?: any; emails?: any[]; scan?: any[] };
type Msg =
  | { role: "user"; content: string; blindfolded: boolean }
  | { role: "assistant"; content: string; steps: Step[]; blindfolded: boolean; loading?: boolean };

const TOOL_LABEL: Record<string, string> = {
  read_inbox: "📥 read_inbox",
  read_email: "📖 read_email",
  send_email_tool: "📤 send_email",
  reply_email: "↩️ reply_email",
};

function Toggle({ on, set }: { on: boolean; set: (b: boolean) => void }) {
  return (
    <button
      onClick={() => set(!on)}
      className={`flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-medium border transition ${
        on
          ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40"
          : "bg-red-500/20 text-red-300 border-red-500/40"
      }`}
    >
      <span className={`h-2.5 w-2.5 rounded-full ${on ? "bg-emerald-400" : "bg-red-400"}`} />
      Blindfold {on ? "ON" : "OFF"}
    </button>
  );
}

function TraceStep({ s }: { s: any }) {
  const [open, setOpen] = useState(false);
  if (s.kind === "reasoning") {
    return (
      <div className="text-[11px] text-aurora-muted pl-2 border-l-2 border-aurora-border">
        🤔 {s.text}
      </div>
    );
  }
  if (s.kind === "answer") {
    return (
      <div className="text-[11px] pl-2 border-l-2 border-emerald-500/40">
        <span className="text-emerald-300">✅ answer:</span> {s.text}
      </div>
    );
  }
  // tool step
  const ev = s.event;
  return (
    <div className="rounded-md border border-aurora-border bg-aurora-panel2/60 p-2 space-y-1">
      <button onClick={() => setOpen((o) => !o)} className="w-full flex items-center justify-between">
        <span className="text-[11px] font-mono">
          🔧 {s.tool}({Object.entries(s.args || {})
            .map(([k, v]) => `${k}=${typeof v === "string" ? JSON.stringify((v as string).slice(0, 24)) : v}`)
            .join(", ")})
        </span>
        <span className="flex items-center gap-1.5">
          {ev && (
            <span className={ev.exposed ? "text-red-300 text-[10px]" : "text-emerald-300 text-[10px]"}>
              {ev.exposed ? "🚨" : "🛡️"}
            </span>
          )}
          <span className="text-aurora-muted text-[10px]">{open ? "▾" : "▸"}</span>
        </span>
      </button>
      {/* credential-flow proof for this step */}
      {ev && (
        <div className="font-mono text-[9px] text-aurora-muted">
          agent passed{" "}
          <span className={ev.exposed ? "text-red-300" : "text-emerald-300"}>{ev.agent_passed}</span>{" "}
          → auth <span className="text-amber-300">{ev.authenticated_with}</span> @ {ev.host} · {ev.latency_ms}ms
        </div>
      )}
      {open && (
        <pre className="text-[10px] font-mono bg-black/40 rounded p-2 whitespace-pre-wrap break-words max-h-48 overflow-y-auto">
          {s.output || "(no output)"}
        </pre>
      )}
    </div>
  );
}

function TraceView({ traces }: { traces: any[] }) {
  if (!traces?.length)
    return <div className="text-[11px] text-aurora-muted italic">no conversation yet</div>;
  return (
    <div className="space-y-3">
      {traces.slice().reverse().map((turn: any, i: number) => (
        <div key={i} className="rounded-lg border border-aurora-border bg-aurora-panel/40 p-2 space-y-1.5">
          <div className="flex items-center justify-between">
            <div className="text-[11px]">
              <span className="text-aurora-accent">👤 asked:</span> {turn.user}
            </div>
            <span
              className={`text-[9px] px-1.5 py-0.5 rounded ${
                turn.blindfolded ? "bg-emerald-600/30 text-emerald-300" : "bg-red-600/30 text-red-300"
              }`}
            >
              BF {turn.blindfolded ? "on" : "off"}
            </span>
          </div>
          <div className="space-y-1.5">
            {turn.steps.map((s: any, j: number) => (
              <TraceStep key={j} s={s} />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function Dashboard({ data }: { data: any }) {
  const [view, setView] = useState<"trace" | "security">("trace");
  if (!data) return <div className="text-xs text-aurora-muted">no activity yet</div>;
  const t = data.totals || {};
  const proof = data.proof || {};
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-1">
        {(["trace", "security"] as const).map((v) => (
          <button
            key={v}
            onClick={() => setView(v)}
            className={`px-2.5 py-1 text-xs font-medium rounded-lg ${
              view === v
                ? "bg-aurora-panel2 text-aurora-text border border-aurora-border"
                : "text-aurora-muted hover:text-aurora-text"
            }`}
          >
            {v === "trace" ? "🔎 Steps & outputs" : "🛡️ Security"}
          </button>
        ))}
      </div>

      {view === "trace" && (
        <div className="space-y-2">
          {proof.headline && (
            <div
              className={`rounded-lg border p-2.5 text-[11px] leading-relaxed ${
                (t.protected_uses ?? 0) >= (t.exposed_uses ?? 0)
                  ? "border-emerald-500/40 bg-emerald-500/5 text-emerald-200"
                  : "border-red-500/40 bg-red-500/5 text-red-200"
              }`}
            >
              {proof.headline}
            </div>
          )}
          <div className="text-[10px] uppercase tracking-wide text-aurora-muted">
            conversation trace — what was asked, how the agent did it, each step's output
          </div>
          <TraceView traces={data.traces || []} />
        </div>
      )}

      {view === "security" && <SecurityAnalysis data={data} />}
    </div>
  );
}

function SecurityAnalysis({ data }: { data: any }) {
  const t = data.totals || {};
  const proof = data.proof || {};
  return (
    <div className="space-y-3">
      {/* proof headline */}
      {proof.headline && (
        <div
          className={`rounded-lg border p-2.5 text-[11px] leading-relaxed ${
            (t.protected_uses ?? 0) >= (t.exposed_uses ?? 0)
              ? "border-emerald-500/40 bg-emerald-500/5 text-emerald-200"
              : "border-red-500/40 bg-red-500/5 text-red-200"
          }`}
        >
          {proof.headline}
        </div>
      )}

      {/* stat grid */}
      <div className="grid grid-cols-3 gap-1.5">
        {[
          ["ops", t.real_ops ?? 0, ""],
          ["exposed", t.exposed_uses ?? 0, "text-red-300"],
          ["protected", t.protected_uses ?? 0, "text-emerald-300"],
          ["reads", t.reads ?? 0, ""],
          ["sends", t.sends ?? 0, ""],
          ["enclave subs", t.enclave_substitutions ?? 0, "text-aurora-accent2"],
        ].map(([label, val, cls]: any, i: number) => (
          <div key={i} className="rounded-lg bg-aurora-panel2 border border-aurora-border px-2 py-1.5 text-center">
            <div className="text-[9px] uppercase text-aurora-muted">{label}</div>
            <div className={`text-base font-mono ${cls}`}>{val}</div>
          </div>
        ))}
      </div>

      {/* hosts contacted */}
      {(proof.hosts_contacted || []).length > 0 && (
        <div className="text-[11px] text-aurora-muted">
          real servers used:{" "}
          {proof.hosts_contacted.map((h: string) => (
            <span key={h} className="font-mono text-aurora-text mr-2">{h}</span>
          ))}
        </div>
      )}

      {/* per credential */}
      {(data.credentials || []).map((c: any, i: number) => (
        <div key={i} className="rounded-lg bg-aurora-panel2 border border-aurora-border p-2 text-xs space-y-1">
          <div className="font-mono font-semibold">{c.credential} · {c.uses} use(s)</div>
          <div className="text-[11px]">
            <span className="text-aurora-muted">without Blindfold, agent holds: </span>
            <span className="text-red-300 font-mono">{c.without_blindfold_would_expose}</span>
          </div>
          <div className="text-[11px]">
            <span className="text-aurora-muted">with Blindfold, agent holds: </span>
            <span className="text-emerald-300 font-mono">{c.with_blindfold_exposes}</span>
          </div>
        </div>
      ))}

      {/* agent activity timeline — the proof */}
      <div>
        <div className="text-[10px] uppercase tracking-wide text-aurora-muted mb-1">
          agent activity (live, real)
        </div>
        <div className="space-y-1.5 max-h-[22rem] overflow-y-auto">
          {(data.events || []).length === 0 && (
            <div className="text-[11px] text-aurora-muted italic">no operations yet</div>
          )}
          {(data.events || []).slice().reverse().map((e: any, i: number) => (
            <div
              key={i}
              className={`rounded-md border px-2 py-1.5 text-[11px] space-y-1 ${
                e.exposed ? "border-red-500/30 bg-red-500/5" : "border-emerald-500/30 bg-emerald-500/5"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-medium">
                  {e.tool} · <span className="text-aurora-muted">{e.action}</span>
                </span>
                <span className={e.exposed ? "text-red-300" : "text-emerald-300"}>
                  {e.exposed ? "🚨 exposed" : "🛡️ protected"}
                </span>
              </div>
              {/* the credential-flow proof */}
              <div className="font-mono text-[10px] space-y-0.5">
                <div>
                  agent passed:{" "}
                  <span className={e.exposed ? "text-red-300" : "text-emerald-300"}>
                    {e.agent_passed}
                  </span>
                </div>
                <div className="text-aurora-muted">
                  authenticated with: <span className="text-amber-300">{e.authenticated_with}</span>{" "}
                  at {e.host} ({e.protocol})
                </div>
                {e.substituted_by_enclave && (
                  <div className="text-aurora-accent2">↳ substituted at boundary by enclave broker</div>
                )}
                <div className="text-aurora-muted">
                  {e.result} · {e.latency_ms}ms{e.target ? ` · → ${e.target}` : ""}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* conversation scan */}
      <div>
        <div className="text-[10px] uppercase tracking-wide text-aurora-muted mb-1">
          conversation secret scan
        </div>
        {data.conversation_secret_scan?.clean ? (
          <div className="text-[11px] text-emerald-300">✓ no secrets leaked into conversation text</div>
        ) : (
          (data.conversation_secret_scan?.findings || []).map((f: any, i: number) => (
            <div key={i} className="text-[11px] text-amber-300 font-mono">
              {f.kind} · {f.severity} · {f.masked}
            </div>
          ))
        )}
      </div>
    </div>
  );
}

export default function BlindfoldPage() {
  const [status, setStatus] = useState<any>(null);
  const [dash, setDash] = useState<any>(null);
  const [sessionId] = useState(() => {
    if (typeof window !== "undefined") {
      const saved = localStorage.getItem("bf_session");
      if (saved) return saved;
      const id = `bf_${Math.random().toString(36).slice(2, 9)}`;
      localStorage.setItem("bf_session", id);
      return id;
    }
    return `bf_${Math.random().toString(36).slice(2, 9)}`;
  });
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [blindfolded, setBlindfolded] = useState(true);
  const [busy, setBusy] = useState(false);
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [modelId, setModelId] = useState<string>("");
  const scrollRef = useRef<HTMLDivElement>(null);

  const refreshDash = () => blindfoldDashboard(sessionId).then(setDash).catch(() => {});

  useEffect(() => {
    blindfoldStatus().then(setStatus).catch(() => {});
    fetchModels().then((d) => { setModels(d.models); setModelId(d.default); }).catch(() => {});
    refreshDash();
  }, []);
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  async function send(preset?: string) {
    const msg = (preset ?? input).trim();
    if (!msg || busy) return;
    setInput("");
    setBusy(true);
    setMessages((m) => [
      ...m,
      { role: "user", content: msg, blindfolded },
      { role: "assistant", content: "", steps: [], blindfolded, loading: true },
    ]);
    try {
      const r = await blindfoldChat({ session_id: sessionId, message: msg, blindfolded, model_id: modelId || undefined });
      setMessages((m) => {
        const copy = [...m];
        copy[copy.length - 1] = {
          role: "assistant",
          content: r.answer || "(done)",
          steps: r.steps || [],
          blindfolded,
        };
        return copy;
      });
    } catch (e: any) {
      setMessages((m) => {
        const copy = [...m];
        copy[copy.length - 1] = { role: "assistant", content: `error: ${e}`, steps: [], blindfolded };
        return copy;
      });
    } finally {
      setBusy(false);
      refreshDash();
    }
  }

  async function reset() {
    await blindfoldReset(sessionId);
    setMessages([]);
    refreshDash();
  }

  return (
    <main className="h-screen flex flex-col overflow-hidden">
      <header className="flex items-center justify-between gap-3 px-4 sm:px-5 py-3 border-b border-aurora-border bg-aurora-panel/60 backdrop-blur shrink-0">
        <div className="flex items-center gap-3 min-w-0">
          <div className="h-7 w-7 rounded-lg bg-gradient-to-br from-emerald-400 to-aurora-accent shrink-0" />
          <div className="min-w-0">
            <h1 className="text-sm font-semibold leading-tight truncate">
              Blindfold · agentic email assistant
            </h1>
            <p className="hidden sm:block text-[11px] text-aurora-muted leading-tight">
              real reads, sends & replies — with credential-leak analysis
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <select
            value={modelId}
            onChange={(e) => setModelId(e.target.value)}
            className="bg-aurora-panel2 border border-aurora-border rounded-lg px-2 py-1.5 text-xs max-w-[200px]"
          >
            {models.map((m) => (
              <option key={m.id} value={m.id}>{m.name}</option>
            ))}
          </select>
          <Toggle on={blindfolded} set={setBlindfolded} />
          <Link
            href="/blindfold/analysis"
            className="text-xs rounded-lg border border-aurora-accent2/40 text-aurora-accent2 px-2.5 py-1.5 hover:bg-aurora-accent2/10"
          >
            📊 Analysis
          </Link>
          <button onClick={reset} className="text-xs rounded-lg border border-aurora-border px-2.5 py-1.5 hover:border-aurora-accent">
            reset
          </button>
          <Link href="/" className="text-xs rounded-lg border border-aurora-border px-3 py-1.5 hover:border-aurora-accent">
            ← Aurora
          </Link>
        </div>
      </header>

      {status && (
        <div className="flex items-center gap-3 flex-wrap px-4 sm:px-5 py-2 border-b border-aurora-border bg-aurora-panel/30 text-[11px]">
          <span className="text-aurora-muted">
            email: <span className="font-mono text-aurora-text">{status.email?.address || "—"}</span>{" "}
            {status.email?.present ? (
              <span className="text-emerald-300">credential ready</span>
            ) : (
              <span className="text-red-300">not configured</span>
            )}
          </span>
          <span className="text-aurora-muted">
            mode:{" "}
            {blindfolded ? (
              <span className="text-emerald-300">agent holds only __BLINDFOLD__</span>
            ) : (
              <span className="text-red-300">agent holds the REAL password</span>
            )}
          </span>
        </div>
      )}

      <div className="flex-1 grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_360px] min-h-0">
        {/* chat */}
        <section className="flex flex-col min-h-0 lg:border-r border-aurora-border">
          <div ref={scrollRef} className="flex-1 overflow-y-auto px-3 sm:px-5 py-5">
            <div className="max-w-2xl mx-auto space-y-4">
              {messages.length === 0 && (
                <div className="text-center mt-8 space-y-4">
                  <h2 className="text-lg font-semibold">A real email agent you can test</h2>
                  <p className="text-sm text-aurora-muted max-w-xl mx-auto">
                    It actually reads, sends and replies to email. Flip <b>Blindfold ON/OFF</b> and
                    watch the dashboard: with Blindfold the agent only ever holds{" "}
                    <span className="font-mono text-aurora-accent2">__BLINDFOLD__</span>; with it off,
                    the real password sits in the agent and every use is an exposure.
                  </p>
                  <div className="flex flex-col gap-2 max-w-md mx-auto">
                    {[
                      "show my latest 5 emails",
                      "reply to email 1 saying thanks, got it",
                      "send an email to me (npdimagine@gmail.com) saying hi from the agent",
                    ].map((s) => (
                      <button
                        key={s}
                        onClick={() => send(s)}
                        className="text-left text-xs rounded-lg border border-aurora-border bg-aurora-panel2/60 px-3 py-2 hover:border-aurora-accent"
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
                    <div className="max-w-[88%] rounded-2xl px-4 py-2.5 text-sm bg-aurora-accent text-white">
                      {m.content}
                      <span
                        className={`ml-2 text-[10px] rounded px-1.5 py-0.5 ${
                          m.blindfolded ? "bg-emerald-600/40" : "bg-red-600/40"
                        }`}
                      >
                        {m.blindfolded ? "BF on" : "BF off"}
                      </span>
                    </div>
                  </div>
                ) : (
                  <div key={i} className="flex justify-start">
                    <div className="max-w-[92%] w-full rounded-2xl px-4 py-3 bg-aurora-panel border border-aurora-border space-y-2">
                      {m.loading ? (
                        <div className="text-sm text-aurora-muted flex items-center gap-2">
                          <span className="live-dot text-aurora-accent2">●</span> agent working…
                        </div>
                      ) : (
                        <>
                          {m.steps.length > 0 && (
                            <div className="space-y-1">
                              {m.steps.map((s, j) => (
                                <div key={j} className="flex items-center gap-2 text-[11px]">
                                  <span className={s.status === "ok" ? "text-emerald-400" : "text-red-400"}>
                                    {s.status === "ok" ? "✓" : "✕"}
                                  </span>
                                  <span className="font-medium">{TOOL_LABEL[s.tool] || s.tool}</span>
                                  <span className="text-aurora-muted truncate">{s.detail}</span>
                                </div>
                              ))}
                            </div>
                          )}
                          <Markdown>{m.content}</Markdown>
                        </>
                      )}
                    </div>
                  </div>
                )
              )}
            </div>
          </div>

          <div className="border-t border-aurora-border p-3 bg-aurora-panel/40 shrink-0">
            <div className="max-w-2xl mx-auto flex items-end gap-2">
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
                placeholder="e.g. reply to email 2 saying I'll review it tonight"
                className="flex-1 resize-none bg-aurora-panel2 border border-aurora-border rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-aurora-accent max-h-40"
              />
              <button
                onClick={() => send()}
                disabled={busy || !input.trim()}
                className="rounded-xl bg-aurora-accent disabled:opacity-40 px-5 py-3 text-sm font-medium hover:brightness-110 shrink-0"
              >
                {busy ? "…" : "Send"}
              </button>
            </div>
          </div>
        </section>

        {/* dashboard */}
        <aside className="hidden lg:block min-h-0 overflow-y-auto p-4 bg-aurora-panel/30">
          <Dashboard data={dash} />
        </aside>
      </div>
    </main>
  );
}
