import type { Fix, Guest, Rule, SeatEvent, Table } from "./types";

export function makeEvent(tables: Table[], guests: Guest[], rules: Rule[]): SeatEvent {
  return { tables, guests, separate: [], together: [], rules };
}

export interface Family {
  id: string;
  guests: Guest[];
  seats: number;
  label: string;
}

export function families(guests: Guest[]): Map<string, Family> {
  const out = new Map<string, Family>();
  for (const g of guests) {
    const f = out.get(g.party_id) ?? { id: g.party_id, guests: [], seats: 0, label: "" };
    f.guests.push(g);
    f.seats += g.wheelchair ? 2 : 1;
    out.set(g.party_id, f);
  }
  for (const f of out.values()) f.label = `${f.guests[0].name.split(/\s+/).slice(-1)[0]} family`;
  return out;
}

/** Mirror of solver/relax.py apply_fix. */
export function applyFix(event: SeatEvent, fix: Fix): SeatEvent {
  const tables = event.tables.map((t) => ({ ...t }));
  let together = event.together.map((g) => [...g]);
  for (const a of fix.actions) {
    const t = tables.find((x) => x.id === a.target);
    if (a.kind === "accessible" && t) t.accessible = true;
    if (a.kind === "chairs" && t) t.capacity += a.amount;
    if (a.kind === "shield" && t) t.draught = false;
    if (a.kind === "drop_together") {
      const drop = new Set(a.target.split(","));
      together = together.filter((g) => !(g.length === drop.size && g.every((p) => drop.has(p))));
    }
  }
  return { ...event, tables, together };
}

export const TAG_LABELS: Record<string, string> = {
  near_stage: "Near the stage",
  near_speakers: "Near the speakers",
  near_dancefloor: "Near the dance floor",
  near_exit: "Near an exit",
  near_heater: "Near a heater",
  stairs_free: "No stairs to reach it",
};
