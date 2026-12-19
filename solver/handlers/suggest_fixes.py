"""Cheapest fixes for an event with no valid plan. Input {"event", "k": 3}; output FixResult."""

from __future__ import annotations

from handlers._common import BadInput, load_event
from relax import suggest_fixes


def handler(payload: dict, context=None) -> dict:
    event = load_event(payload)
    k = int(payload.get("k", 3))
    if not 1 <= k <= 5:
        raise BadInput("k must be between 1 and 5.")
    return suggest_fixes(event, k=k, time_limit=float(payload.get("time_limit", 3.0))).to_dict()
