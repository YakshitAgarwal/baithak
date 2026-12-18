"""Synthetic wedding generator: a realistic 400-guest winter wedding, seeded.

Layout: 44 tables of 10 (440 seats for 400 guests + 12 wheelchair spaces, so ~6%
slack). Heater-adjacent tables are scarce, six tables sit by the doors and windows
(draughty), and eight tables have a wide aisle for wheelchairs.
"""

from __future__ import annotations

import random

from domain import ADULT, CHILD, ELDER, Event, Guest, Table

FIRST = ["Aarav", "Meera", "Rohan", "Priya", "Kabir", "Ananya", "Vikram", "Isha",
         "Arjun", "Diya", "Sameer", "Neha", "Karan", "Pooja", "Rahul", "Sneha",
         "Aditya", "Kavya", "Nikhil", "Riya", "Manav", "Tanvi", "Yash", "Simran"]
SURNAMES = ["Sharma", "Verma", "Gupta", "Mehta", "Kapoor", "Malhotra", "Iyer", "Nair",
            "Reddy", "Bansal", "Chopra", "Joshi", "Khanna", "Saxena", "Bhatia",
            "Arora", "Sethi", "Trivedi", "Menon", "Desai"]
PARTY_SIZES = [1, 2, 3, 4, 5, 6, 7, 8]
PARTY_SIZE_WEIGHTS = [8, 22, 14, 22, 12, 12, 6, 4]


def make_tables(rng: random.Random, n_tables: int = 44, capacity: int = 10,
                n_accessible: int = 8) -> list[Table]:
    n_hot, n_warm, n_draught = 8, 14, 6
    zones = (["hot"] * n_hot + ["warm"] * n_warm + ["draught"] * n_draught
             + ["mild"] * (n_tables - n_hot - n_warm - n_draught))
    rng.shuffle(zones)
    warmth_range = {"hot": (9, 10), "warm": (6, 8), "mild": (3, 5), "draught": (1, 2)}
    non_draught = [i for i, z in enumerate(zones) if z != "draught"]
    accessible = set(rng.sample(non_draught, n_accessible))
    return [
        Table(
            id=f"T{i + 1:02d}",
            capacity=capacity,
            warmth=rng.randint(*warmth_range[z]),
            draught=(z == "draught"),
            accessible=(i in accessible),
        )
        for i, z in enumerate(zones)
    ]


def _party_sizes(rng: random.Random, n_guests: int) -> list[int]:
    sizes: list[int] = []
    total = 0
    while total < n_guests:
        s = rng.choices(PARTY_SIZES, PARTY_SIZE_WEIGHTS)[0]
        s = min(s, n_guests - total)
        sizes.append(s)
        total += s
    return sizes


def generate_event(seed: int = 0, n_guests: int = 400, n_elders: int = 30,
                   n_children: int = 45, n_wheelchair: int = 12,
                   extra_feuds: int = 2, tables: list[Table] | None = None) -> Event:
    """A seeded wedding. Pass ``tables`` (e.g. from ``layouts.build_layout``) to use a venue."""
    rng = random.Random(seed)
    if tables is None:
        tables = make_tables(rng)

    sizes = _party_sizes(rng, n_guests)
    party_ids = [f"P{i + 1:03d}" for i in range(len(sizes))]
    surnames = {pid: rng.choice(SURNAMES) for pid in party_ids}

    # (party_id, index within party) slots, one per guest
    slots = [(pid, k) for pid, s in zip(party_ids, sizes) for k in range(s)]
    ages = {slot: ADULT for slot in slots}
    wheelchair: set[tuple[str, int]] = set()

    # Elders: prefer parties of 2+ so grandparents come with family.
    family_slots = [s for s in slots if sizes[party_ids.index(s[0])] >= 2]
    elders = rng.sample(family_slots, n_elders)
    for s in elders:
        ages[s] = ELDER

    # Children: only in parties of 3+, never replacing an elder.
    child_pool = [s for s in slots
                  if sizes[party_ids.index(s[0])] >= 3 and ages[s] == ADULT]
    for s in rng.sample(child_pool, n_children):
        ages[s] = CHILD

    # Wheelchairs: mostly elders, at most one per party.
    used_parties: set[str] = set()
    n_elder_chairs = min(n_wheelchair * 2 // 3, len(elders))
    for s in rng.sample(elders, len(elders)):
        if len(wheelchair) >= n_elder_chairs:
            break
        if s[0] not in used_parties:
            wheelchair.add(s)
            used_parties.add(s[0])
    adult_pool = [s for s in slots if ages[s] == ADULT and s[0] not in used_parties]
    rng.shuffle(adult_pool)
    for s in adult_pool:
        if len(wheelchair) >= n_wheelchair:
            break
        if s[0] not in used_parties:
            wheelchair.add(s)
            used_parties.add(s[0])

    guests: list[Guest] = []
    index_of: dict[tuple[str, int], str] = {}
    for n, slot in enumerate(slots, start=1):
        pid, _ = slot
        gid = f"G{n:04d}"
        index_of[slot] = gid
        guests.append(Guest(
            id=gid,
            name=f"{rng.choice(FIRST)} {surnames[pid]}",
            party_id=pid,
            age_group=ages[slot],
            wheelchair=slot in wheelchair,
        ))

    # The feuding uncles: two adults from different parties.
    by_id = {g.id: i for i, g in enumerate(guests)}
    adult_ids = [g.id for g in guests if g.age_group == ADULT and not g.wheelchair
                 and sizes[party_ids.index(g.party_id)] >= 3]
    uncle_a = rng.choice(adult_ids)
    uncle_b = rng.choice([g for g in adult_ids
                          if guests[by_id[g]].party_id != guests[by_id[uncle_a]].party_id])
    for gid, first in ((uncle_a, "Uncle Raj"), (uncle_b, "Uncle Vinod")):
        i = by_id[gid]
        g = guests[i]
        guests[i] = Guest(g.id, f"{first} {g.name.split()[-1]}", g.party_id,
                          g.age_group, g.wheelchair)
    separate = [(uncle_a, uncle_b)]

    # A few extra smaller feuds, each between different parties.
    for _ in range(extra_feuds):
        a, b = rng.sample([g.id for g in guests], 2)
        if guests[by_id[a]].party_id != guests[by_id[b]].party_id:
            separate.append((a, b))

    return Event(tables=tables, guests=guests, separate=separate)


def make_rsvp_party(event: Event, size: int = 6, seed: int = 1,
                    party_id: str | None = None, elders: int = 0,
                    wheelchairs: int = 0) -> list[Guest]:
    """A late-RSVP family, ready to pass to ``Event.with_guests``."""
    rng = random.Random(seed)
    pid = party_id or f"PL{len(event.parties()) + 1:03d}"
    surname = rng.choice(SURNAMES)
    start = len(event.guests)
    out: list[Guest] = []
    for k in range(size):
        age = ELDER if k < elders else ADULT
        out.append(Guest(
            id=f"G{start + k + 1:04d}",
            name=f"{rng.choice(FIRST)} {surname}",
            party_id=pid,
            age_group=age,
            wheelchair=k < wheelchairs,
        ))
    return out
