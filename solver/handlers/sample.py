"""A synthetic wedding on a chosen venue, for the demo. Input {"layout": id, "seed": n} -> {"event"}."""

from __future__ import annotations

from gen_data import generate_event
from handlers._common import BadInput
from layouts import build_layout


def handler(payload: dict, context=None) -> dict:
    payload = payload or {}
    try:
        lay = build_layout(str(payload.get("layout", "banquet_grid")), 400)
    except KeyError as exc:
        raise BadInput(str(exc)) from exc
    event = generate_event(seed=int(payload.get("seed", 2)), tables=lay.tables)
    return {"event": event.to_dict(), "layout": lay.to_dict()}
