"""Does shaping free seats make a plan survive more late RSVPs?

    .venv/bin/python bench_robustness.py                 # 3 seeds, 100 scenarios
    .venv/bin/python bench_robustness.py --seeds 5 --k 60 --weights 0 5 20 60
"""

from __future__ import annotations

import argparse
import time

from gen_data import generate_event
from model import Weights, solve
from simulate import robustness
from verify import summarize, verify


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--k", type=int, default=100, help="late-RSVP scenarios per plan")
    ap.add_argument("--weights", type=int, nargs="+", default=[0, 10, 40])
    args = ap.parse_args()

    print(f"{'seed':>4} {'slack':>5} | {'survives':>9} | {'elder':>5} {'all':>5} {'cold':>4} | secs")
    for seed in range(args.seeds):
        ev = generate_event(seed)
        for w in args.weights:
            t0 = time.monotonic()
            plan = solve(ev, weights=Weights(slack=w), time_limit=30)
            assert plan.ok and not verify(ev, plan.assignment)
            rob = robustness(ev, plan.assignment, k=args.k, seed=100 + seed)
            s = summarize(ev, plan.assignment)
            print(f"{seed:>4} {w:>5} | {rob['rate']:>8.0%} | "
                  f"{s['avg_warmth']['elder']:>5.2f} {s['avg_warmth']['all']:>5.2f} "
                  f"{s['coldest_table_used']:>4} | {time.monotonic() - t0:.0f}")


if __name__ == "__main__":
    main()
