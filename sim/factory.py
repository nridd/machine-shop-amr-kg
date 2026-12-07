"""Machine-shop floor: machine slots, aisles, docks, parking, and two layouts.

The plant's real floor plan is not public, so the floor is generated: rows of
machine slots facing 3 m aisles, the raw material store on the left wall,
shipping on the right wall, and a robot parking strip along the bottom.
Each grid cell is 1 m.

Every site (machine, store, shipping) has two dock cells in the aisle in
front of it: robots drop parts at the *in* dock and collect them from the
*out* dock.

Two ways to assign machines to slots:

* ``functional``: machines grouped by process type (all grinders together,
  all turning centres together...), the classic job-shop layout.
* ``flow``: slots chosen to minimise total part-travel distance, using the
  move counts from the production log (pairwise-swap local search).
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
import pandas as pd

from .production import RAW_STORE, SHIPPING, resource_code, resource_kind

Cell = tuple[int, int]
NEIGHBORS = ((-1, 0), (1, 0), (0, -1), (0, 1))

# Geometry, in cells (metres).
MACHINE_W, MACHINE_D = 4, 3
GAP = 2          # cross-aisle between neighbouring machines
AISLE = 3        # main aisle in front of each machine row
MARGIN = 6       # left/right wall zones for store and shipping
SLOTS_PER_ROW = 8

KIND_ORDER = ["Turning & Milling", "Turning", "Milling", "Wire Cutting", "Sinking",
              "Heat Treatment", "Grinding", "Lapping", "Laser Marking", "Deburring",
              "Quality Check", "Packing", "Other"]


@dataclass
class Site:
    name: str
    code: str
    kind: str
    r0: int
    c0: int
    h: int
    w: int
    dock_in: Cell
    dock_out: Cell


@dataclass
class Floor:
    free: np.ndarray
    sites: dict[str, Site]
    parking: list[Cell]
    cell_size_m: float = 1.0
    h: int = field(init=False)
    w: int = field(init=False)

    def __post_init__(self):
        self.h, self.w = self.free.shape
        self._dist = lru_cache(maxsize=512)(self._bfs)

    def neighbors(self, cell: Cell) -> list[Cell]:
        r, c = cell
        return [(r + dr, c + dc) for dr, dc in NEIGHBORS
                if 0 <= r + dr < self.h and 0 <= c + dc < self.w and self.free[r + dr, c + dc]]

    def dist_to(self, target: Cell) -> np.ndarray:
        """Grid distance from every cell to ``target`` (-1 = unreachable)."""
        return self._dist(target)

    def _bfs(self, target: Cell) -> np.ndarray:
        dist = np.full((self.h, self.w), -1, dtype=np.int32)
        dist[target] = 0
        q = deque([target])
        while q:
            cell = q.popleft()
            for n in self.neighbors(cell):
                if dist[n] < 0:
                    dist[n] = dist[cell] + 1
                    q.append(n)
        return dist

    def homes(self, n: int) -> list[Cell]:
        if n > len(self.parking):
            raise ValueError(f"only {len(self.parking)} parking spots for {n} robots")
        return self.parking[:n]

    def to_xy(self, cell: Cell) -> tuple[float, float]:
        r, c = cell
        return (c + 0.5) * self.cell_size_m, (r + 0.5) * self.cell_size_m


def _slot_origins(n_rows: int) -> list[Cell]:
    """Top-left cell of each machine slot, row by row, left to right."""
    return [(AISLE + i * (MACHINE_D + AISLE), MARGIN + j * (MACHINE_W + GAP))
            for i in range(n_rows) for j in range(SLOTS_PER_ROW)]


def _slot_docks(origin: Cell) -> tuple[Cell, Cell]:
    r, c = origin
    return (r - 1, c + 1), (r - 1, c + 2)  # aisle cells just above the machine


def build_floor(resources: list[str], flows: pd.DataFrame | None = None,
                layout: str = "functional", seed: int = 0) -> Floor:
    """Lay out every resource from the log on a generated shop floor."""
    machines = [r for r in resources if r not in (RAW_STORE, SHIPPING)]
    n_rows = -(-len(machines) // SLOTS_PER_ROW)
    origins = _slot_origins(n_rows)
    height = AISLE + n_rows * (MACHINE_D + AISLE) + 1  # +1 parking strip
    width = 2 * MARGIN + SLOTS_PER_ROW * MACHINE_W + (SLOTS_PER_ROW - 1) * GAP
    free = np.ones((height, width), dtype=bool)

    if layout == "functional":
        order = sorted(machines, key=_functional_key)
        assign = dict(zip(order, range(len(order))))
    elif layout == "flow":
        if flows is None:
            raise ValueError("flow layout needs the flow table")
        assign = _flow_layout(machines, flows, origins, height, width, seed)
    else:
        raise ValueError(f"unknown layout {layout!r}")

    sites: dict[str, Site] = {}
    for name, slot in assign.items():
        r0, c0 = origins[slot]
        din, dout = _slot_docks((r0, c0))
        sites[name] = Site(name, resource_code(name), resource_kind(name), r0, c0,
                           MACHINE_D, MACHINE_W, din, dout)

    # Store on the left wall, shipping on the right, both mid-height.
    mid = height // 2 - 2
    sites[RAW_STORE] = Site(RAW_STORE, "RAW", "Store", mid, 0, 4, 3, (mid + 1, 3), (mid + 2, 3))
    sites[SHIPPING] = Site(SHIPPING, "SHIP", "Shipping", mid, width - 3, 4, 3,
                           (mid + 1, width - 4), (mid + 2, width - 4))
    for s in sites.values():
        free[s.r0:s.r0 + s.h, s.c0:s.c0 + s.w] = False

    # Parking strip along the bottom wall, every other cell so robots can leave.
    parking = [(height - 1, c) for c in range(MARGIN, width - MARGIN, 2)]
    return Floor(free, sites, parking)


def _functional_key(name: str):
    kind = resource_kind(name)
    num = int(code[1:]) if (code := resource_code(name))[1:].isdigit() else 0
    return (KIND_ORDER.index(kind) if kind in KIND_ORDER else len(KIND_ORDER), num, name)


def _flow_layout(machines, flows, origins, height, width, seed) -> dict[str, int]:
    """Pairwise-swap local search on slot assignment to cut flow-weighted distance.

    Distance is Manhattan between the out dock of the source and the in dock of
    the destination, a close stand-in for aisle distance on this grid.
    """
    mid = height // 2 - 2
    fixed = {RAW_STORE: (mid + 2, 3), SHIPPING: (mid + 1, width - 4)}  # out / in docks
    docks = [_slot_docks(o) for o in origins]
    f = flows[flows["moves"] > 0]

    def cost(assign: dict[str, int]) -> float:
        total = 0.0
        for a, b, m in zip(f["from"], f["to"], f["moves"]):
            pa = fixed.get(a) or docks[assign[a]][1]
            pb = fixed.get(b) or docks[assign[b]][0]
            total += m * (abs(pa[0] - pb[0]) + abs(pa[1] - pb[1]))
        return total

    order = sorted(machines, key=_functional_key)
    assign = dict(zip(order, range(len(order))))
    slots_used = set(assign.values())
    best = cost(assign)
    rng = np.random.default_rng(seed)
    improved = True
    while improved:
        improved = False
        for a in rng.permutation(machines):
            for s in rng.permutation(len(origins)):
                s = int(s)
                if s == assign[a]:
                    continue
                other = next((m for m, sl in assign.items() if sl == s), None)
                old = assign[a]
                assign[a] = s
                if other:
                    assign[other] = old
                c = cost(assign)
                if c < best - 1e-9:
                    best, improved = c, True
                else:
                    assign[a] = old
                    if other:
                        assign[other] = s
    return assign


def moves_to_tasks(moves: pd.DataFrame, floor: Floor, speedup: float) -> pd.DataFrame:
    """Robot tasks for each part move, on a clock ``speedup`` times faster than the log.

    The log covers about three months; replaying it faster raises the number
    of moves per hour, standing in for a busier plant, so the same routings
    can load the robot fleet to a realistic level.
    """
    t0 = moves["ready_at"].min()
    secs = (moves["ready_at"] - t0).dt.total_seconds() / speedup
    src = [floor.sites[a].dock_out for a in moves["from"]]
    dst = [floor.sites[b].dock_in for b in moves["to"]]
    return pd.DataFrame({
        "task_id": [f"T{i:05d}" for i in range(len(moves))],
        "created_step": np.floor(secs).astype(int),
        "case": moves["case"].to_numpy(),
        "part": moves["part"].to_numpy(),
        "from": moves["from"].to_numpy(),
        "to": moves["to"].to_numpy(),
        "ready_at": moves["ready_at"].to_numpy(),
        "pick_row": [c[0] for c in src], "pick_col": [c[1] for c in src],
        "drop_row": [c[0] for c in dst], "drop_col": [c[1] for c in dst],
    })


def layout_cost(floor: Floor, flows: pd.DataFrame) -> float:
    """Total part-travel metres for the log on this floor (true aisle distance)."""
    total = 0.0
    for a, b, m in zip(flows["from"], flows["to"], flows["moves"]):
        d = floor.dist_to(floor.sites[b].dock_in)[floor.sites[a].dock_out]
        total += m * d * floor.cell_size_m
    return total
