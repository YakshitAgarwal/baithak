import random

import pytest

from domain import Event, Guest, Table
from gen_data import generate_event
from model import solve, solve_robust
from simulate import absorbs, robustness, sample_scenario
from verify import verify


@pytest.fixture(scope="module")
def event():
    return generate_event(seed=1)


def test_scenarios_are_deterministic_and_well_formed(event):
    a = sample_scenario(event, random.Random(5))
    b = sample_scenario(event, random.Random(5))
    assert [[g.id for g in f] for f in a] == [[g.id for g in f] for f in b]

    existing = {g.id for g in event.guests}
    new_ids = [g.id for fam in a for g in fam]
    assert a and all(a)
    assert len(new_ids) == len(set(new_ids))  # unique among themselves
    assert not existing & set(new_ids)  # and against the wedding
    parties = {fam[0].party_id for fam in a}
    assert len(parties) == len(a)  # one party id per late family
    assert not parties & {g.party_id for g in event.guests}


def test_absorbs_when_there_is_room_and_not_when_full():
    tables = [Table("T1", 4, 9), Table("T2", 4, 5)]
    guests = [Guest("A", "A", "P1"), Guest("B", "B", "P1")]
    ev = Event(tables, guests)
    plan = {"P1": "T1"}
    two = [[Guest("C", "C", "PN"), Guest("D", "D", "PN")]]
    five = [[Guest(f"X{i}", "X", "PX") for i in range(5)]]
    assert absorbs(ev, plan, two)  # fits at T2 (or beside P1) with nobody moving
    assert not absorbs(ev, plan, five)  # no table has 5 free seats


def test_robustness_reports_a_rate_and_is_repeatable(event):
    plan = solve(event, time_limit=20).assignment
    r1 = robustness(event, plan, k=10, seed=3)
    r2 = robustness(event, plan, k=10, seed=3)
    assert r1 == r2
    assert r1["scenarios"] == 10 and 0 <= r1["rate"] <= 1
    assert r1["absorbed"] == round(r1["rate"] * 10)


@pytest.mark.slow
def test_slack_shaping_beats_the_baseline(event):
    base = solve(event, time_limit=20)
    shaped = solve_robust(event)
    assert shaped.ok and verify(event, shaped.assignment) == []
    base_rate = robustness(event, base.assignment, k=40, seed=101)["rate"]
    shaped_rate = robustness(event, shaped.assignment, k=40, seed=101)["rate"]
    assert shaped_rate >= base_rate + 0.08, (base_rate, shaped_rate)
