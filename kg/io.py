"""Load a run folder (see docs/data-format.md)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass
class Run:
    name: str
    layout: dict
    positions: pd.DataFrame
    tasks: pd.DataFrame

    @property
    def cell_m(self) -> float:
        return float(self.layout.get("cell_size_m", 1.0))

    @property
    def free(self) -> np.ndarray:
        return np.array([[ch == "." for ch in row] for row in self.layout["grid"]])


def load_run(path: str | Path, observed: bool = False) -> Run:
    """Read a run folder.

    With ``observed=True`` robot cells come from the measured positions
    (``x_obs``/``y_obs``, which carry localization error) instead of the
    true ones, as they would with real robot logs.
    """
    path = Path(path)
    layout = json.loads((path / "layout.json").read_text())
    pos = pd.read_csv(path / "positions.csv", dtype={"task_id": "string"})
    tasks = pd.read_csv(path / "tasks.csv")
    return make_run(path.name, layout, pos, tasks, observed=observed)


def make_run(name: str, layout: dict, positions: pd.DataFrame, tasks: pd.DataFrame,
             observed: bool = False) -> Run:
    """A Run from tables already in memory (same columns as the files)."""
    pos = positions.copy()
    pos["task_id"] = pos["task_id"].fillna("").astype(str)
    tasks = tasks.copy()
    for col in ("assigned_step", "picked_step", "completed_step"):
        if col in tasks:
            tasks[col] = tasks[col].astype("float64")
    path = Path(name)
    if pos["waiting"].dtype != bool:
        pos["waiting"] = pos["waiting"].astype(str).str.lower().eq("true")

    if observed:
        if "x_obs" not in pos:
            raise ValueError(f"{path}: no x_obs/y_obs columns; rerun the simulator with --noise-std")
        cell = float(layout.get("cell_size_m", 1.0))
        pos["row"] = np.clip(np.floor(pos["y_obs"] / cell), 0, layout["height"] - 1).astype(int)
        pos["col"] = np.clip(np.floor(pos["x_obs"] / cell), 0, layout["width"] - 1).astype(int)

    return Run(path.name, layout, pos.sort_values(["robot_id", "step"], ignore_index=True), tasks)
