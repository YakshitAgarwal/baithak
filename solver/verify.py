"""Independent plan checker. Deliberately does NOT import ortools or the solver.

It re-derives every rule from the raw event so a bug in the model cannot hide
itself. Used by the tests and by the Verify Lambda in the Step Functions flow.
"""

from __future__ import annotations

from statistics import mean

from domain import Event, Plan
from rules import check_rule


def verify(event: Event, plan: Plan) -> list[str]:
    """Return a list of human-readable violations (empty means the plan is valid)."""
    problems: list[str] = []
    tables = event.table_by_id()
    parties = event.parties()
    guests = event.guest_by_id()

    for pid in parties:
        if pid not in plan:
            problems.append(f"Party {pid} has no table.")
    for pid, tid in plan.items():
        if pid not in parties:
            problems.append(f"Plan seats unknown party {pid}.")
        if tid not in tables:
            problems.append(f"Party {pid} is at unknown table {tid}.")
    if problems:
        return problems

    load: dict[str, int] = {t: 0 for t in tables}
    for pid, party in parties.items():
        t = tables[plan[pid]]
        load[t.id] += party.seats
        for g in party.guests:
            if g.wheelchair and not t.accessible:
                problems.append(f"{g.name} uses a wheelchair but {t.id} is not accessible.")
            if g.vulnerable and t.draught:
                problems.append(f"{g.name} ({g.age_group}) is at draughty table {t.id}.")

    for tid, used in load.items():
        if used > tables[tid].capacity:
            problems.append(f"Table {tid} is over capacity ({used}/{tables[tid].capacity} seats).")

    for a, b in event.separate:
        ta, tb = plan[guests[a].party_id], plan[guests[b].party_id]
        if ta == tb:
            problems.append(f"{guests[a].name} and {guests[b].name} must be apart but share {ta}.")

    for group in event.together:
        if len({plan[p] for p in group}) > 1:
            problems.append(f"Parties {group} must sit together but are split.")

    for r in event.rules:
        if r.hard and not check_rule(event, plan, r):
            said = f' (you said: "{r.source}")' if r.source else ""
            problems.append(f"Rule {r.kind} is broken{said}.")

    return problems


def summarize(event: Event, plan: Plan) -> dict:
    """Headline numbers for the UI and the demo."""
    tables = event.table_by_id()
    warmth = {g.id: tables[plan[g.party_id]].warmth for g in event.guests}
    by_group = {
        "elder": [warmth[g.id] for g in event.guests if g.age_group == "elder"],
        "wheelchair": [warmth[g.id] for g in event.guests if g.wheelchair],
        "child": [warmth[g.id] for g in event.guests if g.age_group == "child"],
        "all": list(warmth.values()),
    }
    used = {plan[g.party_id] for g in event.guests}
    return {
        "avg_warmth": {k: round(mean(v), 2) for k, v in by_group.items() if v},
        "coldest_table_used": min(tables[t].warmth for t in used),
        "tables_used": len(used),
    }
