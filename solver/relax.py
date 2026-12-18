"""Closest-fix explanations: when no valid plan exists, find the cheapest change that makes one.

We solve a *relaxed* copy of the seating problem in which a few physical fixes are
optional and each has a cost. Minimising total cost gives the cheapest fix; excluding
that fix (and anything that merely adds to it) and re-solving gives the next cheapest.

Fixes on offer (all things a venue or the couple can actually do):
    accessible     make a table step-free accessible        cost 3
    chairs         squeeze 1-2 extra chairs onto a table     cost 2 each
    shield         put a heater / draught screen at a table  cost 4
    drop_together  let a "sit together" group split up       cost 1

Never offered: waiving a separation (the uncles), putting a wheelchair user at an
inaccessible table, or more than 2 extra chairs. Those are safety or hard limits.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from ortools.sat.python import cp_model

from domain import Event
from model import diagnose

COST = {"accessible": 3, "chairs": 2, "shield": 4, "drop_together": 1}
MAX_EXTRA_CHAIRS = 2


@dataclass(frozen=True)
class Action:
    kind: str  # accessible | chairs | shield | drop_together
    target: str  # table id, or "party,party,..." for drop_together
    amount: int = 1


@dataclass
class Fix:
    cost: int
    actions: list[Action]
    text: str

    def to_dict(self) -> dict:
        return {"cost": self.cost, "text": self.text,
                "actions": [{"kind": a.kind, "target": a.target, "amount": a.amount}
                            for a in self.actions]}


@dataclass
class FixResult:
    feasible: bool  # True if the event already has a valid plan (nothing to fix)
    reasons: list[str] = field(default_factory=list)
    fixes: list[Fix] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"feasible": self.feasible, "reasons": self.reasons,
                "fixes": [f.to_dict() for f in self.fixes]}


def apply_fix(event: Event, fix: Fix) -> Event:
    """A copy of the event with the fix applied, ready to solve again."""
    tables = {t.id: t for t in event.tables}
    together = [list(g) for g in event.together]
    for a in fix.actions:
        if a.kind == "accessible":
            tables[a.target] = replace(tables[a.target], accessible=True)
        elif a.kind == "chairs":
            tables[a.target] = replace(tables[a.target], capacity=tables[a.target].capacity + a.amount)
        elif a.kind == "shield":
            tables[a.target] = replace(tables[a.target], draught=False)
        elif a.kind == "drop_together":
            dropped = set(a.target.split(","))
            together = [g for g in together if set(g) != dropped]
    return Event(tables=[tables[t.id] for t in event.tables], guests=list(event.guests),
                 separate=list(event.separate), together=together, rules=list(event.rules))


def _names(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def _describe(actions: list[Action], event: Event) -> str:
    """Plain-English summary, grouped by kind so a big fix stays readable."""
    parts = []
    acc = sorted(a.target for a in actions if a.kind == "accessible")
    if acc:
        parts.append(f"make table{'s' if len(acc) > 1 else ''} {_names(acc)} step-free accessible")
    chairs = sorted((a for a in actions if a.kind == "chairs"), key=lambda a: a.target)
    if chairs:
        parts.append("add " + _names([f"{a.amount} chair{'s' if a.amount > 1 else ''} to table {a.target}"
                                      for a in chairs]))
    shield = sorted(a.target for a in actions if a.kind == "shield")
    if shield:
        parts.append(f"put a heater or draught screen at table{'s' if len(shield) > 1 else ''} "
                     f"{_names(shield)}")
    parties = event.parties()
    for a in actions:
        if a.kind == "drop_together":
            names = [parties[p].guests[0].name for p in a.target.split(",")]
            parts.append(f"let {' and '.join(names)} sit at different tables")
    text = ", and ".join(parts)
    return text[0].upper() + text[1:]


def suggest_fixes(event: Event, k: int = 3, time_limit: float = 3.0) -> FixResult:
    """The ``k`` cheapest sets of fixes that make the event solvable.

    ``time_limit`` is per fix. The solver rarely proves optimality here (weak bound),
    but measured on a 400-guest event the best cost is found within about 3 s.
    """
    guests = event.guest_by_id()
    for a, b in event.separate:
        if guests[a].party_id == guests[b].party_id:
            return FixResult(False, [
                f"{guests[a].name} and {guests[b].name} must be apart but are in the same "
                f"family group. Split the group first; no table change can fix that."])

    parties = event.parties()
    tables = event.tables
    m = cp_model.CpModel()

    # Fix literals, each paired with the action it stands for.
    lits: list[tuple[cp_model.IntVar, Action]] = []
    acc, shield, c1, c2 = {}, {}, {}, {}
    for t in tables:
        if not t.accessible:
            acc[t.id] = m.NewBoolVar(f"acc_{t.id}")
            lits.append((acc[t.id], Action("accessible", t.id)))
        if t.draught:
            shield[t.id] = m.NewBoolVar(f"shield_{t.id}")
            lits.append((shield[t.id], Action("shield", t.id)))
        c1[t.id] = m.NewBoolVar(f"chair1_{t.id}")
        c2[t.id] = m.NewBoolVar(f"chair2_{t.id}")
        m.AddImplication(c2[t.id], c1[t.id])
        lits.append((c1[t.id], Action("chairs", t.id)))
        lits.append((c2[t.id], Action("chairs", t.id)))
    drop = []
    for i, group in enumerate(event.together):
        d = m.NewBoolVar(f"drop_{i}")
        drop.append(d)
        lits.append((d, Action("drop_together", ",".join(group))))

    x = {}
    for p in parties.values():
        for t in tables:
            if p.seats <= t.capacity + MAX_EXTRA_CHAIRS:
                x[p.id, t.id] = m.NewBoolVar(f"x_{p.id}_{t.id}")
                if p.wheelchair and not t.accessible:
                    m.AddImplication(x[p.id, t.id], acc[t.id])
                if p.vulnerable and t.draught:
                    m.AddImplication(x[p.id, t.id], shield[t.id])

    def var(pid, tid):
        return x.get((pid, tid), 0)

    for p in parties.values():
        options = [x[p.id, t.id] for t in tables if (p.id, t.id) in x]
        if not options:
            return FixResult(False, [f"Family {p.id} ({p.seats} seats) is too big for any table, "
                                     f"even with {MAX_EXTRA_CHAIRS} extra chairs."])
        m.AddExactlyOne(options)
    for t in tables:
        m.Add(sum(p.seats * var(p.id, t.id) for p in parties.values())
              <= t.capacity + c1[t.id] + c2[t.id])
    for a, b in event.separate:
        pa, pb = guests[a].party_id, guests[b].party_id
        for t in tables:
            m.Add(var(pa, t.id) + var(pb, t.id) <= 1)
    for group, d in zip(event.together, drop):
        for pid in group[1:]:
            for t in tables:
                m.Add(var(group[0], t.id) == var(pid, t.id)).OnlyEnforceIf(d.Not())

    m.Minimize(sum(COST[a.kind] * lit for lit, a in lits))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_workers = 8

    result = FixResult(feasible=False, reasons=diagnose(event))
    for _ in range(k):
        status = solver.Solve(m)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            break
        chosen = [(lit, a) for lit, a in lits if solver.Value(lit)]
        if not chosen:
            return FixResult(feasible=True)  # already solvable, nothing to fix
        merged: dict[tuple[str, str], int] = {}
        for _, a in chosen:
            merged[a.kind, a.target] = merged.get((a.kind, a.target), 0) + a.amount
        actions = [Action(kind, target, amt) for (kind, target), amt in merged.items()]
        cost = sum(COST[a.kind] * a.amount for a in actions)
        result.fixes.append(Fix(cost, actions, _describe(actions, event)))
        # Exclude this fix and anything that only adds to it.
        m.Add(sum(lit for lit, _ in chosen) <= len(chosen) - 1)
    return result
