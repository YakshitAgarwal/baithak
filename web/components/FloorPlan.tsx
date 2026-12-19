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

const INK = "#34202F";
const FLOOR = "#F3E6D8";
const PLANK = "#E8D6C3";
const WALL = "#5A3A4E";
const FROST = "#3E6A9E";

export const SEAT_COLORS = {
  adult: "#7C6472",
  elder: "#A12D52",
  child: "#E8A33D",
  wheelchair: "#2F5F9E",
  free: "#FFFFFF",
  unknown: "#E9D9CE",
} as const;
type Kind = keyof typeof SEAT_COLORS;

const CLOTH_R = 2.2; // round tablecloth radius
const CHAIR_R = 2.9; // distance of chairs from the centre

type Wall = "bottom" | "top" | "left" | "right";
function wallOf(f: Feature, w: number, h: number): { wall: Wall; rot: number } {
  const d = { left: f.x, right: w - f.x, top: f.y, bottom: h - f.y };
  const wall = (Object.keys(d) as Wall[]).reduce((a, b) => (d[a] <= d[b] ? a : b));
  // local frame: wall along +x, room interior toward -y
  return { wall, rot: { bottom: 0, top: 180, left: 90, right: -90 }[wall] };
}

function tableSize(t: Table) {
  return t.shape === "long" ? { w: Math.max(8, t.capacity * 0.72), h: 2.6 } : { w: CLOTH_R * 2, h: CLOTH_R * 2 };
}

function chairPositions(t: Table): { x: number; y: number; rot: number }[] {
  const n = t.capacity;
  if (t.shape === "long") {
    const { w, h } = tableSize(t);
    const top = Math.ceil(n / 2);
    const row = (count: number, side: 1 | -1) =>
      Array.from({ length: count }, (_, i) => ({
        x: -w / 2 + (w * (i + 0.5)) / count,
        y: side * (h / 2 + 0.75),
        rot: side === 1 ? 180 : 0,
      }));
    return [...row(top, -1), ...row(n - top, 1)];
  }
  return Array.from({ length: n }, (_, i) => {
    const a = (i / n) * Math.PI * 2 - Math.PI / 2;
    return { x: Math.cos(a) * CHAIR_R, y: Math.sin(a) * CHAIR_R, rot: (a * 180) / Math.PI + 90 };
  });
}

function Room({ w, h, thumbnail }: { w: number; h: number; thumbnail?: boolean }) {
  return (
    <>
      <defs>
        <pattern id="planks" width="9" height="3.2" patternUnits="userSpaceOnUse">
          <rect width="9" height="3.2" fill={FLOOR} />
          <path d="M0 3.1H9M4.5 0V3.1M0 0H9" stroke={PLANK} strokeWidth="0.18" fill="none" />
          <path d="M0 1.55H9" stroke={PLANK} strokeWidth="0.08" opacity="0.7" />
        </pattern>
        <pattern id="checker" width="2" height="2" patternUnits="userSpaceOnUse">
          <rect width="2" height="2" fill="#FFF8F0" />
          <rect width="1" height="1" fill="#E6D2C3" />
          <rect x="1" y="1" width="1" height="1" fill="#E6D2C3" />
        </pattern>
        <radialGradient id="glow">
          <stop offset="0" stopColor="#F59E3A" stopOpacity="0.55" />
          <stop offset="0.55" stopColor="#F59E3A" stopOpacity="0.18" />
          <stop offset="1" stopColor="#F59E3A" stopOpacity="0" />
        </radialGradient>
        <filter id="lift" x="-30%" y="-30%" width="160%" height="170%">
          <feDropShadow dx="0" dy="0.35" stdDeviation="0.35" floodColor="#5F2D3C" floodOpacity="0.3" />
        </filter>
      </defs>
      <rect x="0" y="0" width={w} height={h} rx="1.6" fill={WALL} />
      <rect x="0.9" y="0.9" width={w - 1.8} height={h - 1.8} rx="0.8" fill="url(#planks)" />
      {!thumbnail && <rect x="0.9" y="0.9" width={w - 1.8} height={h - 1.8} rx="0.8" fill="none" stroke="#00000014" strokeWidth="0.6" />}
    </>
  );
}

function FeatureShape({ f, w, h, thumbnail }: { f: Feature; w: number; h: number; thumbnail?: boolean }) {
  const label = (text: string, x: number, y: number) =>
    !thumbnail && (
      <text x={x} y={y} textAnchor="middle" fontSize="1.4" fontWeight="600" fill={INK} stroke={FLOOR} strokeWidth="0.45"
        style={{ paintOrder: "stroke" }} className="pointer-events-none">{text}</text>
    );

  if (f.kind === "door" || f.kind === "ramp" || f.kind === "window") {
    const { rot } = wallOf(f, w, h);
    return (
      <g transform={`translate(${f.x},${f.y}) rotate(${rot})`}>
        {f.kind === "window" && (
          <>
            <rect x="-3.2" y="-0.9" width="6.4" height="1.8" fill={WALL} />
            <rect x="-2.9" y="-0.6" width="5.8" height="1.2" fill="#CFE3F1" stroke="#fff" strokeWidth="0.15" />
            <path d="M0 -0.6V0.6" stroke="#fff" strokeWidth="0.2" />
          </>
        )}
        {f.kind === "door" && (
          <>
            <rect x="-2.1" y="-0.9" width="4.2" height="1.8" fill={FLOOR} />
            <path d="M-2 0V-3.6" stroke={INK} strokeWidth="0.25" />
            <path d="M-2 -3.6A3.6 3.6 0 0 1 1.6 0" stroke={INK} strokeWidth="0.15" strokeDasharray="0.5 0.4" fill="none" opacity="0.6" />
          </>
        )}
        {f.kind === "ramp" && (
          <>
            <rect x="-2.6" y="-0.9" width="5.2" height="1.8" fill={FLOOR} />
            <path d="M-2.4 0.4L2.4 0.4L1.6 -2.2L-1.6 -2.2Z" fill="#DCE4F6" stroke="#2F5F9E" strokeWidth="0.2" />
            {[-1.2, -0.4, 0.4, 1.2].map((x) => <path key={x} d={`M${x} 0.2L${x * 0.7} -2`} stroke="#2F5F9E" strokeWidth="0.1" />)}
          </>
        )}
        {!thumbnail && (f.kind === "door" || f.kind === "window") && (
          <g stroke="#8FB1D1" strokeWidth="0.2" fill="none" strokeDasharray="0.7 0.5" opacity="0.8">
            {[-1.6, 0, 1.6].map((dx) => (
              <path key={dx} d={`M${dx} -1.4q1 -1.4 0 -2.8t0 -2.8`} />
            ))}
          </g>
        )}
      </g>
    );
  }

  if (f.kind === "heater") {
    return (
      <g>
        {!thumbnail && <circle cx={f.x} cy={f.y} r="12" fill="url(#glow)" />}
        <rect x={f.x - 1.7} y={f.y - 0.9} width="3.4" height="1.8" rx="0.5" fill="#B83A1B" />
        {!thumbnail && <path d={`M${f.x} ${f.y - 1.1}q-0.7 -0.9 0 -1.7q0.2 0.6 0.7 0.9q0.2 -0.4 0 -0.9q0.9 0.8 -0.7 1.7z`} fill="#F5B03E" className="flicker" />}
      </g>
    );
  }

  if (f.kind === "stage") {
    const sw = f.w || 22;
    const sh = f.h || 6;
    const x0 = f.x - sw / 2;
    const y0 = f.y - sh / 2;
    const flowers = Math.floor(sw / 1.1);
    return (
      <g>
        <rect x={x0} y={y0} width={sw} height={sh} rx="0.5" fill="#C9A58E" stroke={WALL} strokeWidth="0.3" />
        <rect x={x0 + 0.5} y={y0 + 0.5} width={sw - 1} height={sh - 1} rx="0.3" fill="#E4CBB8" />
        <rect x={x0} y={y0} width="1.6" height={sh} fill="#8E3555" />
        <rect x={x0 + sw - 1.6} y={y0} width="1.6" height={sh} fill="#8E3555" />
        {!thumbnail &&
          Array.from({ length: flowers }, (_, i) => (
            <circle key={i} cx={x0 + 0.8 + ((sw - 1.6) * (i + 0.5)) / flowers} cy={y0 + sh - 0.1} r="0.5" fill={i % 2 ? "#E8A33D" : "#F2C14E"} />
          ))}
        {label(f.label || "Stage", f.x, f.y + sh / 2 - 1.3)}
      </g>
    );
  }

  if (f.kind === "dancefloor") {
    const dw = f.w || 16;
    const dh = f.h || 10;
    return (
      <g>
        <rect x={f.x - dw / 2} y={f.y - dh / 2} width={dw} height={dh} rx="0.8" fill="url(#checker)" stroke="#B89A88" strokeWidth="0.3" />
        {label(f.label || "Dance floor", f.x, f.y + 0.5)}
      </g>
    );
  }

  if (f.kind === "speaker") {
    return (
      <g>
        <rect x={f.x - 1} y={f.y - 1.3} width="2" height="2.6" rx="0.4" fill={INK} />
        <circle cx={f.x} cy={f.y - 0.4} r="0.4" fill="#F3E6D8" />
        <circle cx={f.x} cy={f.y + 0.5} r="0.55" fill="#F3E6D8" />
        {!thumbnail && <path d={`M${f.x + 1.5} ${f.y - 0.8}q0.8 0.8 0 1.6M${f.x + 2.2} ${f.y - 1.3}q1.3 1.3 0 2.6`} stroke={INK} strokeWidth="0.15" fill="none" opacity="0.5" />}
      </g>
    );
  }

  if (f.kind === "stairs") {
    const sw = f.w || 6;
    const sh = f.h || 3;
    return (
      <g>
        <rect x={f.x - sw / 2} y={f.y - sh / 2} width={sw} height={sh} fill="#D9C7BA" stroke="#A58F83" strokeWidth="0.2" />
        {[1, 2, 3].map((i) => <path key={i} d={`M${f.x - sw / 2} ${f.y - sh / 2 + (sh * i) / 4}h${sw}`} stroke="#A58F83" strokeWidth="0.15" />)}
        {label(f.label || "Stairs", f.x, f.y - sh / 2 - 0.5)}
      </g>
    );
  }
  return null;
}

export function FloorPlan({ tables, features, roomW = 100, roomH = 60, guests, plan, selected, changed, onSelect, thumbnail }: Props) {
  const [hover, setHover] = useState<string | null>(null);
  const fams = useMemo(() => (guests ? families(guests) : null), [guests]);

  const seated = useMemo(() => {
    const m = new Map<string, string[]>();
    if (plan) for (const [pid, tid] of Object.entries(plan)) m.set(tid, [...(m.get(tid) ?? []), pid]);
    return m;
  }, [plan]);

  // One entry per chair: who sits there (elder, child, wheelchair, adult), in family order.
  const chairKinds = useMemo(() => {
    const out = new Map<string, Kind[]>();
    if (!plan || !fams) return out;
    for (const [tid, pids] of seated) {
      const kinds: Kind[] = [];
      for (const pid of pids) {
        for (const g of fams.get(pid)?.guests ?? []) {
          if (g.wheelchair) kinds.push("wheelchair", "wheelchair");
          else kinds.push(g.age_group === "elder" ? "elder" : g.age_group === "child" ? "child" : "adult");
        }
      }
      out.set(tid, kinds);
    }
    return out;
  }, [plan, fams, seated]);

  const hovered = tables.find((t) => t.id === hover);

  return (
    <div className="relative w-full select-none" style={{ aspectRatio: `${roomW} / ${roomH}` }}>
      <svg viewBox={`0 0 ${roomW} ${roomH}`} className="absolute inset-0 h-full w-full" role={thumbnail ? "img" : "group"} aria-label="Floor plan of the hall">
        <Room w={roomW} h={roomH} thumbnail={thumbnail} />
        {/* glows and the stage sit under the tables */}
        {features.filter((f) => ["stage", "dancefloor", "stairs"].includes(f.kind)).map((f, i) => <FeatureShape key={`u${i}`} f={f} w={roomW} h={roomH} thumbnail={thumbnail} />)}
        {features.filter((f) => f.kind === "heater").map((f, i) => <FeatureShape key={`h${i}`} f={f} w={roomW} h={roomH} thumbnail={thumbnail} />)}
        {features.filter((f) => !["heater", "stage", "dancefloor", "stairs"].includes(f.kind)).map((f, i) => <FeatureShape key={`o${i}`} f={f} w={roomW} h={roomH} thumbnail={thumbnail} />)}

        {tables.map((t) => {
          const { w, h } = tableSize(t);
          const kinds = chairKinds.get(t.id) ?? [];
          const isSel = selected === t.id;
          const isChanged = changed?.has(t.id);
          const round = t.shape !== "long";
          return (
            <g key={t.id} transform={`translate(${t.x},${t.y})`}
              role={thumbnail ? undefined : "button"} tabIndex={thumbnail ? -1 : 0}
              aria-label={`Table ${tableNumber(t.id)}, warmth ${t.warmth} of 10${t.draught ? ", draughty" : ""}${t.accessible ? ", step-free" : ""}`}
              className={thumbnail ? "" : "cursor-pointer outline-none"}
              onClick={() => onSelect?.(t.id)}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onSelect?.(t.id))}
              onMouseEnter={() => !thumbnail && setHover(t.id)} onMouseLeave={() => setHover(null)}
              onFocus={() => !thumbnail && setHover(t.id)} onBlur={() => setHover(null)}>
              {isChanged && <circle r={round ? 4.3 : w / 2 + 1.6} fill="none" stroke={INK} strokeWidth="0.45" className="pulse-ring" />}
              {isSel && <circle r={round ? 4.4 : w / 2 + 1.7} fill="#A12D5222" stroke="#A12D52" strokeWidth="0.55" />}
              {t.draught && !thumbnail && round && <circle r="3.9" fill="none" stroke={FROST} strokeWidth="0.35" strokeDasharray="0.9 0.7" />}

              {!thumbnail && chairPositions(t).map((c, i) => {
                const kind: Kind = plan ? kinds[i] ?? "free" : "unknown";
                const chair = kind === "wheelchair";
                return (
                  <rect key={i} x={-0.46} y={-0.38} width="0.92" height="0.76" rx={chair ? 0.1 : 0.3}
                    transform={`translate(${c.x},${c.y}) rotate(${c.rot})`}
                    fill={SEAT_COLORS[kind]} stroke={kind === "free" ? "#B9A79F" : "#00000030"} strokeWidth="0.12" />
                );
              })}

              <g filter={thumbnail ? undefined : "url(#lift)"}>
                {round ? (
                  <circle r={CLOTH_R} fill={warmthColor(t.warmth)} stroke={INK} strokeWidth="0.25" />
                ) : (
                  <rect x={-w / 2} y={-h / 2} width={w} height={h} rx="0.6" fill={warmthColor(t.warmth)} stroke={INK} strokeWidth="0.25" />
                )}
              </g>
              {!thumbnail && round && <circle r="1.55" fill="none" stroke="#FFFFFF" strokeOpacity="0.55" strokeWidth="0.15" />}
              {!thumbnail && (
                <>
                  <text y="0.55" textAnchor="middle" fontSize="1.55" fontWeight="700" fill={INK} className="pointer-events-none">{tableNumber(t.id)}</text>
                  {t.accessible && (
                    <g transform={`translate(${round ? 2.1 : w / 2},${round ? -2.1 : -h / 2})`} className="pointer-events-none">
                      <circle r="1.05" fill="#2F5F9E" stroke="#fff" strokeWidth="0.2" />
                      <text y="0.5" textAnchor="middle" fontSize="1.35" fill="#fff">♿</text>
                    </g>
                  )}
                </>
              )}
            </g>
          );
        })}
      </svg>

      {hovered && !thumbnail && (
        <div role="tooltip" className="pointer-events-none absolute z-10 w-60 rounded-xl border border-line bg-card p-3 text-xs shadow-[var(--shadow-soft)]"
          style={{ left: `${Math.min(Math.max((hovered.x / roomW) * 100, 14), 86)}%`, top: `${(hovered.y / roomH) * 100}%`, transform: "translate(-50%, 12%)" }}>
          <p className="font-display text-sm text-ink">Table {tableNumber(hovered.id)}</p>
          <p className="text-muted">
            Warmth {hovered.warmth}/10 · {hovered.capacity} seats{hovered.draught ? " · draughty" : ""}{hovered.accessible ? " · step-free" : ""}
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

export function Legend({ plan }: { plan?: boolean }) {
  const dot = (c: string, label: string) => (
    <span className="flex items-center gap-1.5"><span className="inline-block h-2.5 w-2.5 rounded-[3px] border border-black/20" style={{ background: c }} />{label}</span>
  );
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-muted">
      <span className="flex items-center gap-2">
        cooler
        <span className="h-2 w-24 rounded-full" style={{ background: `linear-gradient(90deg, ${[0, 3.5, 5, 7, 10].map(warmthColor).join(",")})` }} />
        warmer
      </span>
      <span className="flex items-center gap-1.5"><span className="inline-block h-3 w-3 rounded-full border-2 border-dashed" style={{ borderColor: FROST }} /> draughty</span>
      {plan ? (
        <>
          {dot(SEAT_COLORS.elder, "elder")}
          {dot(SEAT_COLORS.child, "child")}
          {dot(SEAT_COLORS.wheelchair, "wheelchair")}
          {dot(SEAT_COLORS.adult, "adult")}
          {dot(SEAT_COLORS.free, "free seat")}
        </>
      ) : (
        <span>♿ step-free</span>
      )}
    </div>
  );
}
