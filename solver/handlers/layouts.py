"""Venue gallery. Input {} -> {"layouts": [cards]}; input {"id", "guests"} -> {"layout": {...}}."""

from __future__ import annotations

from handlers._common import BadInput
from layouts import build_layout, list_layouts


def handler(payload: dict, context=None) -> dict:
    payload = payload or {}
    if "id" not in payload:
        return {"layouts": list_layouts()}
    guests = int(payload.get("guests", 400))
    if not 20 <= guests <= 1500:
        raise BadInput("guests must be between 20 and 1500.")
    try:
        return {"layout": build_layout(str(payload["id"]), guests).to_dict()}
    except KeyError as exc:
        raise BadInput(str(exc)) from exc
