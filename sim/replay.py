"""Build a self-contained HTML replay of one or more simulation runs.

    python -m sim.replay data/sim/functional data/sim/flow \\
        --labels "Grouped by machine type" "Placed by part flow" --out data/sim/replay.html

The page shows the runs side by side: robots moving between machines, or the
traffic/waiting heat built up so far, with a shared play/scrub control.
"""
from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .simulator import STATES

TEMPLATE = Path(__file__).with_name("replay_template.html")


def pack_run(run_dir: Path, label: str) -> dict:
    layout = json.loads((run_dir / "layout.json").read_text())
    pos = pd.read_csv(run_dir / "positions.csv")
    tasks = pd.read_csv(run_dir / "tasks.csv")
    if layout["height"] > 255 or layout["width"] > 255:
        raise ValueError("replay packs rows/cols into one byte; floor is larger than 255 m")

    robots = sorted(pos["robot_id"].unique())
    steps = int(pos["step"].max()) + 1
    pos = pos.sort_values(["step", "robot_id"])
    code = pos["state"].map({s: i for i, s in enumerate(STATES)}).to_numpy()
    code = code | (pos["waiting"].to_numpy().astype(int) << 3)
    frames = np.stack([pos["row"].to_numpy(), pos["col"].to_numpy(), code], axis=1)
    frames = frames.astype(np.uint8).reshape(steps, len(robots), 3)

    # Moves in + out of each site, for shading busy machines.
    traffic = pd.concat([tasks["from"], tasks["to"]]).value_counts()
    sites = [{**s, "moves": int(traffic.get(s["name"], 0))} for s in layout["sites"]]

    done = tasks["completed_step"].notna()
    return {
        "label": label,
        "h": layout["height"],
        "w": layout["width"],
        "grid": layout["grid"],
        "sites": sites,
        "steps": steps,
        "robots": robots,
        "frames": base64.b64encode(frames.tobytes()).decode(),
        "created": tasks["created_step"].astype(int).tolist(),
        "doneAt": tasks["completed_step"].fillna(-1).astype(int).tolist(),
        "nDone": int(done.sum()),
    }


def build(run_dirs: list[Path], labels: list[str], title: str, speedup: float | None) -> str:
    runs = [pack_run(d, l) for d, l in zip(run_dirs, labels)]
    html = TEMPLATE.read_text()
    data = json.dumps({"title": title, "states": STATES, "speedup": speedup, "runs": runs},
                      separators=(",", ":"))
    return html.replace("__TITLE__", title).replace("/*__DATA__*/null", data)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m sim.replay", description=__doc__.splitlines()[0])
    p.add_argument("runs", nargs="+", type=Path, help="simulation output directories")
    p.add_argument("--labels", nargs="+", help="one label per run (default: folder names)")
    p.add_argument("--title", default="Machine Shop Robot Replay")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    labels = a.labels or [d.name for d in a.runs]
    if len(labels) != len(a.runs):
        p.error("give one label per run")
    cfg = json.loads((a.runs[0] / "run_config.json").read_text())
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(build(a.runs, labels, a.title, cfg.get("speedup")))
    print(f"wrote {a.out} ({a.out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
