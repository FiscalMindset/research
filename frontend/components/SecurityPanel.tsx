"use client";
import { useEffect, useState } from "react";
import {
  addVault,
  deleteVault,
  Exposure,
  fetchExposures,
  fetchSecuritySummary,
  fetchVault,
  scanText,
  VaultItem,
} from "@/lib/api";

const SEV_STYLE: Record<string, string> = {
  critical: "bg-red-500/20 text-red-300 border-red-500/40",
  high: "bg-orange-500/20 text-orange-300 border-orange-500/40",
  warning: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  info: "bg-sky-500/20 text-sky-300 border-sky-500/40",
};

const PROVIDERS = ["github", "openai", "anthropic", "aws", "gitlab", "huggingface", "custom"];

export default function SecurityPanel({ liveExposures }: { liveExposures: Exposure[] }) {
  const [items, setItems] = useState<VaultItem[]>([]);
  const [exposures, setExposures] = useState<Exposure[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [name, setName] = useState("");
  const [provider, setProvider] = useState("github");
  const [secret, setSecret] = useState("");
  const [scanInput, setScanInput] = useState("");
  const [scanResult, setScanResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const refresh = async () => {
    const [v, e, s] = await Promise.all([fetchVault(), fetchExposures(60), fetchSecuritySummary()]);
    setItems(v.items || []);
    setExposures(e.exposures || []);
    setSummary(s);
  };

  useEffect(() => {
    refresh();
  }, []);

  // merge live exposures (from active stream) ahead of fetched ones
  const merged = [
    ...liveExposures.map((x, i) => ({ ...x, id: -1 - i })),
    ...exposures,
  ].slice(0, 80);

  async function onAdd() {
    if (!name.trim() || !secret.trim()) return;
    setBusy(true);
    try {
      await addVault({ name, provider, secret });
      setName("");
      setSecret("");
      await refresh();
    } finally {
      setBusy(false);
    }
  }

  async function onScan() {
    if (!scanInput.trim()) return;
    setScanResult(await scanText(scanInput));
  }

  return (
    <div className="flex flex-col h-full gap-3 overflow-y-auto pr-1">
      <h2 className="text-sm font-semibold">Security · Blindford harness</h2>

      {/* Summary */}
      {summary && (
        <div className="grid grid-cols-3 gap-2">
          <div className="rounded-lg bg-aurora-panel2 border border-aurora-border px-2 py-1.5 text-center">
            <div className="text-[10px] uppercase text-aurora-muted">cloud leaks</div>
            <div className="text-lg font-mono text-red-300">
              {summary.exposures?.by_location?.cloud ?? 0}
            </div>
          </div>
          <div className="rounded-lg bg-aurora-panel2 border border-aurora-border px-2 py-1.5 text-center">
            <div className="text-[10px] uppercase text-aurora-muted">critical</div>
            <div className="text-lg font-mono text-red-300">
              {summary.exposures?.by_severity?.critical ?? 0}
            </div>
          </div>
          <div className="rounded-lg bg-aurora-panel2 border border-aurora-border px-2 py-1.5 text-center">
            <div className="text-[10px] uppercase text-aurora-muted">vault keys</div>
            <div className="text-lg font-mono text-aurora-accent2">{summary.vault_count ?? 0}</div>
          </div>
        </div>
      )}

      {/* Add credential */}
      <div className="rounded-lg border border-aurora-border bg-aurora-panel2 p-3 space-y-2">
        <div className="text-xs font-medium text-aurora-text">Add credential (encrypted locally)</div>
        <div className="flex gap-2">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="name (e.g. my-gh)"
            className="flex-1 bg-aurora-bg border border-aurora-border rounded-md px-2 py-1.5 text-xs focus:outline-none focus:border-aurora-accent"
          />
          <select
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            className="bg-aurora-bg border border-aurora-border rounded-md px-2 py-1.5 text-xs"
          >
            {PROVIDERS.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
        </div>
        <input
          value={secret}
          onChange={(e) => setSecret(e.target.value)}
          placeholder="paste token / API key…"
          type="password"
          className="w-full bg-aurora-bg border border-aurora-border rounded-md px-2 py-1.5 text-xs font-mono focus:outline-none focus:border-aurora-accent"
        />
        <button
          onClick={onAdd}
          disabled={busy}
          className="w-full rounded-md bg-aurora-accent disabled:opacity-40 py-1.5 text-xs font-medium hover:brightness-110"
        >
          Encrypt & store (never sent to cloud)
        </button>
      </div>

      {/* Vault list */}
      <div>
        <div className="text-[10px] uppercase tracking-wide text-aurora-muted mb-1">
          vault ({items.length})
        </div>
        <div className="space-y-1">
          {items.length === 0 && (
            <div className="text-xs text-aurora-muted italic">no credentials stored</div>
          )}
          {items.map((it) => (
            <div
              key={it.id}
              className="flex items-center justify-between rounded-md bg-aurora-panel2 border border-aurora-border px-2 py-1.5"
            >
              <div className="min-w-0">
                <div className="text-xs font-medium truncate">
                  {it.name} <span className="text-aurora-muted">· {it.provider}</span>
                </div>
                <div className="text-[10px] font-mono text-aurora-muted">{it.masked}</div>
              </div>
              <button
                onClick={() => deleteVault(it.id).then(refresh)}
                className="text-xs text-red-400 hover:text-red-300 px-1"
              >
                ✕
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Exposures */}
      <div className="flex-1 min-h-0 flex flex-col">
        <div className="flex items-center justify-between mb-1">
          <div className="text-[10px] uppercase tracking-wide text-aurora-muted">
            exposure events ({merged.length})
          </div>
          <button onClick={refresh} className="text-[10px] text-aurora-accent hover:underline">
            refresh
          </button>
        </div>
        <div className="space-y-1 overflow-y-auto">
          {merged.length === 0 && (
            <div className="text-xs text-aurora-muted italic">
              no exposures yet — send a message containing a key, or analyze a repo.
            </div>
          )}
          {merged.map((e) => (
            <div
              key={e.id}
              className={`rounded-md border px-2 py-1.5 text-xs ${SEV_STYLE[e.severity] || SEV_STYLE.info}`}
            >
              <div className="flex items-center justify-between">
                <span className="font-semibold uppercase text-[10px]">{e.severity}</span>
                <span className="font-mono text-[10px] opacity-80">
                  {e.location} · {e.provider}
                </span>
              </div>
              <div className="font-mono text-[11px] mt-0.5">
                {e.sink} → {e.kind} · {e.masked}
              </div>
              {e.context && (
                <div className="text-[10px] opacity-70 mt-0.5 truncate">{e.context}</div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Scan tester */}
      <div className="rounded-lg border border-aurora-border bg-aurora-panel2 p-2 space-y-2">
        <div className="text-[10px] uppercase tracking-wide text-aurora-muted">scan tester</div>
        <textarea
          value={scanInput}
          onChange={(e) => setScanInput(e.target.value)}
          rows={2}
          placeholder="paste text to scan for secrets…"
          className="w-full bg-aurora-bg border border-aurora-border rounded-md px-2 py-1.5 text-xs font-mono resize-none"
        />
        <button onClick={onScan} className="w-full rounded-md bg-aurora-panel border border-aurora-border py-1 text-xs hover:border-aurora-accent">
          Scan
        </button>
        {scanResult && (
          <div className="text-[11px] font-mono">
            {scanResult.clean ? (
              <span className="text-emerald-400">✓ clean — no secrets detected</span>
            ) : (
              <div className="space-y-0.5">
                {scanResult.findings.map((f: any, i: number) => (
                  <div key={i} className="text-amber-300">
                    {f.kind} ({f.severity}) · {f.masked}
                  </div>
                ))}
                {scanResult.managed_matches?.map((m: any, i: number) => (
                  <div key={`m${i}`} className="text-red-300">
                    managed: {m.name} · {m.masked}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
