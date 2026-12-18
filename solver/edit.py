"""Chat edits ("swap tables 3 and 7", "move Nani nearer the exit") on an existing plan.

An edit becomes temporary pins (or, for "nearer X", a lasting tag rule), then the solver
re-plans from the current plan with the usual move penalty, so only a few families
shift. The result is verified; an edit that cannot be done is refused with a reason.

Ops (what the LLM produces, validated here):
  {"op": "swap", "tables": ["T03", "T07"]}
  {"op": "move", "who": "Nani", "table": "T05"}
  {"op": "move", "who": "Nani", "near": "near_exit"}
"""

from __future__ import annotations

from dataclasses import dataclass, field

from domain import Event, Plan
from model import SolveResult, Weights, solve
from rules import Issue, Rule, resolve
from verify import verify


@dataclass
class EditResult:
    ok: bool
    event: Event  # carries any lasting rule the edit added
    plan: Plan  # the new plan, or the old one if refused
    moved_families: int = 0
    moved_guests: int = 0
    reasons: list[str] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)


def _refuse(event: Event, plan: Plan, *reasons: str, issues: list[Issue] | None = None) -> EditResult:
    return EditResult(False, event, plan, reasons=list(reasons), issues=issues or [])


def apply_edit(event: Event, plan: Plan, op: dict, weights: Weights = Weights(),
               time_limit: float = 10.0, seed: int = 0) -> EditResult:
    tables = event.table_by_id()
    parties = event.parties()
    pins: list[Rule] = []  # temporary: only for this solve
    lasting: list[Rule] = []  # kept in event.rules
    source = str(op.get("source", ""))

    kind = op.get("op")
    if kind == "swap":
        pair = list(op.get("tables", []))
        if len(pair) != 2 or pair[0] == pair[1] or any(t not in tables for t in pair):
            return _refuse(event, plan, "A swap needs two different, existing tables.")
        a, b = pair
        for src, dst in ((a, b), (b, a)):
            movers = tuple(p for p, t in plan.items() if t == src)
            if movers:
                pins.append(Rule("pin_table", movers, table=dst, source=source))
    elif kind == "move":
        pids, issue = resolve(event, str(op.get("who", "")))
        if issue:
            return _refuse(event, plan, issue.problem, issues=[issue])
        if op.get("table"):
            if op["table"] not in tables:
                return _refuse(event, plan, f"No table '{op['table']}'.")
            pins.append(Rule("pin_table", tuple(pids), table=op["table"], source=source))
        elif op.get("near"):
            if not any(op["near"] in t.tags for t in event.tables):
                return _refuse(event, plan, f"No table is tagged '{op['near']}'.")
            lasting.append(Rule("require_tag", tuple(pids), tag=op["near"], source=source))
        else:
            return _refuse(event, plan, "Say where to move them: a table or a place like near_exit.")
    else:
        return _refuse(event, plan, f"Unknown edit '{kind}'.")

    trial = event.with_rules([*lasting, *pins])
    res: SolveResult = solve(trial, previous=plan, weights=weights,
                             time_limit=time_limit, seed=seed)
    if not res.ok:
        return _refuse(event, plan, "That change cannot be made without breaking a rule. "
                       "Nothing was changed.", *res.reasons)
    final = event.with_rules(lasting)  # pins are dropped; the plan itself holds the change
    problems = verify(final, res.assignment)
    if problems:  # never hand back an unchecked plan
        return _refuse(event, plan, *problems)
    families = sum(1 for p, t in res.assignment.items() if plan.get(p) not in (None, t))
    return EditResult(True, final, res.assignment, families, res.moved_guests)
