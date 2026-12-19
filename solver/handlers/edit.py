"""Apply one edit to a plan. Input {"event", "plan", "op"} -> EditResult as JSON."""

from __future__ import annotations

from dataclasses import asdict

from edit import apply_edit
from handlers._common import BadInput, load_event, load_plan, need


def handler(payload: dict, context=None) -> dict:
    event = load_event(payload)
    plan = load_plan(payload)
    op = need(payload, "op")
    if not isinstance(op, dict):
        raise BadInput("op must be an object.")
    res = apply_edit(event, plan, op, time_limit=float(payload.get("time_limit", 10.0)))
    return {"ok": res.ok, "event": res.event.to_dict(), "plan": res.plan,
            "moved_families": res.moved_families, "moved_guests": res.moved_guests,
            "reasons": res.reasons, "issues": [asdict(i) for i in res.issues]}
