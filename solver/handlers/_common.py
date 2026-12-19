"""Shared plumbing for the Lambda handlers.

Every handler is ``handler(payload: dict, context=None) -> dict`` with JSON in and JSON
out, so Step Functions can pass state straight through. Bad input raises ``BadInput``,
which a state machine can Catch by name.
"""

from __future__ import annotations

from domain import Event, Guest, Plan
from model import Weights


class BadInput(Exception):
    """The payload is missing something or malformed."""


def need(payload: dict, key: str):
    if not isinstance(payload, dict) or key not in payload or payload[key] is None:
        raise BadInput(f"Missing '{key}' in the input.")
    return payload[key]


def load_event(payload: dict) -> Event:
    try:
        return Event.from_dict(need(payload, "event"))
    except BadInput:
        raise
    except Exception as exc:  # malformed event JSON
        raise BadInput(f"The event is not valid: {exc}") from exc


def load_plan(payload: dict, key: str = "plan") -> Plan:
    plan = need(payload, key)
    if not isinstance(plan, dict):
        raise BadInput(f"'{key}' must map family id to table id.")
    return {str(k): str(v) for k, v in plan.items()}


def load_new_guests(payload: dict) -> list[Guest]:
    try:
        return [Guest(**g) for g in payload.get("new_guests") or []]
    except TypeError as exc:
        raise BadInput(f"A new guest is not valid: {exc}") from exc


def load_weights(payload: dict) -> Weights:
    raw = payload.get("weights") or {}
    try:
        return Weights(**raw)
    except TypeError as exc:
        raise BadInput(f"Unknown weight: {exc}") from exc
