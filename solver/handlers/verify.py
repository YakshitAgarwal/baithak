"""Independently check a plan. Input {"event", "plan"}; output ok, violations, summary, rules.

``ok`` is what a Step Functions Choice state branches on.
"""

from __future__ import annotations

from handlers._common import load_event, load_plan
from rules import rule_report
from verify import summarize, verify


def handler(payload: dict, context=None) -> dict:
    event = load_event(payload)
    plan = load_plan(payload)
    violations = verify(event, plan)
    out = {"ok": not violations, "violations": violations}
    if not violations:
        out["summary"] = summarize(event, plan)
        out["rules"] = rule_report(event, plan)
    return out
