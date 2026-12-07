"""One simulation run, in memory: the steps behind ``python -m sim``."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .factory import Floor, build_floor, moves_to_tasks
from .simulator import SimConfig, add_localization_noise, simulate


@dataclass
class RunOutput:
    floor: Floor
    layout: dict  # layout.json contents (see docs/data-format.md)
    positions: pd.DataFrame
    tasks: pd.DataFrame


def layout_dict(floor: Floor, layout: str, homes: list) -> dict:
    return {
        "height": floor.h, "width": floor.w, "cell_size_m": floor.cell_size_m,
        "layout": layout,
        "grid": ["".join("." if c else "@" for c in row) for row in floor.free],
        "sites": [{
            "name": s.name, "code": s.code, "kind": s.kind,
            "r0": s.r0, "c0": s.c0, "h": s.h, "w": s.w,
            "dock_in": list(s.dock_in), "dock_out": list(s.dock_out),
        } for s in floor.sites.values()],
        "parking": [list(map(int, c)) for c in homes],
    }


def run_once(moves: pd.DataFrame, flows: pd.DataFrame, resources: list[str], *,
             layout: str = "functional", robots: int = 8, speedup: float = 200,
             seed: int = 0, layout_seed: int = 0, noise_std: float = 0.0,
             floor: Floor | None = None) -> RunOutput:
    """Lay out the floor, simulate the fleet, and optionally add position noise.

    ``layout_seed`` fixes the machine placement, and ``seed`` drives the
    robots' random choices and the noise, so runs with different seeds
    compare the same floor. Pass ``floor`` to reuse an already built one.
    """
    floor = floor or build_floor(resources, flows, layout, seed=layout_seed)
    tasks = moves_to_tasks(moves, floor, speedup)
    res = simulate(floor, tasks, SimConfig(robots=robots, seed=seed))
    positions = res.positions
    if noise_std > 0:
        positions = add_localization_noise(positions, noise_std, seed=seed)
    return RunOutput(floor, layout_dict(floor, layout, res.homes), positions, res.tasks)
