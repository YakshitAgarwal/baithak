"""Rules: the small, checked vocabulary between plain English and the solver.

An LLM (Bedrock) turns "Nani can't climb stairs" into a *raw* rule dict. This module
validates it, resolves names to families, and refuses anything it cannot ground. The
model then turns the validated ``Rule`` into constraints and the verifier re-checks it.
The LLM never seats anyone.

Rule kinds (``who`` / ``other`` hold party ids once validated):
  separate     who and other (or who among themselves) at different tables      hard only
  together     everyone in who at one table                                       hard only
  avoid_tag    who not at tables tagged ``tag`` (e.g. near_speakers)              hard/soft
  require_tag  who only at tables tagged ``tag`` (e.g. near_exit, stairs_free)    hard/soft
  pin_table    who at ``table``                                                   hard/soft
  prefer_warm  who get warmer tables                                              soft only

Raw refs are a guest id, a full or partial guest name ("Nani"), ``family:Sharma``
(a whole family) or ``party:P012``. A ref that matches several people is reported
as ambiguous, never guessed.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from domain import Event, Plan

KINDS = ("separate", "together", "avoid_tag", "require_tag", "pin_table", "prefer_warm")
HARD_ONLY = ("separate", "together")
SOFT_ONLY = ("prefer_warm",)
TAG_KINDS = ("avoid_tag", "require_tag")

SOFT_WEIGHT = 100  # objective points per guest for a soft rule (a warmth point is ~1-3)
WARM_WEIGHT = 6  # prefer_warm: extra objective per guest per warmth point


@dataclass(frozen=True)
class Rule:
    kind: str
    who: tuple[str, ...] = ()  # party ids
    other: tuple[str, ...] = ()  # party ids (separate only)
    tag: str = ""
    table: str = ""
    hard: bool = True
    source: str = ""  # the sentence the user wrote, for "why" answers

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Rule":
        return cls(**{**d, "who": tuple(d.get("who", ())), "other": tuple(d.get("other", ()))})


@dataclass
class Issue:
    """Something the user must resolve before a rule can run."""

    index: int  # position in the raw list
    kind: str  # unknown | ambiguous | rejected | invalid
    problem: str
    source: str = ""
    candidates: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ParseResult:
    rules: list[Rule]
    issues: list[Issue]

    @property
    def ok(self) -> bool:
        return not self.issues


# ---- name resolution ---------------------------------------------------------------

def _tokens(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", s.lower())


def _surname_forms(word: str) -> set[str]:
    w = word.lower().removesuffix("'s").removesuffix("s")
    return {word.lower(), w}


def _label(event: Event, party_id: str) -> str:
    party = event.parties()[party_id]
    return f"{party.guests[0].name}'s family ({party.size} guests, {party_id})"


def resolve(event: Event, ref: str) -> tuple[list[str], Issue | None]:
    """Resolve one reference to party ids. Returns (parties, problem)."""
    parties = event.parties()
    ref = ref.strip()
    if ref.lower().startswith("party:") or ref in parties:
        pid = ref.split(":", 1)[-1].strip()
        if pid in parties:
            return [pid], None
        return [], Issue(-1, "unknown", f"No family with id '{pid}'.")

    if ref.lower().startswith("family:"):
        names = _surname_forms(ref.split(":", 1)[1].strip())
        found = sorted({g.party_id for g in event.guests
                        if _tokens(g.name) and _tokens(g.name)[-1] in names})
        if not found:
            return [], Issue(-1, "unknown", f"No family named '{ref.split(':', 1)[1].strip()}'.")
        if len(found) > 1:
            return [], Issue(-1, "ambiguous", f"'{ref}' matches {len(found)} families. Which one?",
                             candidates=[_label(event, p) for p in found[:6]])
        return found, None

    by_id = event.guest_by_id()
    if ref in by_id:
        return [by_id[ref].party_id], None
    want = _tokens(ref)
    if not want:
        return [], Issue(-1, "invalid", "Empty name.")
    exact = [g for g in event.guests if _tokens(g.name) == want]
    hits = exact or [g for g in event.guests if set(want) <= set(_tokens(g.name))]
    if not hits:
        return [], Issue(-1, "unknown", f"No guest called '{ref}'.")
    if len({g.id for g in hits}) > 1:
        return [], Issue(-1, "ambiguous", f"'{ref}' matches {len(hits)} guests. Which one?",
                         candidates=[f"{g.name} ({g.id}, party {g.party_id})" for g in hits[:6]])
    return [hits[0].party_id], None


def _resolve_all(event: Event, refs: list, idx: int, source: str,
                 issues: list[Issue]) -> tuple[str, ...] | None:
    out: list[str] = []
    bad = False
    for ref in refs:
        pids, issue = resolve(event, str(ref))
        if issue:
            issues.append(Issue(idx, issue.kind, issue.problem, source, issue.candidates))
            bad = True
        else:
            out.extend(p for p in pids if p not in out)
    return None if bad else tuple(out)


# ---- validation --------------------------------------------------------------------

def known_tags(event: Event) -> set[str]:
    return {tag for t in event.tables for tag in t.tags}


def tagged_tables(event: Event, tag: str) -> set[str]:
    return {t.id for t in event.tables if tag in t.tags}


def _can_sit(event: Event, pid: str, table_id: str) -> str | None:
    """None if the family may physically sit there, else the reason it cannot."""
    party = event.parties()[pid]
    t = event.table_by_id()[table_id]
    if party.seats > t.capacity:
        return f"{party.guests[0].name}'s family needs {party.seats} seats but {t.id} has {t.capacity}."
    if party.wheelchair and not t.accessible:
        return f"{t.id} is not wheelchair accessible."
    if party.vulnerable and t.draught:
        return f"{t.id} is draughty and this family includes an elder or wheelchair user."
    return None


def validate_rules(event: Event, raw: list[dict]) -> ParseResult:
    """Turn raw LLM output into checked Rules. Anything unsafe becomes an Issue."""
    rules: list[Rule] = []
    issues: list[Issue] = []
    tables = event.table_by_id()
    tags = known_tags(event)

    for idx, r in enumerate(raw):
        source = str(r.get("source", "")) if isinstance(r, dict) else ""

        def bad(kind: str, problem: str, candidates: list[str] | None = None):
            issues.append(Issue(idx, kind, problem, source, candidates or []))

        if not isinstance(r, dict) or r.get("kind") not in KINDS:
            bad("invalid", f"Unknown rule type '{r.get('kind') if isinstance(r, dict) else r}'.")
            continue
        kind = r["kind"]
        who_refs = r.get("who") or []
        if not who_refs:
            bad("invalid", "The rule does not say who it is about.")
            continue
        hard = bool(r.get("hard", True))
        if kind in HARD_ONLY:
            hard = True
        if kind in SOFT_ONLY:
            hard = False

        before = len(issues)
        who = _resolve_all(event, who_refs, idx, source, issues)
        other = _resolve_all(event, r.get("other") or [], idx, source, issues)
        if len(issues) > before or who is None or other is None:
            continue

        tag, table = str(r.get("tag", "")), str(r.get("table", ""))
        if kind in TAG_KINDS:
            if tag not in tags:
                bad("unknown", f"No table is tagged '{tag}'.", sorted(tags))
                continue
            if kind == "require_tag":
                ok_tables = tagged_tables(event, tag)
                blocked = [p for p in who if all(_can_sit(event, p, t) for t in ok_tables)]
                if blocked and hard:
                    bad("rejected", f"No table tagged '{tag}' can seat "
                                    f"{_label(event, blocked[0])}.")
                    continue
        if kind == "pin_table":
            if table not in tables:
                bad("unknown", f"No table '{table}'.", sorted(tables)[:8])
                continue
            seats = sum(event.parties()[p].seats for p in who)
            if seats > tables[table].capacity:
                bad("rejected", f"{len(who)} families need {seats} seats but {table} has "
                                f"{tables[table].capacity}. Not applied.")
                continue
            reasons = [x for p in who if (x := _can_sit(event, p, table))]
            if reasons and hard:
                bad("rejected", reasons[0])
                continue
        if kind == "separate":
            rest = set(other) if other else set(who)
            if len(who) + len(other) < 2 or (not other and len(who) < 2):
                bad("invalid", "Separate needs at least two families.")
                continue
            if other and set(who) & rest:
                bad("rejected", "The same family is on both sides, so they cannot be apart.")
                continue
        if kind == "together" and len(who) < 2:
            bad("invalid", "Together needs at least two families.")
            continue
        if kind == "together":
            blocked = _together_blocked(event, who)
            if blocked:
                bad("rejected", blocked)
                continue

        rules.append(Rule(kind, who, other, tag if kind in TAG_KINDS else "",
                          table if kind == "pin_table" else "", hard, source))
    return ParseResult(rules, issues)


def _together_blocked(event: Event, who: tuple[str, ...]) -> str | None:
    parties = event.parties()
    seats = sum(parties[p].seats for p in who)
    best = max((t.capacity for t in event.tables if (t.accessible or not any(
        parties[p].wheelchair for p in who))
        and (not t.draught or not any(parties[p].vulnerable for p in who))), default=0)
    if seats > best:
        return f"These families need {seats} seats together but no suitable table has that many."
    return None


# ---- helpers shared by model and verifier -------------------------------------------

def separate_pairs(rule: Rule) -> list[tuple[str, str]]:
    """Party pairs that must be apart."""
    if rule.other:
        return [(a, b) for a in rule.who for b in rule.other]
    return [(a, b) for i, a in enumerate(rule.who) for b in rule.who[i + 1:]]


def check_rule(event: Event, plan: Plan, rule: Rule) -> bool:
    """Is this rule satisfied by the plan? Independent of the solver."""
    tables = event.table_by_id()
    at = lambda pid: tables[plan[pid]]  # noqa: E731
    if rule.kind == "separate":
        return all(plan[a] != plan[b] for a, b in separate_pairs(rule))
    if rule.kind == "together":
        return len({plan[p] for p in rule.who}) == 1
    if rule.kind == "avoid_tag":
        return all(rule.tag not in at(p).tags for p in rule.who)
    if rule.kind == "require_tag":
        return all(rule.tag in at(p).tags for p in rule.who)
    if rule.kind == "pin_table":
        return all(plan[p] == rule.table for p in rule.who)
    if rule.kind == "prefer_warm":
        return all(at(p).warmth >= 7 for p in rule.who)
    raise ValueError(rule.kind)


def rule_report(event: Event, plan: Plan) -> list[dict]:
    """Per-rule status for the UI: the sentence, hard or soft, and whether it holds."""
    return [{"index": i, "kind": r.kind, "hard": r.hard, "source": r.source,
             "satisfied": check_rule(event, plan, r)} for i, r in enumerate(event.rules)]
