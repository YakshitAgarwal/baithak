import "server-only";
import type { Fix, Guest, Plan, SeatEvent, SolveOut, VerifyOut } from "./types";
import { BackendError, invoke, runMachine, machinesOn } from "./backend";

/**
 * The three flows. In AWS mode each is a Step Functions state machine (infra/). Locally they
 * run the same steps by calling the functions one by one, so the app behaves the same either way.
 */
export type SeatOut =
  | { status: "seated"; assignment: Plan; verify: VerifyOut }
  | { status: "no_plan"; reasons: string[]; fixes: Fix[] }
  | { status: "needs_review"; issues: unknown[]; rules: unknown[] };

export type LateOut =
  | { status: "seated"; tier: string; moved_guests: number; assignment: Plan; event: SeatEvent }
  | { status: "no_plan"; reasons: string[]; fixes: Fix[] };

const solved = (s: SolveOut) => s.status === "optimal" || s.status === "feasible";

export async function seat(input: { event_id: string; event: SeatEvent; robust?: boolean }): Promise<SeatOut> {
  if (machinesOn()) return runMachine<SeatOut>("plan", input);
  const out = await invoke<SolveOut>("solve", input.robust ? { event: input.event, robust: true } : { event: input.event, time_limit: 20 });
  if (!solved(out)) {
    const f = await invoke<{ fixes: Fix[] }>("suggest_fixes", { event: input.event, k: 3 });
    return { status: "no_plan", reasons: out.reasons, fixes: f.fixes };
  }
  const verify = await invoke<VerifyOut>("verify", { event: input.event, plan: out.assignment });
  if (!verify.ok) throw new BackendError("PlanFailedVerification", "The plan did not pass the independent check.", 500);
  return { status: "seated", assignment: out.assignment, verify };
}

export async function late(input: { event_id: string; event: SeatEvent; plan: Plan; new_guests: Guest[] }): Promise<LateOut> {
  if (machinesOn()) return runMachine<LateOut>("late-rsvp", input);
  let last: (SolveOut & { event: SeatEvent }) | null = null;
  for (const tier of ["pin_all", "pin_vulnerable", "free_all"]) {
    last = await invoke<SolveOut & { event: SeatEvent }>("solve", {
      event: input.event, previous: input.plan, new_guests: input.new_guests, tier, time_limit: 15,
    });
    if (solved(last)) return { status: "seated", tier, moved_guests: last.moved_guests, assignment: last.assignment, event: last.event };
  }
  const f = await invoke<{ fixes: Fix[] }>("suggest_fixes", { event: last!.event, k: 3 });
  return { status: "no_plan", reasons: last!.reasons, fixes: f.fixes };
}

export async function robustness(input: { event_id: string; event: SeatEvent; plan: Plan; batches?: number; k?: number }) {
  if (machinesOn()) return runMachine<{ scenarios: number; absorbed: number; rate: number }>("robustness", input);
  const n = Math.min(Math.max(Number(input.batches ?? 5), 1), 10);
  const results = await Promise.all(
    Array.from({ length: n }, (_, i) =>
      invoke("simulate", { event: input.event, plan: input.plan, k: Number(input.k ?? 10), seed: 1000 + i, time_limit: 3 }),
    ),
  );
  return invoke<{ scenarios: number; absorbed: number; rate: number }>("aggregate", { batches: results });
}
