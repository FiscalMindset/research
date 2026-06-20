"use client";
import { useState } from "react";
import Markdown from "./Markdown";

export type Step = {
  id: string;
  name: string;
  kind: string;
  content: string;
  note?: string;
  status: "running" | "ok" | "error";
};

export type AssistantTurn = {
  role: "assistant";
  steps: Step[];
  route?: string | null;
  done: boolean;
};

const ANSWER_SPANS = new Set(["chat", "ideator", "github_analyst", "answer"]);
const HIDDEN_SPANS = new Set(["router"]);

const STEP_LABEL: Record<string, string> = {
  planner: "Planning research",
  retriever: "Searching sources",
  synthesizer: "Synthesizing findings",
  github_fetch: "Fetching repository",
  ideator: "Generating ideas",
  chat: "Answering",
  github_analyst: "Analyzing repository",
};

function StepCard({ step, defaultOpen }: { step: Step; defaultOpen: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  const label = STEP_LABEL[step.name] || step.name;
  const body = [step.note, step.content].filter(Boolean).join("\n\n");

  return (
    <div className="rounded-lg border border-aurora-border bg-aurora-panel2/60 overflow-hidden">
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center justify-between px-3 py-2 hover:bg-aurora-panel2 transition"
      >
        <div className="flex items-center gap-2 min-w-0">
          <span
            className={
              step.status === "running"
                ? "text-aurora-accent2 live-dot"
                : step.status === "ok"
                ? "text-emerald-400"
                : "text-red-400"
            }
          >
            {step.status === "running" ? "◐" : step.status === "ok" ? "✓" : "✕"}
          </span>
          <span className="text-xs font-medium text-aurora-text truncate">{label}</span>
          {step.status === "running" && (
            <span className="text-[10px] text-aurora-muted">working…</span>
          )}
        </div>
        <span className="text-aurora-muted text-xs">{open ? "▾" : "▸"}</span>
      </button>
      {open && body && (
        <div className="px-3 pb-3 pt-0 text-xs text-aurora-muted whitespace-pre-wrap font-mono leading-relaxed border-t border-aurora-border/50 max-h-72 overflow-y-auto">
          <div className="pt-2">{body}</div>
        </div>
      )}
    </div>
  );
}

export default function AssistantMessage({
  turn,
  streaming,
}: {
  turn: AssistantTurn;
  streaming: boolean;
}) {
  const thinking = turn.steps.filter(
    (s) => !ANSWER_SPANS.has(s.name) && !HIDDEN_SPANS.has(s.name)
  );
  const answerSteps = turn.steps.filter((s) => ANSWER_SPANS.has(s.name));
  const answer = answerSteps.map((s) => s.content).join("").trim();
  // fallback: if no answer span produced text, surface the last step that has content
  const fallback =
    !answer && turn.done
      ? [...turn.steps].reverse().find((s) => s.content.trim())?.content.trim() || ""
      : "";
  const shown = answer || fallback;

  return (
    <div className="space-y-2 w-full">
      {/* reasoning steps */}
      {thinking.length > 0 && (
        <div className="space-y-1.5">
          {thinking.map((s) => (
            <StepCard key={s.id} step={s} defaultOpen={!turn.done && s.status === "running"} />
          ))}
        </div>
      )}

      {/* final answer */}
      {shown ? (
        <Markdown>{shown}</Markdown>
      ) : streaming ? (
        <div className="flex items-center gap-2 text-sm text-aurora-muted">
          <span className="live-dot text-aurora-accent2">●</span>
          <span>{thinking.some((t) => t.status === "running") ? "working…" : "thinking…"}</span>
        </div>
      ) : turn.done ? (
        <div className="text-sm text-aurora-muted italic">(no output returned)</div>
      ) : null}
    </div>
  );
}
