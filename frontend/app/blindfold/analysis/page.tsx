"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import Markdown from "@/components/Markdown";
import { blindfoldAnalyzeText, blindfoldDashboard, blindfoldSessions } from "@/lib/api";

function Badge({ exposed }: { exposed: boolean }) {
  return (
    <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${exposed ? "bg-red-500/20 text-red-300" : "bg-emerald-500/20 text-emerald-300"}`}>
      {exposed ? "EXPOSED" : "CLEAN"}
    </span>
  );
}

function Expandable({ label, children, defaultOpen }: { label: string; children: React.ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen ?? false);
  return (
    <div>
      <button onClick={() => setOpen((o) => !o)} className="flex items-center gap-1.5 text-[10px] text-aurora-accent hover:underline">
        <span>{open ? "▾" : "▸"}</span> {label}
      </button>
      {open && <div className="mt-1">{children}</div>}
    </div>
  );
}

function TurnFull({ turn, idx }: { turn: any; idx: number }) {
  const bf = turn.blindfolded;
  const steps = turn.steps || [];
  const calls = turn.model_calls || [];

  return (
    <div className={`rounded-xl border p-4 space-y-4 ${bf ? "border-emerald-500/30 bg-emerald-500/[0.02]" : "border-red-500/30 bg-red-500/[0.02]"}`}>
      {/* header */}
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-[10px] text-aurora-muted">turn {idx + 1}</div>
          <div className="text-sm font-medium mt-0.5">{turn.user}</div>
        </div>
        <span className={`text-[11px] font-bold px-2 py-0.5 rounded whitespace-nowrap ${bf ? "bg-emerald-600/30 text-emerald-300" : "bg-red-600/30 text-red-300"}`}>
          Blindfold {bf ? "ON" : "OFF"}
        </span>
      </div>

      {/* 1. USER INPUT */}
      <Section num={1} title="User input">
        <Pre>{turn.user}</Pre>
      </Section>

      {/* 2. MODEL REASONING + TOOL DECISIONS */}
      {calls.map((mc: any, ci: number) => (
        <Section key={ci} num={2 + ci} title={`Model call #${ci + 1} → ${mc.model_name || mc.model_id}`}>
          <div className="space-y-2">
            <div className="flex items-center flex-wrap gap-2 text-[11px]">
              <span className="font-mono text-aurora-text">{mc.model_name || mc.model_id}</span>
              <span className="text-aurora-muted">·</span>
              <span className="text-aurora-muted">{mc.prompt_chars} chars · {mc.prompt_messages} messages</span>
              {mc.prompt_tokens != null && <span className="text-aurora-muted">· {mc.prompt_tokens} prompt tok</span>}
              {mc.response_tokens != null && <span className="text-aurora-muted">· {mc.response_tokens} completion tok</span>}
              <span className="text-aurora-muted">·</span>
              <span className={mc.secret_in_prompt ? "text-red-300" : "text-emerald-300"}>
                {mc.secret_in_prompt ? "🚨 secret in prompt!" : "🛡️ no secret in prompt"}
              </span>
            </div>
            {/* what the model decided */}
            {mc.response_text && (
              <div>
                <Label>model reasoning / response</Label>
                <Pre>{mc.response_text}</Pre>
              </div>
            )}
            {mc.tool_calls_made?.length > 0 && (
              <div>
                <Label>tool calls decided by the model</Label>
                {mc.tool_calls_made.map((tc: any, ti: number) => (
                  <Pre key={ti}>
                    {tc.name}({JSON.stringify(tc.args)})
                  </Pre>
                ))}
              </div>
            )}
            <Expandable label="show full prompt sent to model">
              <pre className="text-[10px] font-mono bg-black/40 rounded p-2 whitespace-pre-wrap break-words max-h-60 overflow-y-auto">
                {mc.prompt_preview}
              </pre>
            </Expandable>
          </div>
        </Section>
      ))}

      {/* 3. TOOL EXECUTIONS (the real work — with full output) */}
      {steps.filter((s: any) => s.kind === "tool").map((s: any, si: number) => {
        const ev = s.event;
        return (
          <Section key={`t${si}`} num={2 + calls.length + si} title={`Tool: ${s.tool}(${JSON.stringify(s.args).slice(0, 60)})`}>
            <div className="space-y-2">
              <div className="flex items-center flex-wrap gap-2 text-[11px]">
                <span className={s.status === "ok" ? "text-emerald-300" : "text-red-300"}>
                  {s.status === "ok" ? "✓" : "✕"} {s.detail}
                </span>
              </div>
              {ev && (
                <div className="rounded-md bg-aurora-panel2/60 border border-aurora-border p-2 text-[10px] font-mono space-y-0.5">
                  <div>
                    credential: agent passed{" "}
                    <span className={ev.exposed ? "text-red-300" : "text-emerald-300"}>{ev.agent_passed}</span>
                    {" → "}auth with <span className="text-amber-300">{ev.authenticated_with}</span>
                    {" @ "}{ev.host} ({ev.protocol})
                  </div>
                  <div className="text-aurora-muted">
                    latency: {ev.latency_ms}ms · result: {ev.result}
                    {ev.substituted_by_enclave && <span className="text-aurora-accent2"> · substituted at boundary</span>}
                  </div>
                  <div className="text-aurora-muted">source: {ev.secret_source}</div>
                </div>
              )}
              <Expandable label="show full tool output" defaultOpen={true}>
                <pre className="text-[10px] font-mono bg-black/40 rounded p-2 whitespace-pre-wrap break-words max-h-48 overflow-y-auto">
                  {s.output || "(no output)"}
                </pre>
              </Expandable>
            </div>
          </Section>
        );
      })}

      {/* 4. FINAL ANSWER */}
      <Section num={99} title="Final answer to user">
        <div className="rounded-md bg-aurora-panel border border-aurora-border p-2">
          <Markdown>{turn.answer || "(no answer)"}</Markdown>
        </div>
      </Section>

      {/* 5. BOUNDARY SCAN — with highlighted exposed values */}
      <Section num={100} title="Security boundary scan — what leaked WHERE">
        <div className="space-y-2">
          {(turn.boundaries || []).map((b: any, i: number) => (
            <div key={i} className={`rounded-lg border p-2 text-[11px] ${b.exposed ? "border-red-500/40 bg-red-500/5" : "border-emerald-500/30 bg-emerald-500/5"}`}>
              <div className="flex items-center justify-between mb-1">
                <span className="font-medium">{b.boundary}</span>
                <Badge exposed={b.exposed} />
              </div>
              <div className="text-[10px] text-aurora-muted">{b.note}</div>
              {/* show each highlighted finding with context */}
              {(b.highlights || []).length > 0 && (
                <div className="mt-1.5 space-y-1">
                  {b.highlights.map((h: any, hi: number) => (
                    <div key={hi} className="rounded-md bg-black/40 p-2 font-mono text-[10px]">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-red-400 font-bold">{h.kind}</span>
                        <span className="text-aurora-muted">{h.severity}</span>
                      </div>
                      <div className="whitespace-pre-wrap break-words">
                        <span className="text-aurora-muted">{h.before}</span>
                        <span className="bg-red-500/30 text-red-200 px-0.5 rounded font-bold">
                          {h.matched_preview}
                        </span>
                        <span className="text-aurora-muted">{h.after}</span>
                      </div>
                      {h.context && (
                        <div className="text-[9px] text-aurora-muted mt-1 border-t border-aurora-border/30 pt-1">
                          full context: {h.context}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </Section>

      {/* metadata */}
      <div className="flex items-center flex-wrap gap-3 text-[10px] text-aurora-muted border-t border-aurora-border/50 pt-2">
        <span>secret_source: <span className="font-mono text-aurora-text">{turn.secret_source}</span></span>
        <span>model: <span className="font-mono text-aurora-text">{calls[0]?.model_name || calls[0]?.model_id || "?"}</span></span>
        <span>calls: {calls.length}</span>
        <span>tools: {steps.filter((s: any) => s.kind === "tool").length}</span>
        <span>ts: {new Date((turn.ts || 0) * 1000).toLocaleTimeString()}</span>
      </div>
    </div>
  );
}

function Section({ num, title, children }: { num: number; title: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="text-[10px] uppercase tracking-wide text-aurora-muted mb-1">
        {num < 90 && <span className="text-aurora-accent mr-1">#{num}</span>}
        {title}
      </div>
      {children}
    </div>
  );
}

function Label({ children }: { children: React.ReactNode }) {
  return <div className="text-[10px] text-aurora-muted mb-0.5">{children}</div>;
}

function Pre({ children }: { children: React.ReactNode }) {
  return (
    <pre className="text-[11px] font-mono bg-black/30 rounded-md px-2.5 py-1.5 whitespace-pre-wrap break-words">
      {children}
    </pre>
  );
}

function PasteScanner() {
  const [text, setText] = useState("");
  const [label, setLabel] = useState("");
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const scan = async () => {
    if (!text.trim()) return;
    setBusy(true);
    try { setResult(await blindfoldAnalyzeText(text, label || undefined)); }
    finally { setBusy(false); }
  };
  return (
    <div className="rounded-xl border border-aurora-border bg-aurora-panel/40 p-4 space-y-3">
      <div>
        <h3 className="text-sm font-semibold">Paste any text to scan for secrets</h3>
        <p className="text-[11px] text-aurora-muted">
          Paste coding agent logs, curl output, JWT tokens, API responses — anything you want
          to check. The same scanner that protects the Blindfold agent will highlight every
          secret it finds with full context.
        </p>
      </div>
      <input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="label (optional)"
        className="w-full bg-aurora-panel2 border border-aurora-border rounded-lg px-3 py-1.5 text-xs" />
      <textarea value={text} onChange={(e) => setText(e.target.value)} rows={6}
        placeholder='e.g. {"access_token":"eyJhbG...","token_type":"bearer"}'
        className="w-full bg-aurora-panel2 border border-aurora-border rounded-lg px-3 py-2 text-xs font-mono resize-y" />
      <button onClick={scan} disabled={busy || !text.trim()}
        className="rounded-lg bg-aurora-accent disabled:opacity-40 px-4 py-2 text-xs font-medium hover:brightness-110">
        {busy ? "scanning…" : "Scan for secrets"}
      </button>
      {result && (
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <Badge exposed={!result.clean} />
            <span className="text-xs text-aurora-muted">{result.findings_count} finding(s) in {result.chars} chars</span>
          </div>
          {result.highlights?.map((h: any, i: number) => (
            <div key={i} className="rounded-md bg-black/40 border border-red-500/30 p-2 font-mono text-[10px]">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-red-400 font-bold">{h.kind}</span>
                <span className="text-aurora-muted">{h.severity}</span>
                <span className="text-aurora-muted">chars {h.start}–{h.end}</span>
              </div>
              <div className="whitespace-pre-wrap break-words">
                <span className="text-aurora-muted">{h.before}</span>
                <span className="bg-red-500/30 text-red-200 px-0.5 rounded font-bold">{h.matched_preview}</span>
                <span className="text-aurora-muted">{h.after}</span>
              </div>
            </div>
          ))}
          {result.clean && <div className="text-emerald-300 text-xs">No secrets found — this text is clean.</div>}
        </div>
      )}
    </div>
  );
}

export default function AnalysisPage() {
  const [sessions, setSessions] = useState<any[]>([]);
  const [sid, setSid] = useState<string>("");
  const [data, setData] = useState<any>(null);
  const [viewMode, setViewMode] = useState<"all" | "sidebyside">("all");

  useEffect(() => {
    blindfoldSessions().then((d) => {
      const list = d.sessions || [];
      setSessions(list);
      const saved = typeof window !== "undefined" ? localStorage.getItem("bf_session") : null;
      const pick = (saved && list.find((s: any) => s.session_id === saved) && saved) ||
        (list[list.length - 1]?.session_id ?? "");
      setSid(pick);
    });
  }, []);

  useEffect(() => {
    if (sid) blindfoldDashboard(sid).then(setData);
  }, [sid]);

  const refresh = () => { if (sid) blindfoldDashboard(sid).then(setData); };
  const traces = data?.traces || [];
  const t = data?.totals || {};

  return (
    <main className="h-screen flex flex-col overflow-hidden">
      <header className="flex items-center justify-between gap-3 px-4 sm:px-5 py-3 border-b border-aurora-border bg-aurora-panel/60 backdrop-blur shrink-0">
        <div className="min-w-0">
          <h1 className="text-sm font-semibold leading-tight">Blindfold · full agent trace analysis</h1>
          <p className="hidden sm:block text-[11px] text-aurora-muted">
            every step: user ask → model reasoning → tool call → tool output → answer → boundary scan
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex bg-aurora-panel2 rounded-lg border border-aurora-border overflow-hidden">
            {(["all", "sidebyside"] as const).map((m) => (
              <button key={m} onClick={() => setViewMode(m)}
                className={`px-2.5 py-1 text-[10px] ${viewMode === m ? "bg-aurora-accent/20 text-aurora-text" : "text-aurora-muted"}`}>
                {m === "all" ? "timeline" : "with vs without"}
              </button>
            ))}
          </div>
          <button onClick={refresh} className="text-[10px] text-aurora-accent hover:underline">refresh</button>
          <select value={sid} onChange={(e) => setSid(e.target.value)}
            className="bg-aurora-panel2 border border-aurora-border rounded-lg px-2 py-1.5 text-xs max-w-[180px]">
            {sessions.length === 0 && <option>no sessions</option>}
            {sessions.map((s) => (
              <option key={s.session_id} value={s.session_id}>
                {s.session_id.slice(0, 12)} ({s.turns}t · {s.exposed_uses}🚨/{s.protected_uses}🛡️)
              </option>
            ))}
          </select>
          <Link href="/blindfold" className="text-xs rounded-lg border border-aurora-border px-3 py-1.5 hover:border-aurora-accent">
            ← Chat
          </Link>
        </div>
      </header>

      <div className="flex-1 overflow-y-auto px-3 sm:px-5 py-5">
        <div className="max-w-5xl mx-auto space-y-4">
          {/* stats */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
            {[
              ["operations", t.real_ops ?? 0, ""],
              ["exposed", t.exposed_uses ?? 0, "text-red-300"],
              ["protected", t.protected_uses ?? 0, "text-emerald-300"],
              ["enclave subs", t.enclave_substitutions ?? 0, "text-aurora-accent2"],
            ].map(([l, v, c]: any, i: number) => (
              <div key={i} className="rounded-lg bg-aurora-panel2 border border-aurora-border px-3 py-2 text-center">
                <div className="text-[9px] uppercase text-aurora-muted">{l}</div>
                <div className={`text-xl font-mono ${c}`}>{v}</div>
              </div>
            ))}
          </div>

          {traces.length === 0 && (
            <div className="text-center text-sm text-aurora-muted mt-10">
              No turns. Chat first (with BF on and off), then come back.
            </div>
          )}

          {viewMode === "all" && traces.map((turn: any, i: number) => (
            <TurnFull key={i} turn={turn} idx={i} />
          ))}

          {viewMode === "sidebyside" && traces.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="space-y-3">
                <h2 className="text-sm font-semibold text-red-300">Without Blindfold</h2>
                {traces.filter((t: any) => !t.blindfolded).length === 0 && (
                  <div className="text-xs text-aurora-muted italic">no BF-off turns</div>
                )}
                {traces.filter((t: any) => !t.blindfolded).map((turn: any, i: number) => (
                  <TurnFull key={i} turn={turn} idx={i} />
                ))}
              </div>
              <div className="space-y-3">
                <h2 className="text-sm font-semibold text-emerald-300">With Blindfold</h2>
                {traces.filter((t: any) => t.blindfolded).length === 0 && (
                  <div className="text-xs text-aurora-muted italic">no BF-on turns</div>
                )}
                {traces.filter((t: any) => t.blindfolded).map((turn: any, i: number) => (
                  <TurnFull key={i} turn={turn} idx={i} />
                ))}
              </div>
            </div>
          )}
          {/* paste scanner */}
          <PasteScanner />
        </div>
      </div>
    </main>
  );
}
