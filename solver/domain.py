"""Plain data types shared by the generator, solver, verifier and Lambda handlers.

Everything here round-trips through JSON (``to_dict`` / ``from_dict``) because the
Step Functions state passes events and plans between Lambdas as JSON.

Modelling decisions:
* Seating is decided at the *party* (family) level; a party always sits together.
* A wheelchair user takes two seats of table capacity (the chair needs room).
* A plan is just ``{party_id: table_id}``.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # rules.py imports this module, so import it lazily at runtime
    from rules import Rule

ADULT, ELDER, CHILD = "adult", "elder", "child"

# How strongly a guest "needs" a warm table. Used in the objective.
NEED_BY_AGE = {ELDER: 3, CHILD: 2, ADULT: 1}
WHEELCHAIR_NEED = 3


@dataclass(frozen=True)
class Table:
    id: str
    capacity: int
    warmth: int  # 0 (cold) .. 10 (next to the heater)
    draught: bool = False  # near a door or window
    accessible: bool = False  # wide aisle, wheelchair friendly
    # Venue geometry and labels, used by layouts and the floor plan (room is 100 x 60).
    x: float = 0.0
    y: float = 0.0
    shape: str = "round"  # "round" | "long"
    tags: tuple[str, ...] = ()  # e.g. near_stage, near_speakers, near_exit, stairs_free


@dataclass(frozen=True)
class Guest:
    id: str
    name: str
    party_id: str
    age_group: str = ADULT
    wheelchair: bool = False

    @property
    def seats(self) -> int:
        return 2 if self.wheelchair else 1

    @property
    def need(self) -> int:
        base = NEED_BY_AGE[self.age_group]
        return max(base, WHEELCHAIR_NEED) if self.wheelchair else base

    @property
    def vulnerable(self) -> bool:
        """Must be kept away from draughts."""
        return self.age_group == ELDER or self.wheelchair


@dataclass(frozen=True)
class Party:
    """Derived view of one family: the unit the solver assigns to a table."""

    id: str
    guests: tuple[Guest, ...]

    @property
    def size(self) -> int:
        return len(self.guests)

    @property
    def seats(self) -> int:
        return sum(g.seats for g in self.guests)

    @property
    def need(self) -> int:
        return sum(g.need for g in self.guests)

    @property
    def vulnerable(self) -> bool:
        return any(g.vulnerable for g in self.guests)

    @property
    def wheelchair(self) -> bool:
        return any(g.wheelchair for g in self.guests)


@dataclass
class Event:
    tables: list[Table]
    guests: list[Guest]
    # Pairs of guest ids who must not share a table (the two uncles).
    separate: list[tuple[str, str]] = field(default_factory=list)
    # Groups of party ids that must share a table (optional).
    together: list[list[str]] = field(default_factory=list)
    # Validated plain-English rules (see rules.py), applied by the solver, checked by verify.
    rules: list["Rule"] = field(default_factory=list)

    def parties(self) -> dict[str, Party]:
        grouped: dict[str, list[Guest]] = {}
        for g in self.guests:
            grouped.setdefault(g.party_id, []).append(g)
        return {pid: Party(pid, tuple(gs)) for pid, gs in grouped.items()}

    def guest_by_id(self) -> dict[str, Guest]:
        return {g.id: g for g in self.guests}

    def table_by_id(self) -> dict[str, Table]:
        return {t.id: t for t in self.tables}

    def with_guests(self, new_guests: list[Guest]) -> "Event":
        """A copy of this event with extra guests (a late RSVP)."""
        return Event(
            tables=list(self.tables),
            guests=[*self.guests, *new_guests],
            separate=list(self.separate),
            together=[list(g) for g in self.together],
            rules=list(self.rules),
        )

    def with_rules(self, new_rules: list["Rule"]) -> "Event":
        """A copy of this event with extra rules."""
        return Event(list(self.tables), list(self.guests), list(self.separate),
                     [list(g) for g in self.together], [*self.rules, *new_rules])

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Event":
        from rules import Rule

        return cls(
            tables=[Table(**{**t, "tags": tuple(t.get("tags", ()))}) for t in d["tables"]],
            guests=[Guest(**g) for g in d["guests"]],
            separate=[(a, b) for a, b in d.get("separate", [])],
            together=[list(g) for g in d.get("together", [])],
            rules=[Rule.from_dict(r) for r in d.get("rules", [])],
        )


Plan = dict[str, str]  # party_id -> table_id


def guest_assignment(event: Event, plan: Plan) -> dict[str, str]:
    """Expand a party-level plan into guest_id -> table_id."""
    return {g.id: plan[g.party_id] for g in event.guests if g.party_id in plan}
