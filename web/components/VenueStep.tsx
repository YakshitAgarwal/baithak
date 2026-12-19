"use client";

import { useEffect } from "react";
import { TAG_LABELS } from "@/lib/event";
import type { Studio } from "@/lib/useStudio";
import { tableNumber } from "@/lib/warmth";
import { FloorPlan } from "./FloorPlan";
import { Button } from "./ui";

export function VenueStep({ s }: { s: Studio }) {
  const t = s.tables.find((x) => x.id === s.selectedTable);
  const { cards, layouts, layoutId, pickLayout } = s;
  useEffect(() => {
    // Show a room straight away so the stage is never empty.
    const first = cards[0];
    if (!layoutId && first && layouts[first.id]) pickLayout(first.id);
  }, [cards, layouts, layoutId, pickLayout]);
  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-2xl">Which room is yours?</h2>
        <p className="mt-1 text-sm text-muted">Pick the closest match. Nothing needs to be exact: next you can click any table on the plan and tell us where it is draughty, warm or step-free.</p>
      </div>
      <ul className="-mx-2 flex snap-x gap-3 overflow-x-auto px-2 pb-3">
        {s.cards.map((c) => {
          const lay = s.layouts[c.id];
          const on = s.layoutId === c.id;
          return (
            <li key={c.id} className="w-56 shrink-0 snap-start">
              <button onClick={() => s.pickLayout(c.id)} aria-pressed={on} disabled={!lay}
                className={`w-full rounded-2xl border p-2 text-left transition-colors ${on ? "border-accent bg-accent-soft" : "border-line bg-card hover:border-accent"}`}>
                {lay && <FloorPlan tables={lay.tables} features={lay.features} thumbnail />}
                <p className="mt-2 px-1 text-sm font-semibold">{c.name}</p>
                <p className="px-1 text-xs text-muted">{c.tables} tables · {c.seats} seats</p>
              </button>
            </li>
          );
        })}
      </ul>

      {s.layout && (
        <section aria-live="polite" className="space-y-3">
          {t && (
            <div className="space-y-3 rounded-2xl border border-line bg-card p-4">
              <h3 className="text-lg">Table {tableNumber(t.id)}</h3>
              <label className="flex items-center gap-3 text-sm">
                <span className="w-24 text-muted">Warmth {t.warmth}/10</span>
                <input type="range" min={0} max={10} value={t.warmth} onChange={(e) => s.editTable(t.id, { warmth: Number(e.target.value) })} className="flex-1 accent-accent" />
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={t.draught} onChange={(e) => s.editTable(t.id, { draught: e.target.checked })} />
                Draughty: no elders or wheelchair users here
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={t.accessible} onChange={(e) => s.editTable(t.id, { accessible: e.target.checked })} />
                Step-free with room for a wheelchair
              </label>
              <fieldset className="text-sm">
                <legend className="mb-1 text-muted">Where it is</legend>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(TAG_LABELS).map(([tag, label]) => {
                    const on = t.tags.includes(tag);
                    return (
                      <button key={tag} aria-pressed={on}
                        onClick={() => s.editTable(t.id, { tags: on ? t.tags.filter((x) => x !== tag) : [...t.tags, tag] })}
                        className={`rounded-full border px-3 py-1 text-xs ${on ? "border-accent bg-accent-soft text-accent" : "border-line"}`}>
                        {label}
                      </button>
                    );
                  })}
                </div>
              </fieldset>
            </div>
          )}
          <div className="flex justify-end">
            <Button onClick={() => s.setStep(1)}>Next: your guests</Button>
          </div>
        </section>
      )}
    </div>
  );
}
