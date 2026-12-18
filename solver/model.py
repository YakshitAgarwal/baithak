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
from rules import SOFT_WEIGHT, WARM_WEIGHT, separate_pairs, tagged_tables


@dataclass(frozen=True)
class Weights:
    warmth: int = 1  # per need-point per warmth-point
    floor: int = 400  # per warmth-point of the coldest used table
    move: int = 60  # per guest moved from the previous plan
    slack: int = 0  # per table that keeps room for a late family (0 = off)


# A table "can absorb" a late family of size k if it has >= k free seats.
SLACK_STEPS = (2, 3, 4, 5, 6)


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


ROBUST_SLACK = 40  # measured: ~+15 points of late-RSVP survival for ~0.2 elder warmth
ROBUST_TIME_LIMIT = 15.0  # measured: below ~12 s the slack solve is unreliable


def solve_robust(event: Event, slack: int = ROBUST_SLACK, time_limit: float = ROBUST_TIME_LIMIT,
                 **kwargs) -> SolveResult:
    """RSVP-proof plan: solve normally, then re-solve with slack shaping, warm-started.

    The slack objective has a loose bound, so the solver keeps searching until the
    time limit; the warm start guarantees we never end up worse than the baseline.
    """
    base = solve(event, time_limit=time_limit, **kwargs)
    if not base.ok:
        return base
    shaped = solve(event, weights=Weights(slack=slack), time_limit=time_limit,
                   hint=base.assignment, **kwargs)
    return shaped if shaped.ok else base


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


def warmth_of_party(party, tables, var):
    return sum(t.warmth * var(party.id, t.id) for t in tables)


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
          seed: int = 0, workers: int = 8, gap: float = 0.005,
          hint: Plan | None = None) -> SolveResult:
    """Solve the seating problem.

    ``previous`` is an earlier plan (party -> table). Parties in ``pinned`` must
    stay where they were; everyone else may move, at ``weights.move`` per guest.
    ``hint`` is an optional starting plan to speed the search (it is not enforced).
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
    load = {t.id: sum(p.seats * var(p.id, t.id) for p in parties.values()) for t in tables}
    for t in tables:
        m.Add(load[t.id] <= t.capacity)

    guests = event.guest_by_id()
    for a, b in event.separate:
        pa, pb = guests[a].party_id, guests[b].party_id
        for t in tables:
            m.Add(var(pa, t.id) + var(pb, t.id) <= 1)

    for group in event.together:
        for pid in group[1:]:
            for t in tables:
                m.Add(var(group[0], t.id) == var(pid, t.id))

    # Validated plain-English rules: hard ones are constraints, soft ones score points.
    soft_total = 0
    for r in event.rules:
        if r.kind == "separate":
            for pa, pb in separate_pairs(r):
                for t in tables:
                    m.Add(var(pa, t.id) + var(pb, t.id) <= 1)
        elif r.kind == "together":
            for pid in r.who[1:]:
                for t in tables:
                    m.Add(var(r.who[0], t.id) == var(pid, t.id))
        elif r.kind == "prefer_warm":
            soft_total += WARM_WEIGHT * sum(
                parties[p].size * warmth_of_party(parties[p], tables, var) for p in r.who)
        else:  # avoid_tag, require_tag, pin_table: "good" tables are where the rule holds
            good = ({r.table} if r.kind == "pin_table" else tagged_tables(event, r.tag))
            if r.kind == "avoid_tag":
                good = {t.id for t in tables} - good
            for pid in r.who:
                in_good = sum(var(pid, t) for t in good)
                if r.hard:
                    m.Add(in_good == 1)
                else:
                    soft_total += SOFT_WEIGHT * parties[pid].size * in_good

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

    # RSVP-proofing: reward tables that keep enough free seats for a late family.
    slack_total = 0
    if weights.slack:
        for t in tables:
            if t.draught:
                continue  # free seats there can't take an elder or wheelchair family
            for k in SLACK_STEPS:
                if k <= t.capacity:
                    fits = m.NewBoolVar(f"fits_{t.id}_{k}")
                    m.Add(t.capacity - load[t.id] >= k).OnlyEnforceIf(fits)
                    slack_total += (2 if t.accessible else 1) * fits

    m.Maximize(weights.warmth * warmth_total + weights.floor * floor
               + weights.slack * slack_total + soft_total - weights.move * moved_cost)

    # Warm start: tell the solver a known-good plan (the hint, else the previous plan).
    start = hint or previous
    for pid, tid in start.items():
        if pid in parties:
            for t in tables:
                if (pid, t.id) in x:
                    m.AddHint(x[pid, t.id], 1 if t.id == tid else 0)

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
