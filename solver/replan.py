"""Late-RSVP re-planning: absorb new guests while disturbing as few people as possible.

Tiers, tried in order until one works:
  1. pin_all        every existing family stays put; only the newcomers are placed
  2. pin_vulnerable families with elders / wheelchair users stay; the rest may move
  3. free_all       nobody is pinned, but moving still costs (weights.move)

The Step Functions ``RelaxAndRetry`` state follows the same ladder.
"""

from __future__ import annotations

from dataclasses import dataclass

from domain import Event, Guest, Plan
from model import SolveResult, Weights, solve

TIERS = ("pin_all", "pin_vulnerable", "free_all")


@dataclass
class ReplanResult:
    event: Event
    result: SolveResult
    tier: str | None  # which tier succeeded, None if none did
    tried: list[str]


def _pinned_for(tier: str, event: Event, previous: Plan) -> set[str]:
    parties = event.parties()
    existing = [pid for pid in previous if pid in parties]
    if tier == "pin_all":
        return set(existing)
    if tier == "pin_vulnerable":
        return {pid for pid in existing if parties[pid].vulnerable}
    return set()


def replan(event: Event, previous: Plan, weights: Weights = Weights(),
           time_limit: float = 15.0, seed: int = 0) -> ReplanResult:
    """Re-solve ``event`` (which already contains the new guests) from ``previous``."""
    tried: list[str] = []
    last: SolveResult | None = None
    for tier in TIERS:
        tried.append(tier)
        last = solve(event, previous=previous, pinned=_pinned_for(tier, event, previous),
                     weights=weights, time_limit=time_limit, seed=seed)
        if last.ok:
            return ReplanResult(event, last, tier, tried)
        if last.status == "infeasible" and tier == "free_all":
            break  # nothing left to relax
    assert last is not None
    return ReplanResult(event, last, None, tried)


def add_rsvp(event: Event, new_guests: list[Guest], previous: Plan,
             weights: Weights = Weights(), time_limit: float = 15.0,
             seed: int = 0) -> ReplanResult:
    """Convenience: add a late family and re-plan."""
    return replan(event.with_guests(new_guests), previous, weights, time_limit, seed)
