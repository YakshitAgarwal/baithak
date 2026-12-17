"""CP-SAT seating model.

One boolean per (party, table) pair that is *allowed* by the hard rules, so rule
violations are not just penalised, they cannot be expressed at all.

Hard rules:
  * every party sits at exactly one table
  * table capacity (a wheelchair user takes 2 seats)
  * wheelchair parties only at accessible tables
  * parties with an elder or wheelchair user never at a draughty table
  * separated guests (the two uncles) never share a table
  * "together" groups share a table

Objective (maximise):
  * need-weighted warmth: elders, wheelchair users and children get first claim
    on the warm tables
  * a fairness floor: raise the warmth of the coldest table anyone sits at, so
    nobody is dumped in the worst spot while there is spare room elsewhere
  * minus a penalty per guest who moves away from a previous plan (late RSVPs)
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from ortools.sat.python import cp_model

from domain import Event, Plan


@dataclass(frozen=True)
class Weights:
    warmth: int = 1  # per need-point per warmth-point
    floor: int = 400  # per warmth-point of the coldest used table
    move: int = 60  # per guest moved from the previous plan


@dataclass
class SolveResult:
    status: str  # optimal | feasible | infeasible | timeout
    assignment: Plan = field(default_factory=dict)
    objective: float | None = None
    moved_guests: int = 0
    reasons: list[str] = field(default_factory=list)
    wall_time: float = 0.0

    @property
    def ok(self) -> bool:
        return self.status in ("optimal", "feasible")

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "assignment": self.assignment,
            "objective": self.objective,
            "moved_guests": self.moved_guests,
            "reasons": self.reasons,
            "wall_time": round(self.wall_time, 3),
        }


def diagnose(event: Event) -> list[str]:
    """Cheap pre-checks that explain *why* a plan cannot exist, in plain words."""
    reasons: list[str] = []
    parties = event.parties()
    guests = event.guest_by_id()
    tables = event.tables

    for a, b in event.separate:
        if guests[a].party_id == guests[b].party_id:
            reasons.append(
                f"{guests[a].name} and {guests[b].name} must be apart but are in the "
                f"same family group ({guests[a].party_id}). Split the group first.")

    total_cap = sum(t.capacity for t in tables)
    total_seats = sum(p.seats for p in parties.values())
    if total_seats > total_cap:
        reasons.append(f"Guests need {total_seats} seats (wheelchair spaces included) "
                       f"but the tables only have {total_cap}.")

    acc_cap = sum(t.capacity for t in tables if t.accessible)
    acc_need = sum(p.seats for p in parties.values() if p.wheelchair)
    if acc_need > acc_cap:
        n = sum(1 for g in event.guests if g.wheelchair)
        reasons.append(f"{n} wheelchair users (with their families, who sit together) need "
                       f"{acc_need} seats at accessible tables, but accessible tables "
                       f"only have {acc_cap}.")

    calm_cap = sum(t.capacity for t in tables if not t.draught)
    calm_need = sum(p.seats for p in parties.values() if p.vulnerable)
    if calm_need > calm_cap:
        reasons.append(f"Elders and wheelchair users need {calm_need} seats away from the "
                       f"draught, but only {calm_cap} exist.")

    for p in parties.values():
        if not _allowed_tables(p, tables):
            who = "an elder or wheelchair user" if p.vulnerable else "this group"
            reasons.append(f"Party {p.id} ({p.size} guests, {p.seats} seats, includes {who}) "
                           f"fits at no table.")
    return reasons


def _allowed_tables(party, tables) -> list:
    return [
        t for t in tables
        if party.seats <= t.capacity
        and (t.accessible or not party.wheelchair)
        and (not t.draught or not party.vulnerable)
    ]


def solve(event: Event, previous: Plan | None = None,
          pinned: frozenset[str] | set[str] = frozenset(),
          weights: Weights = Weights(), time_limit: float = 20.0,
          seed: int = 0, workers: int = 8, gap: float = 0.005) -> SolveResult:
    """Solve the seating problem.

    ``previous`` is an earlier plan (party -> table). Parties in ``pinned`` must
    stay where they were; everyone else may move, at ``weights.move`` per guest.
    """
    started = time.monotonic()
    previous = previous or {}
    reasons = diagnose(event)
    if reasons:
        return SolveResult("infeasible", reasons=reasons, wall_time=time.monotonic() - started)

    parties = event.parties()
    tables = event.tables
    table_ids = {t.id: t for t in tables}
    m = cp_model.CpModel()
    zero = m.NewConstant(0)

    x: dict[tuple[str, str], cp_model.IntVar] = {}
    for p in parties.values():
        for t in _allowed_tables(p, tables):
            x[p.id, t.id] = m.NewBoolVar(f"x_{p.id}_{t.id}")

    def var(pid: str, tid: str):
        return x.get((pid, tid), zero)

    for p in parties.values():
        m.AddExactlyOne(x[p.id, t.id] for t in tables if (p.id, t.id) in x)
    for t in tables:
        m.Add(sum(p.seats * var(p.id, t.id) for p in parties.values()) <= t.capacity)

    guests = event.guest_by_id()
    for a, b in event.separate:
        pa, pb = guests[a].party_id, guests[b].party_id
        for t in tables:
            m.Add(var(pa, t.id) + var(pb, t.id) <= 1)

    for group in event.together:
        for pid in group[1:]:
            for t in tables:
                m.Add(var(group[0], t.id) == var(pid, t.id))

    for pid in pinned:
        if pid in previous and pid in parties:
            m.Add(var(pid, previous[pid]) == 1)

    # Objective
    warmth_of = {p.id: sum(t.warmth * var(p.id, t.id) for t in tables) for p in parties.values()}
    warmth_total = sum(p.need * warmth_of[p.id] for p in parties.values())
    floor = m.NewIntVar(0, max(t.warmth for t in tables), "floor")
    for p in parties.values():
        m.Add(floor <= warmth_of[p.id])

    moved_cost = 0
    for pid, tid in previous.items():
        if pid in parties and tid in table_ids:
            stay = var(pid, tid)
            moved_cost += parties[pid].size * (1 - stay)
            m.AddHint(stay, 1)

    m.Maximize(weights.warmth * warmth_total + weights.floor * floor - weights.move * moved_cost)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_workers = workers
    solver.parameters.random_seed = seed
    solver.parameters.relative_gap_limit = gap
    code = solver.Solve(m)
    elapsed = time.monotonic() - started

    if code in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        plan = {
            p.id: next(t.id for t in tables if (p.id, t.id) in x and solver.Value(x[p.id, t.id]))
            for p in parties.values()
        }
        moved = sum(parties[pid].size for pid, tid in previous.items()
                    if pid in plan and plan[pid] != tid)
        return SolveResult("optimal" if code == cp_model.OPTIMAL else "feasible", plan,
                           solver.ObjectiveValue(), moved, [], elapsed)
    if code == cp_model.INFEASIBLE:
        why = ["The pinned seating leaves no valid way to place everyone."] if pinned else [
            "The rules together cannot be satisfied (for example a family that is too "
            "large for any permitted table, or conflicting separation rules)."]
        return SolveResult("infeasible", reasons=why, wall_time=elapsed)
    return SolveResult("timeout", reasons=["No plan found within the time limit."], wall_time=elapsed)
