import pytest

from domain import Event, Guest, Table
from gen_data import generate_event
from model import solve
from relax import apply_fix, suggest_fixes
from verify import verify

ALLOWED_KINDS = {"accessible", "chairs", "shield", "drop_together"}


def wheelchair_event():
    # 6 wheelchair users need 12 seats at accessible tables, T1 only has 10.
    tables = [Table("T1", 10, 9, accessible=True), Table("T2", 10, 5), Table("T3", 10, 4)]
    guests = [Guest(f"G{i}", f"Guest {i}", f"P{i}", wheelchair=True) for i in range(6)]
    return Event(tables, guests)


def assert_fix_works(event, fix):
    fixed = apply_fix(event, fix)
    result = solve(fixed, time_limit=20)
    assert result.ok, (fix.text, result.reasons)
    assert verify(fixed, result.assignment) == []


def test_cheapest_fix_for_too_many_wheelchairs():
    ev = wheelchair_event()
    assert not solve(ev).ok
    res = suggest_fixes(ev, k=3)
    assert not res.feasible
    assert res.reasons and "wheelchair" in res.reasons[0]
    assert len(res.fixes) >= 2
    best = res.fixes[0]
    assert best.cost == 3 and best.text.startswith("Make table T")  # cheaper than 2 chairs
    assert res.fixes[1].cost >= best.cost  # ranked cheapest first
    for fix in res.fixes:
        assert_fix_works(ev, fix)


def test_fixes_are_distinct_and_not_supersets():
    res = suggest_fixes(wheelchair_event(), k=3)
    sets = [frozenset((a.kind, a.target) for a in f.actions) for f in res.fixes]
    assert len(set(sets)) == len(sets)
    for i, a in enumerate(sets):
        for b in sets[:i]:
            assert not b < a  # no fix is just an earlier fix plus extras


def test_draught_shield_is_offered_for_elders():
    tables = [Table("T1", 4, 9), Table("T2", 4, 1, draught=True)]
    guests = [Guest(f"E{i}", f"Elder {i}", f"P{i}", age_group="elder") for i in range(6)]
    ev = Event(tables, guests)
    res = suggest_fixes(ev, k=3)
    kinds = {a.kind for f in res.fixes for a in f.actions}
    assert "shield" in kinds or "chairs" in kinds
    for fix in res.fixes:
        assert_fix_works(ev, fix)


def test_already_solvable_needs_no_fix():
    res = suggest_fixes(generate_event(0), k=3)
    assert res.feasible and res.fixes == []


def test_same_family_separation_is_unfixable_and_says_so():
    tables = [Table("T1", 10, 9), Table("T2", 10, 5)]
    guests = [Guest("A", "Raj", "P1"), Guest("B", "Vinod", "P1")]
    res = suggest_fixes(Event(tables, guests, separate=[("A", "B")]))
    assert not res.feasible and res.fixes == []
    assert "same family" in res.reasons[0]


def test_oversized_family_is_unfixable():
    tables = [Table("T1", 4, 9)]
    guests = [Guest(f"G{i}", f"G{i}", "P1") for i in range(9)]
    res = suggest_fixes(Event(tables, guests))
    assert res.fixes == [] and "too big" in res.reasons[0]


def test_together_group_can_be_dropped_as_a_cheap_fix():
    # Two families of 6 must sit together but tables hold 8 and 8.
    tables = [Table("T1", 8, 9), Table("T2", 8, 5)]
    guests = [Guest(f"A{i}", f"Sharma {i}", "PA") for i in range(6)] + \
             [Guest(f"B{i}", f"Verma {i}", "PB") for i in range(6)]
    ev = Event(tables, guests, together=[["PA", "PB"]])
    res = suggest_fixes(ev, k=3)
    assert res.fixes[0].cost == 1 and res.fixes[0].actions[0].kind == "drop_together"
    assert "different tables" in res.fixes[0].text
    for fix in res.fixes:
        assert_fix_works(ev, fix)


def test_real_scale_event_with_too_many_wheelchairs():
    ev = generate_event(seed=0, n_wheelchair=30)  # needs far more accessible seats
    assert not solve(ev).ok
    res = suggest_fixes(ev, k=3)
    assert res.fixes, res.reasons
    assert_fix_works(ev, res.fixes[0])


@pytest.mark.parametrize("seed", [0, 1])
def test_never_offers_unsafe_fixes(seed):
    res = suggest_fixes(generate_event(seed, n_wheelchair=25), k=3)
    for fix in res.fixes:
        assert {a.kind for a in fix.actions} <= ALLOWED_KINDS
        for a in fix.actions:
            if a.kind == "chairs":
                assert a.amount <= 2
