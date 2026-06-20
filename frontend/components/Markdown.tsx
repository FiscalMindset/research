"use client";
import React from "react";

/**
 * Dependency-free markdown renderer. Handles the subset the agent produces:
 * #/##/### headings, **bold**, *italic*, `code`, - / * bullets, 1. lists, --- rules,
 * > quotes, and paragraphs. Guaranteed to render visible text (never blank).
 */
function renderInline(text: string, keyBase: string): React.ReactNode[] {
  const out: React.ReactNode[] = [];
  // tokenize **bold**, `code`, *italic*
  const regex = /(\*\*([^*]+)\*\*|`([^`]+)`|\*([^*]+)\*)/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let i = 0;
  while ((m = regex.exec(text)) !== null) {
    if (m.index > last) out.push(text.slice(last, m.index));
    if (m[2] !== undefined) {
      out.push(<strong key={`${keyBase}-b${i}`} className="font-semibold text-aurora-text">{m[2]}</strong>);
    } else if (m[3] !== undefined) {
      out.push(
        <code key={`${keyBase}-c${i}`} className="bg-black/40 px-1 py-0.5 rounded text-[12px] font-mono text-aurora-accent2">
          {m[3]}
        </code>
      );
    } else if (m[4] !== undefined) {
      out.push(<em key={`${keyBase}-i${i}`} className="italic">{m[4]}</em>);
    }
    last = m.index + m[0].length;
    i++;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

export default function Markdown({ children }: { children: string }) {
  const text = children || "";
  const lines = text.split("\n");
  const blocks: React.ReactNode[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;
  let para: string[] = [];

  const flushPara = (k: string) => {
    if (para.length) {
      blocks.push(
        <p key={k} className="my-1.5 leading-relaxed">
          {renderInline(para.join(" "), k)}
        </p>
      );
      para = [];
    }
  };
  const flushList = (k: string) => {
    if (list) {
      const Tag = list.ordered ? "ol" : "ul";
      blocks.push(
        <Tag key={k} className={`${list.ordered ? "list-decimal" : "list-disc"} ml-5 my-1.5 space-y-0.5`}>
          {list.items.map((it, idx) => (
            <li key={idx} className="marker:text-aurora-muted">
              {renderInline(it, `${k}-${idx}`)}
            </li>
          ))}
        </Tag>
      );
      list = null;
    }
  };

  lines.forEach((raw, idx) => {
    const line = raw.replace(/\s+$/, "");
    const k = `l${idx}`;
    if (!line.trim()) {
      flushPara(k);
      flushList(k);
      return;
    }
    const h = line.match(/^(#{1,4})\s+(.*)$/);
    const bullet = line.match(/^\s*[-*]\s+(.*)$/);
    const ordered = line.match(/^\s*\d+\.\s+(.*)$/);
    if (h) {
      flushPara(k);
      flushList(k);
      const lvl = h[1].length;
      const cls =
        lvl <= 1 ? "text-base font-semibold mt-3 mb-1 text-aurora-text"
        : lvl === 2 ? "text-sm font-semibold mt-3 mb-1 text-aurora-text"
        : "text-sm font-semibold mt-3 mb-1 text-aurora-accent2";
      blocks.push(<div key={k} className={cls}>{renderInline(h[2], k)}</div>);
    } else if (line.match(/^\s*([-*_])\1{2,}\s*$/)) {
      flushPara(k);
      flushList(k);
      blocks.push(<hr key={k} className="border-aurora-border my-3" />);
    } else if (bullet) {
      flushPara(k);
      if (!list || list.ordered) {
        flushList(k);
        list = { ordered: false, items: [] };
      }
      list.items.push(bullet[1]);
    } else if (ordered) {
      flushPara(k);
      if (!list || !list.ordered) {
        flushList(k);
        list = { ordered: true, items: [] };
      }
      list.items.push(ordered[1]);
    } else if (line.startsWith(">")) {
      flushPara(k);
      flushList(k);
      blocks.push(
        <blockquote key={k} className="border-l-2 border-aurora-border pl-3 text-aurora-muted my-2">
          {renderInline(line.replace(/^>\s?/, ""), k)}
        </blockquote>
      );
    } else {
      flushList(k);
      para.push(line);
    }
  });
  flushPara("end");
  flushList("end");

  return <div className="text-sm text-aurora-text">{blocks}</div>;
}
