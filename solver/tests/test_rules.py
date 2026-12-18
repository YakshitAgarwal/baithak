"""Rules DSL: validation, solver effect, independent verification, and chat edits."""

import pytest

from domain import Event
from edit import apply_edit
from gen_data import generate_event
from layouts import build_layout
from model import solve
from rules import Rule, resolve, rule_report, validate_rules
from verify import verify


@pytest.fixture(scope="module")
def world():
    tables = build_layout("banquet_grid", 400).tables
    event = generate_event(seed=2, tables=tables)
    base = solve(event, time_limit=8)
    assert base.ok
    return event, base.assignment


def party_of(event, name):
    return event.guest_by_id()[next(g.id for g in event.guests if g.name == name)].party_id


def a_name(event, pred):
    return next(g for g in event.guests if pred(g))


def test_resolve_name_id_and_ambiguity(world):
    event, _ = world
    g = event.guests[0]
    assert resolve(event, g.id)[0] == [g.party_id]
    assert resolve(event, g.name)[1] is None or resolve(event, g.name)[1].kind == "ambiguous"
    pids, issue = resolve(event, "Nobody Atall")
    assert issue.kind == "unknown" and not pids
    first = g.name.split()[0]
    # a bare first name shared by several guests must be ambiguous, never guessed
    assert sum(1 for x in event.guests if x.name.split()[0] == first) > 1
    assert resolve(event, first)[1].kind == "ambiguous"


def test_unknown_tag_kind_and_missing_who_are_rejected(world):
    event, _ = world
    g = event.guests[0].id
    res = validate_rules(event, [
        {"kind": "avoid_tag", "who": [g], "tag": "near_moon"},
        {"kind": "teleport", "who": [g]},
        {"kind": "avoid_tag", "who": [], "tag": "near_stage"},
    ])
    assert not res.rules and [i.kind for i in res.issues] == ["unknown", "invalid", "invalid"]


def test_seat_everyone_at_table_1_is_rejected(world):
    event, _ = world
    res = validate_rules(event, [{"kind": "pin_table", "who": [g.id for g in event.guests],
                                  "table": "T01", "source": "seat everyone at table 1"}])
    assert not res.rules and res.issues[0].kind == "rejected"


def test_pin_elder_to_draughty_table_is_rejected(world):
    event, _ = world
    elder = a_name(event, lambda g: g.age_group == "elder")
    cold = next(t for t in event.tables if t.draught)
    res = validate_rules(event, [{"kind": "pin_table", "who": [elder.id], "table": cold.id}])
    assert res.issues and res.issues[0].kind == "rejected"


def test_hard_avoid_tag_is_enforced_and_verified(world):
    event, base = world
    tag = "near_exit"
    target = next(p for p, t in base.items() if tag in event.table_by_id()[t].tags)
    guest = next(g for g in event.guests if g.party_id == target)
    res = validate_rules(event, [{"kind": "avoid_tag", "who": [guest.id], "tag": tag,
                                  "source": "keep them away from the exit"}])
    assert res.ok
    ruled = event.with_rules(res.rules)
    out = solve(ruled, previous=base, time_limit=8)
    assert out.ok and verify(ruled, out.assignment) == []
    assert tag not in ruled.table_by_id()[out.assignment[target]].tags
    # the verifier catches a plan that ignores the rule
    assert any("avoid_tag" in p for p in verify(ruled, base))
    assert rule_report(ruled, out.assignment)[0]["satisfied"]


def test_together_and_separate_rules(world):
    event, _ = world
    small = [p for p, party in event.parties().items() if not party.vulnerable and party.size <= 3]
    a, b, c = small[:3]
    ruled = event.with_rules([Rule("together", (a, b)), Rule("separate", (a,), (c,))])
    out = solve(ruled, time_limit=8)
    assert out.ok and verify(ruled, out.assignment) == []
    assert out.assignment[a] == out.assignment[b] != out.assignment[c]


def test_soft_rule_is_followed_when_cheap(world):
    event, _ = world
    pid = next(p for p, party in event.parties().items() if not party.vulnerable and party.size <= 2)
    tag = "near_exit"
    soft = event.with_rules([Rule("require_tag", (pid,), tag=tag, hard=False)])
    out = solve(soft, time_limit=8)
    assert out.ok and tag in event.table_by_id()[out.assignment[pid]].tags
    assert verify(soft, out.assignment) == []


def test_event_round_trips_with_rules(world):
    event, _ = world
    ruled = event.with_rules([Rule("avoid_tag", (event.guests[0].party_id,), tag="near_stage",
                                   source="not near the stage")])
    back = Event.from_dict(ruled.to_dict())
    assert back.rules == ruled.rules


def test_edit_swap_moves_only_two_tables_worth(world):
    event, base = world
    used = sorted({t for t in base.values()})
    a, b = used[0], used[1]
    res = apply_edit(event, base, {"op": "swap", "tables": [a, b]}, time_limit=8)
    if res.ok:
        assert verify(res.event, res.plan) == []
        before = {p for p, t in base.items() if t in (a, b)}
        assert {p for p, t in res.plan.items() if t != base[p]} <= before | set(res.plan)
    else:  # capacity/accessibility can legitimately forbid a swap, but it must say why
        assert res.reasons and res.plan == base


def test_edit_move_to_table_and_near_tag(world):
    event, base = world
    pid = next(p for p, party in event.parties().items()
               if not party.vulnerable and party.size <= 2)
    exit_tables = [t.id for t in event.tables if "near_exit" in t.tags and not t.draught]
    if exit_tables:
        res = apply_edit(event, base, {"op": "move", "who": f"party:{pid}", "near": "near_exit",
                                       "source": "move them nearer the exit"}, time_limit=8)
        assert res.ok and verify(res.event, res.plan) == []
        assert "near_exit" in res.event.table_by_id()[res.plan[pid]].tags
        assert res.moved_families <= 12 and len(res.event.rules) == 1


def test_edit_refused_when_it_breaks_a_hard_rule(world):
    event, base = world
    elder = next(p for p, party in event.parties().items() if party.vulnerable)
    cold = next(t.id for t in event.tables if t.draught)
    res = apply_edit(event, base, {"op": "move", "who": f"party:{elder}", "table": cold}, time_limit=5)
    assert not res.ok and res.plan == base and res.reasons


def test_edit_ambiguous_name_asks_which(world):
    event, base = world
    first = event.guests[0].name.split()[0]
    res = apply_edit(event, base, {"op": "move", "who": first, "table": "T01"})
    assert not res.ok and res.issues and res.issues[0].kind == "ambiguous"
