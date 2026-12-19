import type { Guest, Plan, Table } from "./types";
import { tableNumber } from "./warmth";

// Spreadsheet apps run text that starts with = + - @ as a formula.
const cell = (v: string | number) => {
  let t = String(v);
  if (/^[=+\-@\t\r]/.test(t)) t = `'${t}`;
  return /[",\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t;
};

/** The current plan as a CSV list, one row per guest, ordered by table. */
export function seatingCsv(tables: Table[], guests: Guest[], plan: Plan): string {
  const byId = new Map(tables.map((t) => [t.id, t]));
  const num = (g: Guest) => Number(tableNumber(plan[g.party_id] ?? "")) || 9999;
  const rows = guests
    .filter((g) => plan[g.party_id])
    .sort((a, b) => num(a) - num(b) || a.party_id.localeCompare(b.party_id) || a.name.localeCompare(b.name));
  const out = [["Table", "Guest", "Family", "Age group", "Wheelchair", "Table notes"]];
  for (const g of rows) {
    const t = byId.get(plan[g.party_id]);
    const notes = [t?.draught ? "draughty" : "", t?.accessible ? "step-free" : ""].filter(Boolean).join(", ");
    out.push([tableNumber(plan[g.party_id]), g.name, g.party_id, g.age_group, g.wheelchair ? "yes" : "", notes]);
  }
  return "\uFEFF" + out.map((r) => r.map(cell).join(",")).join("\r\n") + "\r\n";
}

export function downloadCsv(name: string, csv: string) {
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
