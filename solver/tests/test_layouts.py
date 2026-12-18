import json

import pytest

from domain import Event
from gen_data import generate_event
from layouts import LAYOUTS, N_ACCESSIBLE, ROOM_H, ROOM_W, build_layout, list_layouts
from model import solve
from verify import verify

IDS = sorted(LAYOUTS)


def test_gallery_lists_seven_layouts():
    cards = list_layouts()
    assert len(cards) == 7
    assert {c["id"] for c in cards} == set(IDS)
    assert all(c["name"] and c["description"] and c["seats"] >= 440 for c in cards)


@pytest.mark.parametrize("layout_id", IDS)
def test_layout_is_well_formed(layout_id):
    lay = build_layout(layout_id)
    ids = [t.id for t in lay.tables]
    assert len(ids) == len(set(ids))
    assert lay.seats >= 400 * 1.1  # room for guests, wheelchair spaces and late RSVPs
    assert all(0 <= t.x <= ROOM_W and 0 <= t.y <= ROOM_H for t in lay.tables)
    assert len({(t.x, t.y) for t in lay.tables}) == len(lay.tables)  # no stacked tables
    assert sum(t.accessible for t in lay.tables) == N_ACCESSIBLE
    assert 0 < sum(t.draught for t in lay.tables) <= 8
    assert not any(t.draught and t.accessible for t in lay.tables)
    warmth = [t.warmth for t in lay.tables]
    assert max(warmth) >= 8 and min(warmth) <= 3  # a real spread, so warmth matters


@pytest.mark.parametrize("layout_id", IDS)
def test_layout_can_seat_a_wedding(layout_id):
    lay = build_layout(layout_id)
    ev = generate_event(seed=2, tables=lay.tables)
    result = solve(ev, time_limit=20)
    assert result.ok, result.reasons
    assert verify(ev, result.assignment) == []


def test_layouts_scale_to_other_guest_counts():
    small = build_layout("banquet_grid", guests=120)
    assert 120 * 1.1 <= small.seats < 200
    assert len(small.tables) < len(build_layout("banquet_grid").tables)


def test_layout_survives_json_round_trip():
    lay = build_layout("stage_front")
    ev = generate_event(seed=0, tables=lay.tables)
    again = Event.from_dict(json.loads(json.dumps(ev.to_dict())))
    assert again.to_dict() == ev.to_dict()
    assert any("near_stage" in t.tags for t in again.tables)


def test_stairs_tag_only_when_the_venue_has_stairs():
    flat = build_layout("banquet_grid")
    assert all("stairs_free" in t.tags for t in flat.tables)
    stairs = build_layout("u_shape")
    assert any("stairs_free" not in t.tags for t in stairs.tables)


def test_unknown_layout_is_a_clear_error():
    with pytest.raises(KeyError, match="Unknown layout"):
        build_layout("nope")
