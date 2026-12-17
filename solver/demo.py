"""Readable end-to-end demo of the seating solver (no AWS needed).

    .venv/bin/python demo.py                 # default wedding, family of 6 arrives
    .venv/bin/python demo.py --seed 3        # a different wedding
    .venv/bin/python demo.py --rsvp-size 5 --elders 1 --wheelchairs 1
    .venv/bin/python demo.py --wheelchairs-total 30   # force an impossible event
"""

from __future__ import annotations

import argparse

from domain import guest_assignment
from gen_data import generate_event, make_rsvp_party
from model import solve
from replan import add_rsvp
from verify import summarize, verify

RULE = "-" * 64


def heading(text: str) -> None:
    print(f"\n{text}\n{RULE}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--time-limit", type=float, default=30)
    ap.add_argument("--wheelchairs-total", type=int, default=12,
                    help="wheelchair users at the wedding (set high to see an infeasible case)")
    ap.add_argument("--rsvp-size", type=int, default=6, help="size of the late family")
    ap.add_argument("--elders", type=int, default=0, help="elders in the late family")
    ap.add_argument("--wheelchairs", type=int, default=0, help="wheelchair users in the late family")
    args = ap.parse_args()

    ev = generate_event(args.seed, n_wheelchair=args.wheelchairs_total)
    tables = ev.table_by_id()
    guests = ev.guest_by_id()

    heading("THE WEDDING")
    print(f"{len(ev.guests)} guests in {len(ev.parties())} family groups, {len(ev.tables)} tables")
    print(f"  elders {sum(g.age_group == 'elder' for g in ev.guests)}, "
          f"children {sum(g.age_group == 'child' for g in ev.guests)}, "
          f"wheelchair users {sum(g.wheelchair for g in ev.guests)}")
    print(f"  hot tables (warmth 9+): {sum(t.warmth >= 9 for t in ev.tables)}, "
          f"draughty: {sum(t.draught for t in ev.tables)}, "
          f"accessible: {sum(t.accessible for t in ev.tables)}")

    heading("STEP 1: SOLVE")
    result = solve(ev, time_limit=args.time_limit)
    print(f"status: {result.status} in {result.wall_time:.1f}s")
    if not result.ok:
        print("No plan possible. Why:")
        for r in result.reasons:
            print(f"  - {r}")
        return

    problems = verify(ev, result.assignment)
    print("independent check:", "PASSED, no rules broken" if not problems else problems)

    heading("STEP 2: THE RULES, CHECKED")
    seat = guest_assignment(ev, result.assignment)
    a, b = (guests[g] for g in ev.separate[0])
    print(f"uncles apart:   {a.name} -> {seat[a.id]}   |   {b.name} -> {seat[b.id]}")
    elders = [g for g in ev.guests if g.age_group == "elder"]
    print(f"grandparents:   {sum(not tables[seat[g.id]].draught for g in elders)}/{len(elders)} "
          f"away from the draught")
    chairs = [g for g in ev.guests if g.wheelchair]
    print(f"wheelchairs:    {sum(tables[seat[g.id]].accessible for g in chairs)}/{len(chairs)} "
          f"at accessible tables with space")

    heading("STEP 3: WHO GOT THE WARM TABLES (average warmth, 0-10)")
    avg = summarize(ev, result.assignment)["avg_warmth"]
    for group in ("elder", "wheelchair", "child", "all"):
        if group in avg:
            print(f"  {group:<11}{avg[group]:>5.1f}  {'#' * round(avg[group] * 3)}")

    heading(f"STEP 4: LATE RSVP, a family of {args.rsvp_size} arrives")
    family = make_rsvp_party(ev, size=args.rsvp_size, seed=7,
                             elders=args.elders, wheelchairs=args.wheelchairs)
    out = add_rsvp(ev, family, result.assignment, time_limit=args.time_limit)
    if not out.result.ok:
        print("Could not fit them. Why:")
        for r in out.result.reasons:
            print(f"  - {r}")
        return
    new_pid = family[0].party_id
    new_table = out.result.assignment[new_pid]
    t = tables[new_table]
    print(f"seated at {new_table} (warmth {t.warmth}"
          f"{', accessible' if t.accessible else ''}) in {out.result.wall_time:.1f}s")
    print(f"strategy: {out.tier}   (tried: {', '.join(out.tried)})")
    print(f"guests who had to move: {out.result.moved_guests} of {len(ev.guests)}")
    moved = [pid for pid, tid in result.assignment.items() if out.result.assignment[pid] != tid]
    for pid in moved[:8]:
        print(f"  {pid}: {result.assignment[pid]} -> {out.result.assignment[pid]}")
    if len(moved) > 8:
        print(f"  ... and {len(moved) - 8} more groups")
    problems = verify(out.event, out.result.assignment)
    print("independent check:", "PASSED, no rules broken" if not problems else problems)


if __name__ == "__main__":
    main()
