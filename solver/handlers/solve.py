"""Solve a seating plan, or re-plan after a late RSVP.

Input:  {"event": {...},
         "previous": {party: table}?,      earlier plan (re-plan)
         "new_guests": [guest, ...]?,      late RSVP, added to the event first
         "tier": "pin_all|pin_vulnerable|free_all"?,   how much may move
         "robust": bool?,                  RSVP-proof plan (slower, ~30 s)
         "weights": {...}?, "time_limit": s?, "seed": n?}
Output: SolveResult fields plus "tier", and "event" when new guests were added.
"""

from __future__ import annotations

from handlers._common import BadInput, load_event, load_new_guests, load_plan, load_weights
from model import ROBUST_TIME_LIMIT, solve, solve_robust
from replan import TIERS, _pinned_for

DEFAULT_TIME_LIMIT = 20.0


def handler(payload: dict, context=None) -> dict:
    event = load_event(payload)
    new_guests = load_new_guests(payload)
    if new_guests:
        event = event.with_guests(new_guests)
    previous = load_plan(payload, "previous") if payload.get("previous") else {}
    tier = payload.get("tier")
    if tier is not None and tier not in TIERS:
        raise BadInput(f"Unknown tier '{tier}'. Use one of {', '.join(TIERS)}.")
    if tier and not previous:
        raise BadInput("A tier needs the 'previous' plan.")
    seed = int(payload.get("seed", 0))

    if payload.get("robust"):
        res = solve_robust(event, time_limit=float(payload.get("time_limit", ROBUST_TIME_LIMIT)),
                           seed=seed)
    else:
        res = solve(event, previous=previous,
                    pinned=_pinned_for(tier, event, previous) if tier else set(),
                    weights=load_weights(payload),
                    time_limit=float(payload.get("time_limit", DEFAULT_TIME_LIMIT)), seed=seed)
    out = res.to_dict()
    out["tier"] = tier
    if new_guests:
        out["event"] = event.to_dict()
    return out
