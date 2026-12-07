"""Time-stepped AMR fleet simulation on a shop floor.

Each step (1 s) every robot either moves one cell (4-connected) or stays put.
Robots follow the shortest-path distance field to their current target and
only move into a cell no other robot is in, so traffic shows up as waiting.
A robot that has waited ``patience`` steps sidesteps to a random free
neighbour, which breaks head-on standoffs in the aisles.

Robot cycle for one move: parked -> to_pick (source out dock) -> loading ->
to_drop (destination in dock) -> unloading -> back to parking, or straight
to the next move if one is waiting.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .factory import Cell, Floor

IDLE, TO_PICK, LOADING, TO_DROP, UNLOADING, TO_HOME = (
    "idle", "to_pick", "loading", "to_drop", "unloading", "to_home",
)
STATES = [IDLE, TO_PICK, LOADING, TO_DROP, UNLOADING, TO_HOME]
DRIVING = (TO_PICK, TO_DROP, TO_HOME)


@dataclass
class SimConfig:
    robots: int = 6
    steps: int | None = None  # default: until the last task is released + 30 min
    load_s: int = 15
    unload_s: int = 15
    patience: int = 4
    seed: int = 0


@dataclass
class Robot:
    rid: str
    pos: Cell
    home: Cell
    state: str = IDLE
    task: int | None = None
    target: Cell | None = None
    dwell: int = 0
    waited: int = 0
    log_wait: bool = False


@dataclass
class SimResult:
    positions: pd.DataFrame
    tasks: pd.DataFrame
    homes: list[Cell] = field(default_factory=list)


def simulate(floor: Floor, tasks: pd.DataFrame, cfg: SimConfig) -> SimResult:
    """Run the fleet over ``tasks`` (columns: task_id, created_step,
    pick_row, pick_col, drop_row, drop_col; extra columns are kept)."""
    rng = np.random.default_rng(cfg.seed)
    homes = floor.homes(cfg.robots)
    robots = [Robot(f"R-{i + 1:03d}", h, h) for i, h in enumerate(homes)]
    occupied: dict[Cell, Robot] = {r.pos: r for r in robots}

    tasks = tasks.sort_values("created_step", kind="stable").reset_index(drop=True).copy()
    for col in ("assigned_step", "picked_step", "completed_step"):
        tasks[col] = pd.array([pd.NA] * len(tasks), dtype="Int64")
    tasks["robot_id"] = pd.array([pd.NA] * len(tasks), dtype="string")
    pick = list(zip(tasks["pick_row"], tasks["pick_col"]))
    drop = list(zip(tasks["drop_row"], tasks["drop_col"]))
    created = tasks["created_step"].to_numpy()
    ids = tasks["task_id"].to_numpy()
    steps = cfg.steps if cfg.steps is not None else int(created.max()) + 1800

    queue: deque[int] = deque()
    next_task = 0
    rows: list[tuple] = []

    for step in range(steps):
        # 1. Released moves join the queue.
        while next_task < len(tasks) and created[next_task] <= step:
            queue.append(next_task)
            next_task += 1

        # 2. Oldest move goes to the closest free robot.
        free_robots = [r for r in robots if r.state in (IDLE, TO_HOME)]
        while queue and free_robots:
            t = queue.popleft()
            d = floor.dist_to(pick[t])
            best = min(free_robots, key=lambda r: d[r.pos] if d[r.pos] >= 0 else 10**9)
            free_robots.remove(best)
            best.task, best.state, best.target = t, TO_PICK, pick[t]
            tasks.at[t, "assigned_step"] = step
            tasks.at[t, "robot_id"] = best.rid

        # 3. Loading / unloading timers.
        for r in robots:
            if r.state not in (LOADING, UNLOADING):
                continue
            r.dwell -= 1
            if r.dwell > 0:
                continue
            if r.state == LOADING:
                tasks.at[r.task, "picked_step"] = step
                r.state, r.target = TO_DROP, drop[r.task]
            else:
                tasks.at[r.task, "completed_step"] = step
                r.task, r.state, r.target = None, TO_HOME, r.home

        # 4. Movement, robots in random order so nobody always has priority.
        for i in rng.permutation(len(robots)):
            r = robots[i]
            r.log_wait = False
            if r.state not in DRIVING:
                continue
            if r.pos == r.target:
                _arrive(r, cfg)
                continue
            d = floor.dist_to(r.target)
            here = d[r.pos]
            better = [n for n in floor.neighbors(r.pos) if d[n] == here - 1 and n not in occupied]
            if better:
                _move(r, better[rng.integers(len(better))], occupied)
                r.waited = 0
            else:
                r.waited += 1
                r.log_wait = True
                if r.waited >= cfg.patience:
                    side = [n for n in floor.neighbors(r.pos) if n not in occupied and d[n] >= 0]
                    if side:
                        _move(r, side[rng.integers(len(side))], occupied)
                        r.waited = 0
                        r.log_wait = False  # it moved, just not towards the goal
            if r.pos == r.target:
                _arrive(r, cfg)

        # 5. One log row per robot.
        for r in robots:
            x, y = floor.to_xy(r.pos)
            rows.append((step, r.rid, r.pos[0], r.pos[1], x, y, r.state,
                         ids[r.task] if r.task is not None else "", r.log_wait))

    positions = pd.DataFrame(rows, columns=[
        "step", "robot_id", "row", "col", "x_m", "y_m", "state", "task_id", "waiting"])
    return SimResult(positions=positions, tasks=tasks, homes=homes)


def _move(r: Robot, cell: Cell, occupied: dict[Cell, Robot]) -> None:
    del occupied[r.pos]
    occupied[cell] = r
    r.pos = cell


def _arrive(r: Robot, cfg: SimConfig) -> None:
    if r.state == TO_PICK:
        r.state, r.dwell = LOADING, cfg.load_s
    elif r.state == TO_DROP:
        r.state, r.dwell = UNLOADING, cfg.unload_s
    elif r.state == TO_HOME:
        r.state, r.target = IDLE, None
    r.waited = 0


def add_localization_noise(positions: pd.DataFrame, std_m: float, seed: int = 0) -> pd.DataFrame:
    """Add Gaussian x/y error, standing in for a robot's localization (SLAM) error.

    The true ``x_m``/``y_m`` are kept; noisy copies go in ``x_obs``/``y_obs``.
    """
    rng = np.random.default_rng(seed)
    out = positions.copy()
    out["x_obs"] = out["x_m"] + rng.normal(0, std_m, len(out))
    out["y_obs"] = out["y_m"] + rng.normal(0, std_m, len(out))
    return out
