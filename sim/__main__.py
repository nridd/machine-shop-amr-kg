"""Simulate an AMR fleet moving parts between machines, and write its data files.

Examples::

    python -m sim --layout functional --out data/sim/functional
    python -m sim --layout flow --robots 8 --speedup 200 --noise-std 0.3 --out data/sim/flow
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from . import flow_table, layout_cost, load_log, part_moves
from .run import run_once

DEFAULT_LOG = Path("data/raw/Production_Data.csv")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m sim", description=__doc__.splitlines()[0])
    p.add_argument("--log", type=Path, default=DEFAULT_LOG,
                   help=f"production event log CSV (default: {DEFAULT_LOG})")
    p.add_argument("--layout", choices=["functional", "flow"], default="functional",
                   help="machines grouped by type, or placed to cut part travel")
    p.add_argument("--robots", type=int, default=8)
    p.add_argument("--speedup", type=float, default=200,
                   help="replay the log this many times faster than real time")
    p.add_argument("--noise-std", type=float, default=0.0,
                   help="localization noise std in metres (adds x_obs/y_obs columns)")
    p.add_argument("--seed", type=int, default=0, help="seed for robot choices and noise")
    p.add_argument("--layout-seed", type=int, default=0,
                   help="seed for the flow layout search (keep fixed to compare runs on one floor)")
    p.add_argument("--out", type=Path, required=True, help="output directory")
    a = p.parse_args(argv)

    log = load_log(a.log)
    moves = part_moves(log)
    flows = flow_table(moves)
    res = run_once(moves, flows, sorted(log["Resource"].unique()), layout=a.layout,
                   robots=a.robots, speedup=a.speedup, seed=a.seed,
                   layout_seed=a.layout_seed, noise_std=a.noise_std)
    floor, positions = res.floor, res.positions

    out = a.out
    out.mkdir(parents=True, exist_ok=True)
    positions.to_csv(out / "positions.csv", index=False)
    res.tasks.to_csv(out / "tasks.csv", index=False)
    flows.to_csv(out / "flows.csv", index=False)
    (out / "layout.json").write_text(json.dumps(res.layout, indent=1))
    (out / "run_config.json").write_text(json.dumps(
        {k: str(v) if isinstance(v, Path) else v for k, v in vars(a).items()}, indent=2))

    t = res.tasks
    done = t["completed_step"].notna()
    lead = (t.loc[done, "completed_step"] - t.loc[done, "created_step"]).astype(float)
    driving = positions["state"].isin(["to_pick", "to_drop", "to_home"])
    print(f"layout                : {a.layout}  ({layout_cost(floor, flows) / 1000:.1f} km part travel in the log)")
    print(f"moves completed       : {int(done.sum())} / {len(t)}")
    if done.any():
        print(f"move lead time        : median {np.median(lead):.0f} s, p90 {np.percentile(lead, 90):.0f} s")
    print(f"robot time parked     : {(positions['state'] == 'idle').mean():.0%}")
    print(f"driving time waiting  : {positions.loc[driving, 'waiting'].mean():.0%}")
    print(f"simulated time        : {positions['step'].max() / 3600:.1f} h")


if __name__ == "__main__":
    main()
