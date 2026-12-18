"""Parametric venue layouts for the gallery.

Each layout is generated from a few numbers (guests, table size) into the same
``Table`` list the solver already uses, plus room features (doors, windows,
heaters, stage...) for the floor plan. Warmth, draught, accessibility and tags are
*sensible defaults* worked out from those features; the user corrects them in the
tag editor because a template cannot know a real venue.

The room is 100 wide by 60 deep. The main door is at the bottom, the stage (when
there is one) at the top.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import asdict, dataclass, field

from domain import Table

ROOM_W, ROOM_H = 100.0, 60.0
SLACK_FACTOR = 1.1  # seats per guest, leaves room for wheelchair spaces and late RSVPs
MAX_DRAUGHT = 8  # never mark more tables than this as draughty by default
N_ACCESSIBLE = 8
DRAUGHT_RADIUS = 12.0


@dataclass(frozen=True)
class Feature:
    kind: str  # door | ramp | window | heater | stage | speaker | dancefloor | stairs
    x: float
    y: float
    label: str = ""
    w: float = 0.0
    h: float = 0.0


@dataclass
class Layout:
    id: str
    name: str
    description: str
    tables: list[Table]
    features: list[Feature] = field(default_factory=list)
    room_w: float = ROOM_W
    room_h: float = ROOM_H

    @property
    def seats(self) -> int:
        return sum(t.capacity for t in self.tables)

    def to_dict(self) -> dict:
        return asdict(self)


# ---- geometry helpers ------------------------------------------------------

def _linspace(a: float, b: float, n: int) -> list[float]:
    return [(a + b) / 2] if n == 1 else [a + (b - a) * i / (n - 1) for i in range(n)]


def _n_tables(guests: int, capacity: int) -> int:
    return math.ceil(guests * SLACK_FACTOR / capacity)


def _grid(n: int, per_row: int, x0: float, x1: float, y0: float, y1: float,
          stagger: bool = False) -> list[tuple[float, float]]:
    rows = math.ceil(n / per_row)
    ys = _linspace(y0, y1, rows)
    step = (x1 - x0) / max(per_row - 1, 1)
    pts: list[tuple[float, float]] = []
    for r, y in enumerate(ys):
        count = min(per_row, n - len(pts))
        shift = step / 2 if stagger and r % 2 else 0.0
        pts += [(min(x0 + step * c + shift, x1), y) for c in range(count)]
    return pts


def _along(points: list[tuple[float, float]], n: int, closed: bool = False) -> list[tuple[float, float]]:
    """n evenly spaced points along a polyline."""
    path = points + ([points[0]] if closed else [])
    seg = [math.dist(a, b) for a, b in zip(path, path[1:])]
    total = sum(seg)
    out = []
    for i in range(n):
        target = total * (i + 0.5) / n
        for (a, b), s in zip(zip(path, path[1:]), seg):
            if target <= s:
                f = target / s if s else 0
                out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
                break
            target -= s
    return out


def _ring(cx: float, cy: float, rx: float, ry: float, n: int) -> list[tuple[float, float]]:
    return [(cx + rx * math.cos(2 * math.pi * i / n - math.pi / 2),
             cy + ry * math.sin(2 * math.pi * i / n - math.pi / 2)) for i in range(n)]


# ---- turning geometry + features into solver-ready tables ------------------

def _finish(layout_id: str, name: str, description: str, pts: list[tuple[float, float]],
            features: list[Feature], capacity: int, shape: str = "round") -> Layout:
    def nearest(t: tuple[float, float], kinds: tuple[str, ...]) -> float:
        ds = [math.dist(t, (f.x, f.y)) for f in features if f.kind in kinds]
        return min(ds) if ds else math.inf

    pts = [(round(x, 1), round(y, 1)) for x, y in pts]
    leak = [nearest(p, ("door", "window")) for p in pts]
    coldest = sorted(range(len(pts)), key=lambda i: leak[i])[:MAX_DRAUGHT]
    draughty = {i for i in coldest if leak[i] <= DRAUGHT_RADIUS}

    entrance = ("ramp",) if any(f.kind == "ramp" for f in features) else ("door",)
    by_entrance = sorted((i for i in range(len(pts)) if i not in draughty),
                         key=lambda i: nearest(pts[i], entrance))
    accessible = set(by_entrance[:N_ACCESSIBLE])

    has_stairs = any(f.kind == "stairs" for f in features)
    tables = []
    for i, p in enumerate(pts):
        warmth = max(1, min(10, round(10 - 0.22 * nearest(p, ("heater",)))))
        if i in draughty:
            warmth = min(warmth, 2)
        tags = []
        if nearest(p, ("stage",)) <= 24:
            tags.append("near_stage")
        if nearest(p, ("speaker",)) <= 14:
            tags.append("near_speakers")
        if nearest(p, ("dancefloor",)) <= 18:
            tags.append("near_dancefloor")
        if nearest(p, ("door", "ramp")) <= 20:
            tags.append("near_exit")
        if nearest(p, ("heater",)) <= 10:
            tags.append("near_heater")
        if not has_stairs or nearest(p, ("stairs",)) > 16:
            tags.append("stairs_free")
        tables.append(Table(id=f"T{i + 1:02d}", capacity=capacity, warmth=warmth,
                            draught=i in draughty, accessible=i in accessible,
                            x=p[0], y=p[1], shape=shape, tags=tuple(tags)))
    return Layout(layout_id, name, description, tables, features)


DOOR = Feature("door", 50, 59, "Main door")
RAMP = Feature("ramp", 50, 59, "Step-free entrance")
SIDE_WINDOWS = [Feature("window", 1, y, "Window") for y in (12, 30, 48)] + \
               [Feature("window", 99, y, "Window") for y in (12, 30, 48)]
HEATERS_BACK = [Feature("heater", x, 4, "Heater") for x in (20, 50, 80)]
HEATERS_SIDES = [Feature("heater", 12, 30, "Heater"), Feature("heater", 88, 30, "Heater"),
                 Feature("heater", 50, 4, "Heater")]
STAGE = Feature("stage", 50, 5, "Stage", w=34, h=8)
SPEAKERS = [Feature("speaker", 28, 6, "Speaker"), Feature("speaker", 72, 6, "Speaker")]


# ---- the layouts -----------------------------------------------------------

def banquet_grid(guests: int = 400, capacity: int = 10) -> Layout:
    n = _n_tables(guests, capacity)
    pts = _grid(n, 8, 10, 90, 14, 50)
    return _finish("banquet_grid", "Classic banquet",
                   "Neat rows of round tables. The reliable default.", pts,
                   [DOOR, RAMP, *SIDE_WINDOWS, *HEATERS_BACK], capacity)


def banquet_staggered(guests: int = 400, capacity: int = 10) -> Layout:
    n = _n_tables(guests, capacity)
    pts = _grid(n, 8, 9, 88, 13, 51, stagger=True)
    return _finish("banquet_staggered", "Staggered banquet",
                   "Offset rows give every table a clearer view and wider aisles.", pts,
                   [DOOR, RAMP, *SIDE_WINDOWS, *HEATERS_BACK], capacity)


def stage_front(guests: int = 400, capacity: int = 10) -> Layout:
    n = _n_tables(guests, capacity)
    pts = _grid(n, 8, 10, 90, 20, 52)
    return _finish("stage_front", "Hall with a stage",
                   "Tables face a stage with speakers. Front tables are noisy but close.", pts,
                   [DOOR, RAMP, STAGE, *SPEAKERS, *SIDE_WINDOWS, *HEATERS_SIDES], capacity)


def long_rows(guests: int = 400, capacity: int = 16) -> Layout:
    n = _n_tables(guests, capacity)
    pts = _grid(n, 7, 14, 86, 15, 50)
    return _finish("long_rows", "Long family tables",
                   "Fewer, longer tables for a family-style feast.", pts,
                   [DOOR, RAMP, *SIDE_WINDOWS, *HEATERS_BACK], capacity, shape="long")


def u_shape(guests: int = 400, capacity: int = 12) -> Layout:
    n = _n_tables(guests, capacity)
    path = [(10, 8), (10, 50), (90, 50), (90, 8)]
    return _finish("u_shape", "U-shape with a mezzanine",
                   "Tables wrap around an open floor. Stairs lead up to a mezzanine corner.",
                   _along(path, n),
                   [DOOR, RAMP, Feature("stairs", 8, 54, "Mezzanine stairs"),
                    Feature("dancefloor", 50, 28, "Open floor", w=50, h=30),
                    *SIDE_WINDOWS, *HEATERS_SIDES], capacity)


def dance_floor_ring(guests: int = 400, capacity: int = 10) -> Layout:
    n = _n_tables(guests, capacity)
    outer = round(n * 0.6)
    pts = _ring(50, 30, 42, 24, outer) + _ring(50, 30, 24, 12, n - outer)
    return _finish("dance_floor_ring", "Dance floor ring",
                   "Two rings of tables around a central dance floor.", pts,
                   [DOOR, RAMP, Feature("dancefloor", 50, 30, "Dance floor", w=24, h=12),
                    Feature("speaker", 50, 30, "DJ"), *SIDE_WINDOWS,
                    Feature("heater", 15, 8, "Heater"), Feature("heater", 85, 8, "Heater"),
                    Feature("heater", 15, 52, "Heater"), Feature("heater", 85, 52, "Heater")],
                   capacity)


def two_wings(guests: int = 400, capacity: int = 10) -> Layout:
    n = _n_tables(guests, capacity)
    half = n // 2
    pts = _grid(half, 4, 8, 38, 14, 52) + _grid(n - half, 4, 62, 92, 14, 52)
    return _finish("two_wings", "Two wings, central aisle",
                   "Two blocks of tables split by a wide step-free aisle.", pts,
                   [DOOR, RAMP, *SIDE_WINDOWS, *HEATERS_SIDES,
                    Feature("heater", 50, 20, "Aisle heater")], capacity)


LAYOUTS: dict[str, Callable[..., Layout]] = {
    fn.__name__: fn for fn in (banquet_grid, banquet_staggered, stage_front, long_rows,
                               u_shape, dance_floor_ring, two_wings)
}


def list_layouts() -> list[dict]:
    """Gallery cards: id, name, description, table count, seats."""
    out = []
    for layout_id, fn in LAYOUTS.items():
        lay = fn()
        out.append({"id": layout_id, "name": lay.name, "description": lay.description,
                    "tables": len(lay.tables), "seats": lay.seats})
    return out


def build_layout(layout_id: str, guests: int = 400, capacity: int | None = None) -> Layout:
    if layout_id not in LAYOUTS:
        raise KeyError(f"Unknown layout {layout_id!r}. Choose from {sorted(LAYOUTS)}.")
    fn = LAYOUTS[layout_id]
    return fn(guests=guests) if capacity is None else fn(guests=guests, capacity=capacity)
