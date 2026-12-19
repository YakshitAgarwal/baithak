export type AgeGroup = "adult" | "elder" | "child";

export interface Table {
  id: string;
  capacity: number;
  warmth: number;
  draught: boolean;
  accessible: boolean;
  x: number;
  y: number;
  shape: "round" | "long";
  tags: string[];
}

export interface Guest {
  id: string;
  name: string;
  party_id: string;
  age_group: AgeGroup;
  wheelchair: boolean;
}

export interface Rule {
  kind: "separate" | "together" | "avoid_tag" | "require_tag" | "pin_table" | "prefer_warm";
  who: string[];
  other: string[];
  tag: string;
  table: string;
  hard: boolean;
  source: string;
}

export interface SeatEvent {
  tables: Table[];
  guests: Guest[];
  separate: [string, string][];
  together: string[][];
  rules: Rule[];
}

export interface Feature {
  kind: string;
  x: number;
  y: number;
  label: string;
  w: number;
  h: number;
}

export interface Layout {
  id: string;
  name: string;
  description: string;
  tables: Table[];
  features: Feature[];
  room_w: number;
  room_h: number;
}

export interface LayoutCard {
  id: string;
  name: string;
  description: string;
  tables: number;
  seats: number;
}

export type Plan = Record<string, string>; // family id -> table id

export interface SolveOut {
  status: "optimal" | "feasible" | "infeasible" | "timeout";
  assignment: Plan;
  moved_guests: number;
  reasons: string[];
  wall_time: number;
}

export interface RuleCheck {
  index: number;
  kind: string;
  hard: boolean;
  source: string;
  satisfied: boolean;
}

export interface VerifyOut {
  ok: boolean;
  violations: string[];
  summary?: { avg_warmth: Record<string, number>; coldest_table_used: number; tables_used: number };
  rules?: RuleCheck[];
}

export interface Issue {
  index: number;
  kind: "unknown" | "ambiguous" | "rejected" | "invalid";
  problem: string;
  source: string;
  candidates: string[];
}

export interface Fix {
  cost: number;
  text: string;
  actions: { kind: string; target: string; amount: number }[];
}

export interface FixOut {
  feasible: boolean;
  reasons: string[];
  fixes: Fix[];
}

export interface Version {
  label: string;
  plan: Plan;
  event: SeatEvent;
  moved: number;
}
