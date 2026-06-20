"use client";
import { useEffect, useState } from "react";
import { Exposure, fetchExposures, fetchTrace, fetchTraces } from "@/lib/api";
import Sparkline from "./Sparkline";

type Trace = {
  id: string;
  model_name: string;
  status: string;
  duration_ms: number | null;
  user_input: string;
  final_output: string | null;
  created_at: number;
};

const SEV_DOT: Record<string, string> = {
  critical: "bg-red-400",
  high: "bg-orange-400",
  warning: "bg-amber-400",
  info: "bg-sky-400",
};

const KIND_BADGE: Record<string, string> = {
  node: "bg-slate-500/20 text-slate-300",
  model: "bg-violet-500/20 text-violet-300",
  tool: "bg-teal-500/20 text-teal-300",
};

export default function TracesPanel() {
  const [traces, setTraces] = useState<Trace[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<any>(null);
  const [exposures, setExposures] = useState<Exposure[]>([]);
  const [loading, setLoading] = useState(false);

  const loadList = async () => {
    const d = await fetchTraces(40);
    setTraces(d.traces || []);
  };

  useEffect(() => {
    loadList();
  }, []);

  async function open(id: string) {
    setSelected(id);
    setLoading(true);
    try {
      const [d, e] = await Promise.all([fetchTrace(id), fetchExposures(100, id)]);
      setDetail(d);
      setExposures(e.exposures || []);
    } finally {
      setLoading(false);
    }
  }

  if (selected && detail) {
    const trace = detail.trace || {};
    return (
      <div className="flex flex-col h-full gap-3 overflow-y-auto pr-1">
        <button
          onClick={() => {
            setSelected(null);
            setDetail(null);
            loadList();
          }}
          className="text-xs text-aurora-accent hover:underline self-start"
        >
          ← back to traces
        </button>

        <div className="rounded-lg border border-aurora-border bg-aurora-panel2 p-3">
          <div className="text-[10px] font-mono text-aurora-muted">{trace.id}</div>
          <div className="text-sm mt-1">{trace.user_input}</div>
          <div className="flex gap-3 mt-2 text-[11px] text-aurora-muted font-mono">
            <span>{trace.model_name}</span>
            <span className={trace.status === "ok" ? "text-emerald-400" : "text-red-400"}>
              {trace.status}
            </span>
            <span>{Math.round(trace.duration_ms || 0)}ms</span>
          </div>
        </div>

        {/* exposures for this trace */}
        {exposures.length > 0 && (
          <div className="rounded-lg border border-red-500/30 bg-red-500/5 p-2">
            <div className="text-[10px] uppercase tracking-wide text-red-300 mb-1">
              exposures in this trace ({exposures.length})
            </div>
            <div className="space-y-1">
              {exposures.map((e) => (
                <div key={e.id} className="flex items-center gap-2 text-[11px]">
                  <span className={`h-2 w-2 rounded-full ${SEV_DOT[e.severity]}`} />
                  <span className="font-mono">
                    {e.sink} · {e.location} · {e.provider} · {e.kind} · {e.masked}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* spans with per-token timing */}
        <div className="space-y-2">
          {loading && <div className="text-xs text-aurora-muted">loading…</div>}
          {(detail.spans || []).map((sp: any) => {
            const tokens = sp.tokens || [];
            const dts = tokens.map((t: any) => t.dt_ms || 0).slice(1); // skip first (setup)
            const summary = safeJson(sp.metadata);
            return (
              <div key={sp.id} className="rounded-lg border border-aurora-border bg-aurora-panel2 p-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className={`text-[10px] px-1.5 py-0.5 rounded ${KIND_BADGE[sp.kind] || ""}`}>
                      {sp.kind}
                    </span>
                    <span className="text-xs font-medium">{sp.name}</span>
                  </div>
                  <div className="text-[11px] font-mono text-aurora-muted">
                    {sp.token_count}t · {Math.round(sp.duration_ms || 0)}ms
                  </div>
                </div>
                {dts.length > 1 && (
                  <div className="mt-2">
                    <div className="text-[10px] text-aurora-muted mb-0.5">
                      per-token latency (ms)
                    </div>
                    <Sparkline data={dts} color="#7c5cff" width={300} height={36} />
                  </div>
                )}
                {sp.output && (
                  <div className="mt-2 text-[11px] text-aurora-muted line-clamp-3 whitespace-pre-wrap">
                    {stripJson(sp.output).slice(0, 240)}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full gap-2 overflow-hidden">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold">Traces</h2>
        <button onClick={loadList} className="text-[10px] text-aurora-accent hover:underline">
          refresh
        </button>
      </div>
      <div className="flex-1 overflow-y-auto space-y-1 pr-1">
        {traces.length === 0 && (
          <div className="text-xs text-aurora-muted italic">no traces yet</div>
        )}
        {traces.map((t) => (
          <button
            key={t.id}
            onClick={() => open(t.id)}
            className="w-full text-left rounded-md bg-aurora-panel2 border border-aurora-border px-2 py-1.5 hover:border-aurora-accent transition"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs truncate flex-1">{t.user_input || "(empty)"}</span>
              <span
                className={`ml-2 text-[10px] ${
                  t.status === "ok" ? "text-emerald-400" : "text-red-400"
                }`}
              >
                {t.status}
              </span>
            </div>
            <div className="text-[10px] font-mono text-aurora-muted mt-0.5">
              {t.model_name} · {Math.round(t.duration_ms || 0)}ms
            </div>
          </button>
        ))}
      </div>
    </div>
  );
}

function safeJson(s: any) {
  try {
    return typeof s === "string" ? JSON.parse(s) : s;
  } catch {
    return null;
  }
}

function stripJson(s: string) {
  try {
    const v = JSON.parse(s);
    return typeof v === "string" ? v : JSON.stringify(v);
  } catch {
    return s;
  }
}
