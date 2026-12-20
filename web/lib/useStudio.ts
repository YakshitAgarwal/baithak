"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import { applyFix, families, makeEvent } from "./event";
import { buildGuests, detectMapping, readSheet, type Mapping, type Sheet } from "./guests";
import type {
  FixOut, Fix, Guest, Issue, Layout, LayoutCard, Plan, Rule, SeatEvent, SolveOut, Table, VerifyOut, Version,
} from "./types";

export const STEPS = ["Venue", "Guests", "Rules", "Plan"] as const;

export interface Robust { rate: number; scenarios: number }

export function useStudio() {
  const [step, setStep] = useState(0);
  const [cards, setCards] = useState<LayoutCard[]>([]);
  const [layouts, setLayouts] = useState<Record<string, Layout>>({});
  const [layoutId, setLayoutId] = useState<string | null>(null);
  const [tables, setTables] = useState<Table[]>([]);
  const [selectedTable, setSelectedTable] = useState<string | null>(null);

  const [sheet, setSheet] = useState<Sheet | null>(null);
  const [mapping, setMapping] = useState<Mapping | null>(null);
  const [guests, setGuests] = useState<Guest[]>([]);
  const [gaps, setGaps] = useState<string[]>([]);
  const [fileName, setFileName] = useState("");

  const [ruleText, setRuleText] = useState("");
  const [rules, setRules] = useState<Rule[]>([]);
  const [issues, setIssues] = useState<Issue[]>([]);
  const [engine, setEngine] = useState<string>("");

  const [versions, setVersions] = useState<Version[]>([]);
  const [verify, setVerify] = useState<VerifyOut | null>(null);
  const [solveInfo, setSolveInfo] = useState<SolveOut | null>(null);
  const [fixes, setFixes] = useState<FixOut | null>(null);
  const [robust, setRobust] = useState<{ before?: Robust; after?: Robust; current?: Robust }>({});

  // One id per browser session, made on first use (not during render) so saved plans group together.
  const idRef = useRef<string | null>(null);
  const eventId = () => (idRef.current ??= crypto.randomUUID());
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const layout = layoutId ? layouts[layoutId] : null;
  const current = versions.length ? versions[versions.length - 1] : null;
  const event: SeatEvent = useMemo(() => makeEvent(tables, guests, rules), [tables, guests, rules]);
  const fams = useMemo(() => families(guests), [guests]);

  const run = useCallback(async <T,>(label: string, fn: () => Promise<T>): Promise<T | undefined> => {
    setBusy(label);
    setError(null);
    try {
      return await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setBusy(null);
    }
  }, []);

  // Gallery: cards, then every layout (they are small and the cards show a preview).
  useEffect(() => {
    (async () => {
      try {
        const { layouts: list } = await api<{ layouts: LayoutCard[] }>("layouts");
        setCards(list);
        const full = await Promise.all(list.map((c) => api<{ layout: Layout }>("layouts", { id: c.id, guests: 400 })));
        setLayouts(Object.fromEntries(full.map((r) => [r.layout.id, r.layout])));
      } catch (e) {
        setError(e instanceof Error ? e.message : "Cannot load venues.");
      }
    })();
  }, []);

  const pickLayout = (id: string) => {
    setLayoutId(id);
    setTables(layouts[id].tables.map((t) => ({ ...t })));
    setSelectedTable(null);
    setVersions([]); setVerify(null); setSolveInfo(null); setFixes(null); setRobust({});
  };

  const editTable = (id: string, patch: Partial<Table>) =>
    setTables((ts) => ts.map((t) => (t.id === id ? { ...t, ...patch } : t)));

  const loadSheet = async (file: File) => {
    await run("Reading the spreadsheet", async () => {
      const s = await readSheet(file);
      if (!s.rows.length) throw new Error("That file has no rows. Use a CSV or Excel file with a header row.");
      const m = detectMapping(s.columns);
      setSheet(s); setMapping(m); setFileName(file.name);
      if (m.name) rebuild(s, m);
      else { setGuests([]); setGaps(["Pick which column holds the guest names."]); }
    });
  };

  const rebuild = (s: Sheet, m: Mapping) => {
    const out = buildGuests(s, m);
    setGuests(out.guests); setGaps(out.gaps);
  };
  const changeMapping = (m: Mapping) => {
    setMapping(m);
    if (sheet && m.name) rebuild(sheet, m);
  };
  const editGuest = (id: string, patch: Partial<Guest>) =>
    setGuests((gs) => gs.map((g) => (g.id === id ? { ...g, ...patch } : g)));

  const useSampleList = async () => {
    const text = await (await fetch("/sample-guests.csv")).blob();
    await loadSheet(new File([text], "sample-guests.csv", { type: "text/csv" }));
  };

  const parseRules = async (text = ruleText) => {
    if (!text.trim()) return;
    await run("Reading your rules", async () => {
      const out = await api<{ rules: Rule[]; issues: Issue[]; engine: string }>("parse_rules", { event, text, mode: "rules" });
      setRules((r) => [...r, ...out.rules]); setIssues(out.issues); setEngine(out.engine);
      if (!out.issues.length) setRuleText("");
    });
  };
  const removeRule = (i: number) => setRules((r) => r.filter((_, k) => k !== i));

  const record = (label: string, plan: Plan, ev: SeatEvent, moved = 0) =>
    setVersions((v) => [...v, { label, plan, event: ev, moved }]);

  type SeatOut = {
    status: "seated" | "no_plan"; assignment?: Plan; verify?: VerifyOut; reasons?: string[]; fixes?: Fix[];
  };
  const noPlan = (out: SeatOut) => {
    setSolveInfo(null);
    setFixes({ feasible: false, reasons: out.reasons ?? [], fixes: out.fixes ?? [] });
  };

  const seat = async () => {
    await run("Seating the guests", async () => {
      setFixes(null);
      const out = await api<SeatOut>("seat", { event_id: eventId(), event });
      if (out.status !== "seated" || !out.assignment || !out.verify) {
        noPlan(out);
        setStep(3);
        return;
      }
      setSolveInfo(null);
      record("First plan", out.assignment, event);
      setVerify(out.verify);
      setRobust({});
      setStep(3);
    });
  };

  const acceptFix = async (fix: Fix) => {
    await run("Applying the fix", async () => {
      const ev = applyFix(event, fix);
      setTables(ev.tables);
      const out = await api<SeatOut>("seat", { event_id: eventId(), event: ev });
      if (out.status !== "seated" || !out.assignment || !out.verify) {
        noPlan(out);
        return;
      }
      setFixes(null); setSolveInfo(null);
      record(`Applied: ${fix.text}`, out.assignment, ev);
      setVerify(out.verify);
    });
  };

  const adopt = async (label: string, ev: SeatEvent, plan: Plan, moved: number) => {
    record(label, plan, ev, moved);
    setTables(ev.tables); setGuests(ev.guests); setRules(ev.rules);
    setVerify(await api<VerifyOut>("verify", { event: ev, plan }));
  };

  const chat = async (text: string) => {
    return await run("Making the change", async () => {
      if (!current) return;
      const out = await api<{
        applied: { source: string; moved_families: number; moved_guests: number }[];
        message?: string; event?: SeatEvent; plan?: Plan; engine: string;
        refused?: { source: string; reasons: string[]; issues: Issue[] };
      }>("chat", { event: current.event, plan: current.plan, text });
      if (out.applied.length && out.event && out.plan) {
        const moved = out.applied.reduce((n, a) => n + a.moved_guests, 0);
        await adopt(text, out.event, out.plan, moved);
        setRobust((r) => ({ before: r.before, after: r.after }));
      }
      return out;
    });
  };

  const lateRsvp = async (family: string, adults: number, elders: number, chairs: number) => {
    return await run("Fitting the late family", async () => {
      if (!current) return;
      const n = guests.filter((g) => g.party_id.startsWith("PL")).length;
      const pid = `PL${String(new Set(guests.filter((g) => g.party_id.startsWith("PL")).map((g) => g.party_id)).size + 1).padStart(3, "0")}`;
      const mk = (i: number, ag: Guest["age_group"], wc: boolean): Guest => ({
        id: `L${String(n + i + 1).padStart(4, "0")}`, name: `${["Asha", "Dev", "Mira", "Kabir", "Tara", "Ishan", "Neel", "Riya"][i % 8]} ${family || "Late"}`,
        party_id: pid, age_group: ag, wheelchair: wc,
      });
      const added: Guest[] = [
        ...Array.from({ length: adults }, (_, i) => mk(i, "adult", false)),
        ...Array.from({ length: elders }, (_, i) => mk(adults + i, "elder", false)),
        ...Array.from({ length: chairs }, (_, i) => mk(adults + elders + i, "adult", true)),
      ];
      if (!added.length) throw new Error("Add at least one guest.");
      const out = await api<{
        status: "seated" | "no_plan"; tier?: string; moved_guests?: number; assignment?: Plan; event?: SeatEvent;
        reasons?: string[]; fixes?: Fix[];
      }>("late", { event_id: eventId(), event: current.event, plan: current.plan, new_guests: added });
      if (out.status === "seated" && out.assignment && out.event) {
        const moved = out.moved_guests ?? 0;
        await adopt(`${family || "Late"} family RSVPs (${added.length})`, out.event, out.assignment, moved);
        setFixes(null); setSolveInfo(null); setRobust((r) => ({ before: r.before, after: r.after }));
        return { tier: out.tier ?? "pin_all", moved, size: added.length };
      }
      const ev = current.event.guests ? { ...current.event, guests: [...current.event.guests, ...added] } : current.event;
      noPlan({ status: "no_plan", reasons: out.reasons, fixes: out.fixes });
      setTables(ev.tables); setGuests(ev.guests);
      return { tier: "none", moved: 0, size: added.length };
    });
  };

  const checkRobustness = async () => {
    await run("Simulating 50 late RSVPs", async () => {
      if (!current) return;
      const r = await api<Robust>("robustness", { event_id: eventId(), event: current.event, plan: current.plan, batches: 5, k: 10 });
      setRobust((x) => ({ ...x, current: r, before: x.before ?? r }));
    });
  };

  const makeProof = async () => {
    await run("Making the plan RSVP-proof (about 30 seconds)", async () => {
      if (!current) return;
      let before = robust.before;
      if (!before) {
        before = await api<Robust>("robustness", { event_id: eventId(), event: current.event, plan: current.plan, batches: 5, k: 10 });
      }
      const out = await api<SeatOut>("seat", { event_id: eventId(), event: current.event, robust: true });
      if (out.status !== "seated" || !out.assignment || !out.verify) throw new Error(out.reasons?.[0] ?? "No plan found.");
      const plan = out.assignment;
      const moved = Object.entries(plan).filter(([p, t]) => current.plan[p] !== t).length;
      record("RSVP-proof plan", plan, current.event, moved);
      setVerify(out.verify);
      const after = await api<Robust>("robustness", { event_id: eventId(), event: current.event, plan, batches: 5, k: 10 });
      setRobust({ before, after, current: after });
    });
  };

  const undo = async () => {
    if (versions.length < 2) return;
    const prev = versions[versions.length - 2];
    setVersions((v) => v.slice(0, -1));
    setTables(prev.event.tables); setGuests(prev.event.guests); setRules(prev.event.rules);
    setVerify(await api<VerifyOut>("verify", { event: prev.event, plan: prev.plan }));
    setRobust((r) => ({ before: r.before, after: r.after }));
  };

  const changedTables = useMemo(() => {
    const set = new Set<string>();
    if (versions.length >= 2) {
      const a = versions[versions.length - 2].plan;
      const b = versions[versions.length - 1].plan;
      for (const [p, t] of Object.entries(b)) if (a[p] && a[p] !== t) { set.add(t); set.add(a[p]); }
    }
    return set;
  }, [versions]);

  return {
    step, setStep, cards, layouts, layout, layoutId, pickLayout, tables, editTable, selectedTable, setSelectedTable,
    sheet, mapping, changeMapping, guests, editGuest, gaps, fileName, loadSheet, useSampleList, fams,
    ruleText, setRuleText, rules, issues, engine, parseRules, removeRule,
    versions, current, verify, solveInfo, fixes, robust, event, changedTables,
    seat, acceptFix, chat, lateRsvp, checkRobustness, makeProof, undo, busy, error, setError,
  };
}
export type Studio = ReturnType<typeof useStudio>;
