"""Monte Carlo test of how well a plan survives late RSVPs.

A scenario is a handful of late families. A plan "absorbs" a scenario when every
existing family stays exactly where it is and the newcomers still get valid seats.
The score is the share of scenarios absorbed: "survives 94% of simulated late RSVPs".

Scenarios are independent, so ``robustness`` can be split into batches, which is
what the Step Functions Map state does in the cloud.
"""

from __future__ import annotations

import math
import random

from domain import Event, Guest, Plan
from gen_data import PARTY_SIZE_WEIGHTS, PARTY_SIZES, make_rsvp_party
from model import Weights, solve

P_ELDER_FAMILY = 0.15
P_WHEELCHAIR_FAMILY = 0.04


def _poisson(rng: random.Random, lam: float) -> int:
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def sample_scenario(event: Event, rng: random.Random, mean_families: float = 3.0) -> list[list[Guest]]:
    """A list of late families (each a list of Guests), ids unique within the event."""
    families: list[list[Guest]] = []
    grown = event
    for _ in range(max(1, _poisson(rng, mean_families))):
        size = rng.choices(PARTY_SIZES, PARTY_SIZE_WEIGHTS)[0]
        elder = 1 if size >= 2 and rng.random() < P_ELDER_FAMILY else 0
        chair = 1 if rng.random() < P_WHEELCHAIR_FAMILY else 0
        fam = make_rsvp_party(grown, size=size, seed=rng.randrange(10**9),
                              elders=elder, wheelchairs=chair)
        families.append(fam)
        grown = grown.with_guests(fam)
    return families


def absorbs(event: Event, plan: Plan, families: list[list[Guest]],
            time_limit: float = 5.0) -> bool:
    """True if the late families fit with every existing family staying put."""
    grown = event
    for fam in families:
        grown = grown.with_guests(fam)
    result = solve(grown, previous=plan, pinned=set(plan), weights=Weights(),
                   time_limit=time_limit, workers=4)
    return result.ok


def robustness(event: Event, plan: Plan, k: int = 100, seed: int = 0,
               time_limit: float = 5.0) -> dict:
    rng = random.Random(seed)
    scenarios = [sample_scenario(event, rng) for _ in range(k)]
    hits = sum(absorbs(event, plan, s, time_limit) for s in scenarios)
    return {"scenarios": k, "absorbed": hits, "rate": hits / k}
