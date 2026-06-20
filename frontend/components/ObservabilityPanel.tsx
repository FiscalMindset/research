"use client";
import Sparkline from "./Sparkline";

export type SpanView = {
  id: string;
  name: string;
  kind: string;
  model?: string;
  status: string;
  tokenCount: number;
  summary?: any;
};

export type LiveToken = { text: string; token_type?: string; idx?: number };

export type LiveMetrics = {
  tps: number;
  entropy: number;
  vocab: number;
  burstiness: number;
  tpsSeries: number[];
  entropySeries: number[];
};

const TOKEN_COLOR: Record<string, string> = {
  word: "text-aurora-text",
  punct: "text-aurora-muted",
  number: "text-amber-300",
  code: "text-sky-300",
  mixed: "text-violet-300",
  space: "text-aurora-text",
};

const KIND_BADGE: Record<string, string> = {
  node: "bg-slate-500/20 text-slate-300",
  model: "bg-violet-500/20 text-violet-300",
  tool: "bg-teal-500/20 text-teal-300",
};

function Stat({ label, value, suffix }: { label: string; value: string | number; suffix?: string }) {
  return (
    <div className="rounded-lg bg-aurora-panel2 border border-aurora-border px-3 py-2">
      <div className="text-[10px] uppercase tracking-wide text-aurora-muted">{label}</div>
      <div className="text-lg font-mono tabular-nums">
        {value}
        {suffix && <span className="text-xs text-aurora-muted ml-0.5">{suffix}</span>}
      </div>
    </div>
  );
}

export default function ObservabilityPanel({
  traceId,
  route,
  spans,
  tokens,
  metrics,
  streaming,
  usage,
}: {
  traceId: string | null;
  route: string | null;
  spans: SpanView[];
  tokens: LiveToken[];
  metrics: LiveMetrics;
  streaming: boolean;
  usage?: any;
}) {
  return (
    <div className="flex flex-col h-full gap-3 overflow-hidden">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold tracking-wide text-aurora-text">
          Observability
        </h2>
        <div className="flex items-center gap-2 text-xs text-aurora-muted">
          {streaming && <span className="live-dot text-emerald-400">● live</span>}
          {route && (
            <span className="rounded bg-aurora-accent/20 text-aurora-accent px-2 py-0.5 capitalize">
              {route}
            </span>
          )}
        </div>
      </div>

      {/* Live metrics */}
      <div className="grid grid-cols-2 gap-2">
        <Stat label="tokens/sec" value={metrics.tps.toFixed(1)} />
        <Stat label="entropy" value={metrics.entropy.toFixed(2)} suffix="bits" />
        <Stat label="vocab" value={metrics.vocab} />
        <Stat label="burstiness" value={metrics.burstiness.toFixed(2)} />
      </div>

      <div className="rounded-lg bg-aurora-panel2 border border-aurora-border p-2">
        <div className="text-[10px] uppercase tracking-wide text-aurora-muted mb-1">
          throughput (tokens/sec)
        </div>
        <Sparkline data={metrics.tpsSeries} color="#2dd4bf" width={260} height={40} />
      </div>

      {usage && (
        <div className="rounded-lg bg-aurora-panel2 border border-aurora-border px-3 py-2 flex items-center justify-between text-xs">
          <span className="text-aurora-muted uppercase text-[10px] tracking-wide">
            {usage.provider} cost
          </span>
          <span className="font-mono">
            {usage.cost_usd != null ? `$${Number(usage.cost_usd).toFixed(4)}` : "—"}
            <span className="text-aurora-muted ml-2">
              {usage.input_tokens ?? "?"}in / {usage.output_tokens ?? "?"}out
            </span>
          </span>
        </div>
      )}

      {/* Phase / span pipeline */}
      <div className="flex-shrink-0">
        <div className="text-[10px] uppercase tracking-wide text-aurora-muted mb-1">pipeline</div>
        <div className="flex flex-col gap-1 max-h-40 overflow-y-auto pr-1">
          {spans.length === 0 && (
            <div className="text-xs text-aurora-muted italic">no active spans</div>
          )}
          {spans.map((s) => (
            <div
              key={s.id}
              className="flex items-center justify-between rounded-md bg-aurora-panel2 border border-aurora-border px-2 py-1.5"
            >
              <div className="flex items-center gap-2 min-w-0">
                <span className={`text-[10px] px-1.5 py-0.5 rounded ${KIND_BADGE[s.kind] || ""}`}>
                  {s.kind}
                </span>
                <span className="text-xs font-medium truncate">{s.name}</span>
              </div>
              <div className="flex items-center gap-2 text-xs text-aurora-muted">
                <span className="font-mono">{s.tokenCount}t</span>
                <span
                  className={
                    s.status === "ok"
                      ? "text-emerald-400"
                      : s.status === "error"
                      ? "text-red-400"
                      : "text-amber-400 live-dot"
                  }
                >
                  {s.status === "running" ? "●" : s.status === "ok" ? "✓" : "✕"}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Token feed */}
      <div className="flex-1 min-h-0 flex flex-col">
        <div className="text-[10px] uppercase tracking-wide text-aurora-muted mb-1">
          token stream ({tokens.length})
        </div>
        <div className="flex-1 overflow-y-auto rounded-lg bg-black/30 border border-aurora-border p-2 font-mono text-xs leading-relaxed">
          {tokens.length === 0 ? (
            <span className="text-aurora-muted italic">tokens appear here as they generate…</span>
          ) : (
            tokens.map((t, i) => (
              <span
                key={i}
                title={t.token_type}
                className={`token-in ${TOKEN_COLOR[t.token_type || "word"] || "text-aurora-text"} hover:bg-aurora-accent/20 rounded`}
              >
                {t.text}
              </span>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
