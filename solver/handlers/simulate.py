"""Score a plan against simulated late RSVPs. One call = one batch (a Map item).

``simulate`` input:  {"event", "plan", "k": 10, "seed": 0, "time_limit": 3}
                     output {"scenarios", "absorbed", "seed"}
``aggregate`` input: {"batches": [simulate outputs]}  output {"scenarios", "absorbed", "rate"}
Give each Map item a different seed so batches draw different scenarios.
"""

from __future__ import annotations

from handlers._common import BadInput, load_event, load_plan, need
from simulate import robustness


def handler(payload: dict, context=None) -> dict:
    event = load_event(payload)
    plan = load_plan(payload)
    k = int(payload.get("k", 10))
    if not 1 <= k <= 200:
        raise BadInput("k must be between 1 and 200.")
    seed = int(payload.get("seed", 0))
    r = robustness(event, plan, k=k, seed=seed, time_limit=float(payload.get("time_limit", 3.0)))
    return {"scenarios": r["scenarios"], "absorbed": r["absorbed"], "seed": seed}


def aggregate(payload: dict, context=None) -> dict:
    batches = need(payload, "batches")
    total = sum(int(b["scenarios"]) for b in batches)
    hit = sum(int(b["absorbed"]) for b in batches)
    return {"scenarios": total, "absorbed": hit, "rate": round(hit / total, 4) if total else 0.0}
