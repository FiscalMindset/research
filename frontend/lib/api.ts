// API + SSE client for the Aurora backend (proxied via next.config rewrites).

export type ModelInfo = {
  id: string;
  provider: string;
  name: string;
  transport: string;
  available: boolean;
};

export type TokenEvent = {
  type: string;
  trace_id: string;
  span_id: string;
  text?: string;
  idx?: number;
  dt_ms?: number;
  elapsed_ms?: number;
  token_type?: string;
  tokens_per_sec?: number;
  entropy?: number;
  vocab_size?: number;
  repeat?: boolean;
  name?: string;
  kind?: string;
  model?: string;
  status?: string;
  summary?: any;
  message?: string;
};

export async function fetchModels(): Promise<{ default: string; models: ModelInfo[] }> {
  const r = await fetch("/api/models");
  return r.json();
}

export async function fetchTraces(limit = 30) {
  const r = await fetch(`/api/observability/traces?limit=${limit}`);
  return r.json();
}

export async function fetchTrace(traceId: string) {
  const r = await fetch(`/api/observability/traces/${traceId}`);
  return r.json();
}

export async function fetchStats() {
  const r = await fetch("/api/observability/stats");
  return r.json();
}

// ---------------- security / vault ----------------
export type VaultItem = {
  id: string;
  name: string;
  provider: string;
  masked: string;
  fingerprint: string;
  created_at: number;
};

export type Exposure = {
  id: number;
  trace_id: string;
  sink: string;
  provider: string;
  location: string;
  severity: string;
  kind: string;
  masked: string;
  context: string;
  created_at: number;
};

export async function fetchVault(): Promise<{ items: VaultItem[] }> {
  return (await fetch("/api/security/vault")).json();
}

export async function addVault(body: { name: string; provider: string; secret: string }) {
  return (
    await fetch("/api/security/vault", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    })
  ).json();
}

export async function deleteVault(id: string) {
  return (await fetch(`/api/security/vault/${id}`, { method: "DELETE" })).json();
}

export async function fetchExposures(
  limit = 100,
  traceId?: string,
): Promise<{ exposures: Exposure[] }> {
  const q = traceId ? `?limit=${limit}&trace_id=${traceId}` : `?limit=${limit}`;
  return (await fetch(`/api/security/exposures${q}`)).json();
}

export async function fetchSecuritySummary() {
  return (await fetch("/api/security/summary")).json();
}

export async function scanText(text: string) {
  return (
    await fetch("/api/security/scan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    })
  ).json();
}

// ---------------- blindfold comparison ----------------
// These call the backend DIRECTLY (not via the Next proxy) because the agent runs can
// exceed the dev-proxy's 30s timeout. CORS for localhost:3000 is allowed by the backend.
const BLINDFOLD_BACKEND =
  process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8077";

export async function blindfoldStatus() {
  return (await fetch(`${BLINDFOLD_BACKEND}/api/blindfold/status`)).json();
}

export async function blindfoldCompare(body: {
  message: string;
  model_id?: string;
  inject?: boolean;
}) {
  return (
    await fetch(`${BLINDFOLD_BACKEND}/api/blindfold/compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    })
  ).json();
}

export async function blindfoldChat(body: {
  session_id: string;
  message: string;
  blindfolded: boolean;
  model_id?: string;
}) {
  return (
    await fetch(`${BLINDFOLD_BACKEND}/api/blindfold/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    })
  ).json();
}

export async function blindfoldDashboard(sessionId: string) {
  return (
    await fetch(`${BLINDFOLD_BACKEND}/api/blindfold/dashboard?session_id=${sessionId}`)
  ).json();
}

export async function blindfoldSessions() {
  return (await fetch(`${BLINDFOLD_BACKEND}/api/blindfold/sessions`)).json();
}

export async function blindfoldAnalyzeText(text: string, label?: string) {
  return (
    await fetch(`${BLINDFOLD_BACKEND}/api/blindfold/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, label: label || "pasted text" }),
    })
  ).json();
}

export async function blindfoldReset(sessionId: string) {
  return (
    await fetch(`${BLINDFOLD_BACKEND}/api/blindfold/reset`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId, message: "" }),
    })
  ).json();
}

// Stream a chat turn. onEvent gets every SSE event (meta, trace_start, span_*, token, trace_end).
export async function streamChat(
  body: { message: string; session_id: string; model_id?: string },
  onEvent: (ev: TokenEvent & { event: string }) => void,
  signal?: AbortSignal,
): Promise<void> {
  const resp = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!resp.body) throw new Error("No response body");

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  const handleFrame = (frame: string) => {
    let event = "message";
    let data = "";
    // SSE lines may end with \r\n or \n
    for (const rawLine of frame.split(/\r?\n/)) {
      const line = rawLine;
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) data += line.slice(5).trim();
    }
    if (!data) return;
    try {
      onEvent({ event, ...JSON.parse(data) });
    } catch {
      /* ignore partial / non-JSON */
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    // frames are separated by a blank line — handle CRLF (\r\n\r\n) and LF (\n\n)
    const frames = buffer.split(/\r?\n\r?\n/);
    buffer = frames.pop() || "";
    for (const frame of frames) handleFrame(frame);
  }
  // flush any trailing frame
  if (buffer.trim()) handleFrame(buffer);
}
