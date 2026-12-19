"use client";

import { useMemo, useState } from "react";
import { families, TAG_LABELS } from "@/lib/event";
import type { Feature, Guest, Plan, Table } from "@/lib/types";
import { tableNumber, warmthColor } from "@/lib/warmth";

interface Props {
  tables: Table[];
  features: Feature[];
  roomW?: number;
  roomH?: number;
  guests?: Guest[];
  plan?: Plan;
  selected?: string | null;
  changed?: Set<string>;
  onSelect?: (id: string) => void;
  thumbnail?: boolean;
}

const FEATURE_STYLE: Record<string, { w: number; h: number; fill: string; stroke?: string; round?: boolean }> = {
  door: { w: 4, h: 1.1, fill: "#171A33" },
  ramp: { w: 4, h: 1.1, fill: "#3B4BDB" },
  window: { w: 6, h: 0.8, fill: "#7DA7D1" },
  heater: { w: 3, h: 3, fill: "#D6401C", round: true },
  stage: { w: 22, h: 6, fill: "#CFD4E3" },
  speaker: { w: 2, h: 2.4, fill: "#5B6079" },
  dancefloor: { w: 16, h: 10, fill: "#E7E9F2", stroke: "#B6BCD1" },
  stairs: { w: 6, h: 3, fill: "#B6BCD1" },
};

function tableSize(t: Table) {
  return t.shape === "long" ? { w: Math.max(8, t.capacity * 0.72), h: 2.6 } : { w: 5.4, h: 5.4 };
}

export function FloorPlan({ tables, features, roomW = 100, roomH = 60, guests, plan, selected, changed, onSelect, thumbnail }: Props) {
  const [hover, setHover] = useState<string | null>(null);
  const fams = useMemo(() => (guests ? families(guests) : null), [guests]);
  const seated = useMemo(() => {
    const m = new Map<string, string[]>();
    if (plan) for (const [pid, tid] of Object.entries(plan)) m.set(tid, [...(m.get(tid) ?? []), pid]);
    return m;
  }, [plan]);
  const hovered = tables.find((t) => t.id === hover);

  return (
    <div className="relative w-full select-none" style={{ aspectRatio: `${roomW} / ${roomH}` }}>
      <svg viewBox={`0 0 ${roomW} ${roomH}`} className="absolute inset-0 h-full w-full" role={thumbnail ? "img" : "group"} aria-label="Floor plan">
        <rect x="0.4" y="0.4" width={roomW - 0.8} height={roomH - 0.8} rx="1.2" fill="#F8F9FC" stroke="#171A33" strokeWidth="0.6" />
        {features.map((f, i) => {
          const s = FEATURE_STYLE[f.kind] ?? FEATURE_STYLE.stairs;
          const w = f.w || s.w;
          const h = f.h || s.h;
          return (
            <g key={i}>
              <rect x={f.x - w / 2} y={f.y - h / 2} width={w} height={h} rx={s.round ? w / 2 : 0.4}
                fill={s.fill} stroke={s.stroke} strokeWidth={s.stroke ? 0.3 : 0} strokeDasharray={f.kind === "dancefloor" ? "1 1" : undefined} />
              {!thumbnail && ["stage", "dancefloor", "stairs"].includes(f.kind) && (
                <text x={f.x} y={f.y + 0.55} textAnchor="middle" fontSize="1.5" fill="#171A33" className="pointer-events-none">
                  {f.label || f.kind}
                </text>
              )}
            </g>
          );
        })}
        {tables.map((t) => {
          const { w, h } = tableSize(t);
          const used = (seated.get(t.id) ?? []).reduce((n, pid) => n + (fams?.get(pid)?.seats ?? 0), 0);
          const isSel = selected === t.id;
          const isChanged = changed?.has(t.id);
          const stroke = t.draught ? "#2742C9" : "#171A33";
          return (
            <g key={t.id} transform={`translate(${t.x},${t.y})`}
              role={thumbnail ? undefined : "button"} tabIndex={thumbnail ? -1 : 0}
              aria-label={`Table ${tableNumber(t.id)}, warmth ${t.warmth} of 10${t.draught ? ", draughty" : ""}${t.accessible ? ", step-free" : ""}`}
              className={thumbnail ? "" : "cursor-pointer outline-none focus-visible:[&>.shape]:stroke-[0.9]"}
              onClick={() => onSelect?.(t.id)}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onSelect?.(t.id))}
              onMouseEnter={() => !thumbnail && setHover(t.id)} onMouseLeave={() => setHover(null)}
              onFocus={() => !thumbnail && setHover(t.id)} onBlur={() => setHover(null)}>
              {isChanged && <rect x={-w / 2 - 0.9} y={-h / 2 - 0.9} width={w + 1.8} height={h + 1.8} rx={t.shape === "long" ? 1.2 : w} fill="none" stroke="#171A33" strokeWidth="0.5" className="pulse-ring" />}
              {isSel && <rect x={-w / 2 - 0.7} y={-h / 2 - 0.7} width={w + 1.4} height={h + 1.4} rx={t.shape === "long" ? 1 : w} fill="none" stroke="#3B4BDB" strokeWidth="0.7" />}
              <rect className="shape" x={-w / 2} y={-h / 2} width={w} height={h} rx={t.shape === "long" ? 0.8 : w / 2}
                fill={warmthColor(t.warmth)} stroke={stroke} strokeWidth={t.draught ? 0.55 : 0.3} strokeDasharray={t.draught ? "1.1 0.7" : undefined} />
              {!thumbnail && (
                <>
                  <text y="0.55" textAnchor="middle" fontSize="1.7" fontWeight="600" fill="#171A33" className="pointer-events-none">{tableNumber(t.id)}</text>
                  {plan && t.capacity > used && (
                    <text y={h / 2 + 1.7} textAnchor="middle" fontSize="1.25" fontWeight="600" fill="#2742C9" className="pointer-events-none">{t.capacity - used} free</text>
                  )}
                  {t.accessible && <text x={w / 2 - 0.3} y={-h / 2 + 0.6} textAnchor="middle" fontSize="1.7" className="pointer-events-none">♿</text>}
                </>
              )}
            </g>
          );
        })}
      </svg>
      {hovered && !thumbnail && (
        <div role="tooltip" className="pointer-events-none absolute z-10 w-56 rounded-md border border-line bg-white p-3 text-xs shadow-lg"
          style={{ left: `${Math.min(Math.max((hovered.x / roomW) * 100, 12), 88)}%`, top: `${(hovered.y / roomH) * 100}%`, transform: "translate(-50%, 14%)" }}>
          <p className="font-semibold text-ink">Table {tableNumber(hovered.id)} · warmth {hovered.warmth}/10</p>
          <p className="text-muted">
            {hovered.capacity} seats{hovered.draught ? " · draughty" : ""}{hovered.accessible ? " · step-free" : ""}
          </p>
          {hovered.tags.length > 0 && <p className="mt-1 text-muted">{hovered.tags.map((t) => TAG_LABELS[t] ?? t).join(", ")}</p>}
          {plan && fams && (
            <ul className="mt-2 space-y-0.5">
              {(seated.get(hovered.id) ?? []).map((pid) => {
                const f = fams.get(pid);
                if (!f) return null;
                const flags = [f.guests.some((g) => g.age_group === "elder") && "elder", f.guests.some((g) => g.wheelchair) && "wheelchair"].filter(Boolean).join(", ");
                return <li key={pid}>{f.label} ({f.guests.length}){flags ? <span className="text-muted"> · {flags}</span> : null}</li>;
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

export function Legend() {
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-muted">
      <span className="flex items-center gap-2">
        colder
        <span className="h-2 w-24 rounded-full" style={{ background: `linear-gradient(90deg, ${[0, 3.5, 5, 7, 10].map(warmthColor).join(",")})` }} />
        warmer
      </span>
      <span className="flex items-center gap-1.5"><span className="inline-block h-3 w-3 rounded-full border-2 border-dashed border-[#2742C9]" /> draughty</span>
      <span>♿ step-free</span>
    </div>
  );
}
