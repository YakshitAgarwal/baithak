import { BackendError, invoke } from "@/lib/backend";
import type { Issue, Plan, SeatEvent } from "@/lib/types";

export const maxDuration = 60;

interface EditOut {
  ok: boolean;
  event: SeatEvent;
  plan: Plan;
  moved_families: number;
  moved_guests: number;
  reasons: string[];
  issues: Issue[];
}

/** "swap tables 3 and 7" -> parse into edit ops -> apply each in turn, stop at the first refusal. */
export async function POST(req: Request) {
  try {
    const { event, plan, text } = await req.json();
    const parsed = await invoke<{ ops: Record<string, unknown>[]; engine: string }>("parse_rules", {
      event, text, mode: "edit",
    });
    if (!parsed.ops.length) {
      return Response.json({
        applied: [], engine: parsed.engine,
        message: "I couldn't turn that into a change. Try “swap tables 3 and 7”, “move Uncle Raj to table 5” or “move Nani nearer the exit”.",
      });
    }
    let curEvent: SeatEvent = event;
    let curPlan: Plan = plan;
    const applied: { source: string; moved_families: number; moved_guests: number }[] = [];
    for (const op of parsed.ops) {
      const r = await invoke<EditOut>("edit", { event: curEvent, plan: curPlan, op });
      if (!r.ok) {
        return Response.json({
          applied, engine: parsed.engine, event: curEvent, plan: curPlan,
          refused: { source: String(op.source ?? ""), reasons: r.reasons, issues: r.issues },
        });
      }
      curEvent = r.event;
      curPlan = r.plan;
      applied.push({ source: String(op.source ?? ""), moved_families: r.moved_families, moved_guests: r.moved_guests });
    }
    return Response.json({ applied, engine: parsed.engine, event: curEvent, plan: curPlan });
  } catch (e) {
    const err = e instanceof BackendError ? e : new BackendError("Error", "Something went wrong.", 500);
    return Response.json({ error: err.message, type: err.type }, { status: err.status });
  }
}
