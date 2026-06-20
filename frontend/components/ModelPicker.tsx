"use client";
import { ModelInfo } from "@/lib/api";

const dot: Record<string, string> = {
  ollama: "bg-emerald-400",
  claude: "bg-orange-400",
  opencode: "bg-sky-400",
};

export default function ModelPicker({
  models,
  value,
  onChange,
}: {
  models: ModelInfo[];
  value: string;
  onChange: (id: string) => void;
}) {
  return (
    <div className="flex items-center gap-2">
      <span className="text-xs text-aurora-muted">Model</span>
      <div className="relative">
        <select
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="appearance-none bg-aurora-panel2 border border-aurora-border rounded-lg px-3 py-1.5 pr-8 text-sm focus:outline-none focus:border-aurora-accent"
        >
          {models.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name} {m.transport === "cli" ? "· CLI" : ""}
            </option>
          ))}
        </select>
        <span className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-aurora-muted">
          ▾
        </span>
      </div>
      <span
        className={`h-2 w-2 rounded-full ${
          dot[value.split(":")[0]] || "bg-aurora-muted"
        }`}
      />
    </div>
  );
}
