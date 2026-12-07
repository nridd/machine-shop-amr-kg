"""Repeated experiments with statistics: layouts, fleet size, and position noise.

    python -m experiments --out data/experiments

Each replicate draws a random 80% of the work orders (without replacement)
and a fresh robot seed, and replays its moves at the same move rate as the
full log. Variation between replicates therefore reflects both the
production mix and the robots' random choices. Machine layouts stay fixed
(built once from the full log).

Experiments
  layouts  both layouts, ``--seeds`` replicates each, paired by replicate,
           with the knowledge graph built on every run
  fleet    both layouts x ``--fleet`` robot counts x ``--fleet-seeds``
  noise    on the layouts runs: rebuild the graph from noisy positions at each
           ``--noise`` level and compare with the graph from true positions
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from .runner import FRACTION, _init, fleet_job, layout_job
from .stats import write_report

def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m experiments", description=__doc__.splitlines()[0])
    p.add_argument("--log", default="data/raw/Production_Data.csv")
    p.add_argument("--out", type=Path, default=Path("data/experiments"))
    p.add_argument("--seeds", type=int, default=20, help="replicates per layout")
    p.add_argument("--robots", type=int, default=8)
    p.add_argument("--speedup", type=float, default=200)
    p.add_argument("--fleet", type=int, nargs="*", default=[5, 6, 7, 8, 10, 12])
    p.add_argument("--fleet-seeds", type=int, default=6)
    p.add_argument("--noise", type=float, nargs="*", default=[0.3, 1.0])
    p.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = p.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)

    layout_args = [(lay, s, a.robots, a.noise) for lay in ("functional", "flow") for s in range(a.seeds)]
    fleet_args = [(lay, s, r) for lay in ("functional", "flow") for r in a.fleet for s in range(a.fleet_seeds)]
    with ProcessPoolExecutor(a.jobs, initializer=_init, initargs=(a.log, a.speedup)) as ex:
        layout_res = list(ex.map(layout_job, layout_args))
        print(f"layouts: {len(layout_res)} runs")
        fleet_res = list(ex.map(fleet_job, fleet_args))
        print(f"fleet: {len(fleet_res)} runs")

    runs = pd.DataFrame([r for r, _ in layout_res])
    noise = pd.DataFrame([n for _, ns in layout_res for n in ns])
    fleet = pd.DataFrame(fleet_res)
    runs.to_csv(a.out / "layout_runs.csv", index=False)
    noise.to_csv(a.out / "noise_runs.csv", index=False)
    fleet.to_csv(a.out / "fleet_runs.csv", index=False)
    (a.out / "config.json").write_text(json.dumps(
        {**{k: str(v) if isinstance(v, Path) else v for k, v in vars(a).items()}, "fraction": FRACTION}, indent=2))
    write_report(runs, noise, fleet, a.out)
    print((a.out / "results.md").read_text())


if __name__ == "__main__":
    main()
