import pytest

from domain import Event, Guest, Table, guest_assignment
from gen_data import generate_event, make_rsvp_party
from model import diagnose, solve
from replan import add_rsvp
from verify import summarize, verify


@pytest.fixture(scope="module")
def event():
    return generate_event(seed=0)


@pytest.fixture(scope="module")
def solved(event):
    result = solve(event, time_limit=30)
    assert result.ok, result.reasons
    return result


# ---- generator -------------------------------------------------------------

def test_generator_matches_the_brief(event):
    assert len(event.guests) == 400
    assert sum(g.wheelchair for g in event.guests) == 12
    assert sum(g.age_group == "elder" for g in event.guests) == 30
    assert sum(t.draught for t in event.tables) == 6
    assert sum(t.accessible for t in event.tables) == 8
    by_id = event.guest_by_id()
    a, b = event.separate[0]
    assert {by_id[a].name.split()[0:2][1], by_id[b].name.split()[0:2][1]} == {"Raj", "Vinod"}
    assert by_id[a].party_id != by_id[b].party_id


def test_generator_is_deterministic():
    assert generate_event(3).to_dict() == generate_event(3).to_dict()


def test_event_round_trips_through_json():
    e = generate_event(1)
    assert Event.from_dict(e.to_dict()).to_dict() == e.to_dict()


# ---- the three headline rules ---------------------------------------------

def test_plan_has_no_violations(event, solved):
    assert verify(event, solved.assignment) == []


def test_uncles_are_at_separate_tables(event, solved):
    seat = guest_assignment(event, solved.assignment)
    a, b = event.separate[0]
    assert seat[a] != seat[b]


def test_grandparents_are_away_from_the_draught(event, solved):
    tables = event.table_by_id()
    seat = guest_assignment(event, solved.assignment)
    for g in event.guests:
        if g.age_group == "elder" or g.wheelchair:
            assert not tables[seat[g.id]].draught


def test_wheelchair_users_get_accessible_tables_with_space(event, solved):
    tables = event.table_by_id()
    seat = guest_assignment(event, solved.assignment)
    load = {}
    for p in event.parties().values():
        load[solved.assignment[p.id]] = load.get(solved.assignment[p.id], 0) + p.seats
    for g in event.guests:
        if g.wheelchair:
            assert tables[seat[g.id]].accessible
    assert all(load[t] <= tables[t].capacity for t in load)


def test_those_in_need_get_warmer_tables(event, solved):
    avg = summarize(event, solved.assignment)["avg_warmth"]
    assert avg["elder"] > avg["all"] + 1
    assert avg["wheelchair"] > avg["all"]


# ---- other seeds: the model is not tuned to one event ---------------------

@pytest.mark.parametrize("seed", [1, 2, 3])
def test_other_events_solve_cleanly(seed):
    ev = generate_event(seed)
    r = solve(ev, time_limit=30)
    assert r.ok, r.reasons
    assert verify(ev, r.assignment) == []


# ---- infeasible cases give an explanation, not a crash --------------------

def test_too_many_wheelchairs_explained():
    tables = [Table("T1", 10, 9, accessible=True), Table("T2", 10, 5)]
    guests = [Guest(f"G{i}", f"Guest {i}", f"P{i}", wheelchair=True) for i in range(6)]
    # 6 chairs x 2 seats = 12 seats, accessible tables only hold 10
    ev = Event(tables, guests)
    assert any("wheelchair" in r for r in diagnose(ev))
    r = solve(ev)
    assert r.status == "infeasible"
    assert "wheelchair" in " ".join(r.reasons)


def test_same_family_cannot_be_separated():
    tables = [Table("T1", 10, 9), Table("T2", 10, 5)]
    guests = [Guest("A", "Raj", "P1"), Guest("B", "Vinod", "P1")]
    r = solve(Event(tables, guests, separate=[("A", "B")]))
    assert r.status == "infeasible"
    assert "same family" in r.reasons[0]


# ---- verifier actually catches mistakes ------------------------------------

def test_verifier_catches_tampering(event, solved):
    uncle_a, uncle_b = event.separate[0]
    guests = event.guest_by_id()
    bad = dict(solved.assignment)
    bad[guests[uncle_b].party_id] = bad[guests[uncle_a].party_id]
    assert any("must be apart" in p for p in verify(event, bad))

    tables = event.table_by_id()
    draughty = next(t.id for t in event.tables if t.draught)
    elder_party = next(p.id for p in event.parties().values() if p.vulnerable)
    bad = dict(solved.assignment)
    bad[elder_party] = draughty
    assert any("draught" in p for p in verify(event, bad))


# ---- late RSVP --------------------------------------------------------------

def test_late_family_moves_almost_nobody(event, solved):
    family = make_rsvp_party(event, size=6, seed=7)
    out = add_rsvp(event, family, solved.assignment, time_limit=30)
    assert out.result.ok, out.result.reasons
    assert out.tier == "pin_all"
    assert out.result.moved_guests == 0
    assert verify(out.event, out.result.assignment) == []
    # only the newcomers are new in the plan
    assert set(out.result.assignment) - set(solved.assignment) == {family[0].party_id}


def test_late_family_with_wheelchair_and_elder(event, solved):
    family = make_rsvp_party(event, size=4, seed=8, elders=1, wheelchairs=1)
    out = add_rsvp(event, family, solved.assignment, time_limit=30)
    assert out.result.ok, out.result.reasons
    assert out.result.moved_guests <= 12
    assert verify(out.event, out.result.assignment) == []


def test_replan_relaxes_when_pinning_is_impossible():
    # Two tables of 4. Existing parties fill both, leaving no room for a pair,
    # unless the singles are reshuffled.
    tables = [Table("T1", 4, 9), Table("T2", 4, 5)]
    guests = [Guest("A", "A", "PA"), Guest("B", "B", "PA"),
              Guest("C", "C", "PB"),
              Guest("D", "D", "PC"), Guest("E", "E", "PC"), Guest("F", "F", "PC")]
    ev = Event(tables, guests)
    prev = {"PA": "T1", "PB": "T1", "PC": "T2"}  # T1 full (3), T2 has 1 free
    late = [Guest("G", "G", "PN"), Guest("H", "H", "PN")]
    out = add_rsvp(ev, late, prev, time_limit=5)
    assert out.result.ok
    assert out.tier in ("pin_vulnerable", "free_all")
    assert out.tried[0] == "pin_all"
    assert verify(out.event, out.result.assignment) == []
