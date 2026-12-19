import * as XLSX from "xlsx";
import type { AgeGroup, Guest } from "./types";

export type Row = Record<string, string>;
export interface Sheet {
  columns: string[];
  rows: Row[];
}
export interface Mapping {
  name: string;
  family: string;
  age: string;
  wheelchair: string;
  notes: string;
}
export const NONE = "";

/** Read a CSV or XLSX in the browser. Nothing is uploaded anywhere. */
export async function readSheet(file: File): Promise<Sheet> {
  const wb = XLSX.read(await file.arrayBuffer(), { type: "array" });
  const ws = wb.Sheets[wb.SheetNames[0]];
  const raw = XLSX.utils.sheet_to_json<Record<string, unknown>>(ws, { defval: "", raw: false });
  const columns = raw.length ? Object.keys(raw[0]) : [];
  const rows = raw.map((r) => Object.fromEntries(columns.map((c) => [c, String(r[c] ?? "").trim()])));
  return { columns, rows: rows.filter((r) => Object.values(r).some(Boolean)) };
}

const HINTS: Record<keyof Mapping, RegExp> = {
  name: /^(guest\s*)?(full\s*)?name$|^guest$|^who$/i,
  family: /famil|group|household|party|side|table\s*group/i,
  age: /^age|age\s*group|^dob|generation|category/i,
  wheelchair: /wheel|mobility|access|disab/i,
  notes: /note|remark|comment|special|diet|need/i,
};

export function detectMapping(columns: string[]): Mapping {
  const used = new Set<string>();
  const pick = (key: keyof Mapping) => {
    const hit = columns.find((c) => !used.has(c) && HINTS[key].test(c.trim()));
    if (hit) used.add(hit);
    return hit ?? NONE;
  };
  const name = pick("name") || columns.find((c) => /name/i.test(c)) || NONE;
  if (name) used.add(name);
  return { name, family: pick("family"), age: pick("age"), wheelchair: pick("wheelchair"), notes: pick("notes") };
}

const YES = /^(y|yes|true|1|x|✓|wheelchair|wc|chair)$/i;
const ELDER_WORDS = /elder|senior|grand|nani|nana|dada|dadi|old|65\+?/i;
const CHILD_WORDS = /child|kid|baby|infant|minor|under\s*1\d/i;

export function ageGroupOf(value: string): AgeGroup | null {
  const v = value.trim();
  if (!v) return null;
  const n = Number(v);
  if (!Number.isNaN(n)) return n >= 65 ? "elder" : n < 13 ? "child" : "adult";
  if (ELDER_WORDS.test(v)) return "elder";
  if (CHILD_WORDS.test(v)) return "child";
  return "adult";
}

export interface Imported {
  guests: Guest[];
  /** things the sheet did not say, so the person must check them */
  gaps: string[];
}

export function buildGuests(sheet: Sheet, m: Mapping): Imported {
  const gaps: string[] = [];
  const familyIds = new Map<string, string>();
  const guests: Guest[] = [];
  let unknownAge = 0;
  let noFamily = 0;
  sheet.rows.forEach((r, i) => {
    const name = r[m.name];
    if (!name) return;
    const surname = name.split(/\s+/).slice(-1)[0].toLowerCase();
    const fam = (m.family && r[m.family]) || "";
    if (!fam) noFamily++;
    const key = fam ? `f:${fam.toLowerCase()}` : `s:${surname}`;
    if (!familyIds.has(key)) familyIds.set(key, `P${String(familyIds.size + 1).padStart(3, "0")}`);
    const age = m.age ? ageGroupOf(r[m.age] ?? "") : null;
    if (!age) unknownAge++;
    const notes = m.notes ? r[m.notes] ?? "" : "";
    const chair = (m.wheelchair && YES.test((r[m.wheelchair] ?? "").trim())) || /wheelchair/i.test(notes);
    guests.push({
      id: `G${String(i + 1).padStart(4, "0")}`,
      name,
      party_id: familyIds.get(key)!,
      age_group: age ?? (ELDER_WORDS.test(notes) ? "elder" : "adult"),
      wheelchair: chair,
    });
  });
  if (!m.family) gaps.push("There is no family column, so guests who share a surname are seated together as one family. Check the groups below.");
  else if (noFamily) gaps.push(`${noFamily} guests have no family. They were grouped by surname.`);
  if (!m.age) gaps.push("There is no age column, so everyone is an adult. Mark the elders and children below, or the draught rule cannot protect them.");
  else if (unknownAge) gaps.push(`${unknownAge} guests have no age. They are marked adult. Check them below.`);
  if (!m.wheelchair) gaps.push("There is no wheelchair column, so nobody needs a wheelchair space. Tick anyone who does below.");
  return { guests, gaps };
}
