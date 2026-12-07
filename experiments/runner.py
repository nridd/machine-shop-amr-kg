"""Worker functions for the experiments (separate from __main__ so worker processes can import them)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from kg import analyze
from kg.build import build_graph
from kg.io import make_run
from sim import build_floor, flow_table, load_log, part_moves
from sim.run import run_once

DRIVING = ("to_pick", "to_drop", "to_home")
FRACTION = 0.8

# Set in each worker process by _init.
_CTX: dict = {}


def _init(log_path: str, speedup: float) -> None:
    log = load_log(log_path)
    moves = part_moves(log)
    flows = flow_table(moves)
    resources = sorted(log["Resource"].unique())
    _CTX.update(moves=moves, flows=flows, resources=resources, speedup=speedup,
                floors={lay: build_floor(resources, flows, lay, seed=0) for lay in ("functional", "flow")})


def _sample(seed: int) -> pd.DataFrame:
    moves = _CTX["moves"]
    cases = moves["case"].unique()
    rng = np.random.default_rng(10_000 + seed)
    keep = rng.choice(cases, size=int(round(FRACTION * len(cases))), replace=False)
    return moves[moves["case"].isin(keep)].reset_index(drop=True)


def _sim_metrics(positions: pd.DataFrame, tasks: pd.DataFrame) -> dict:
    done = tasks["completed_step"].notna()
    lead = (tasks.loc[done, "completed_step"] - tasks.loc[done, "created_step"]).astype(float)
    p = positions.sort_values(["robot_id", "step"])
    step = (p.groupby("robot_id")["row"].diff().abs() + p.groupby("robot_id")["col"].diff().abs()).fillna(0)
    driving = p["state"].isin(DRIVING)
    return {
        "moves": len(tasks), "delivered_share": float(done.mean()),
        "median_lead_s": float(np.median(lead)), "mean_lead_s": float(lead.mean()),
        "p90_lead_s": float(np.percentile(lead, 90)),
        "driven_km": float(((step > 0) & driving).sum()) / 1000,
        "wait_share": float(p.loc[driving, "waiting"].mean()),
        "parked_share": float((p["state"] == "idle").mean()),
    }


def _graph_metrics(G) -> tuple[dict, pd.DataFrame]:
    zones = analyze.zone_table(G)
    st = analyze.structure_vs_traffic(zones)
    return {
        "top10_wait_share": st["top10_wait_share_of_all_wait"],
        "rho_betweenness_drive": st["spearman_betweenness_drive"],
        "rho_betweenness_wait": st["spearman_betweenness_wait"],
        "hottest_zone": zones["zone"].iloc[0],
        "top10_zones": " ".join(zones["zone"].head(10)),
        "graph_driven_km": analyze.summary(G)["total_driven_km"],
    }, zones


def layout_job(args) -> tuple[dict, list[dict]]:
    layout, seed, robots, noise_levels = args
    sub = _sample(seed)
    out = run_once(sub, _CTX["flows"], _CTX["resources"], layout=layout, robots=robots,
                   speedup=_CTX["speedup"] / FRACTION, seed=seed, floor=_CTX["floors"][layout],
                   noise_std=max(noise_levels, default=0.0))
    row = {"layout": layout, "seed": seed, "robots": robots, **_sim_metrics(out.positions, out.tasks)}
    G = build_graph(make_run(f"{layout}-{seed}", out.layout, out.positions, out.tasks))
    gm, zones = _graph_metrics(G)
    row.update(gm)

    noise_rows = []
    for std in noise_levels:
        pos = out.positions
        if std != max(noise_levels):  # rescale the stored noise to this level
            scale = std / max(noise_levels)
            pos = pos.assign(x_obs=pos["x_m"] + (pos["x_obs"] - pos["x_m"]) * scale,
                             y_obs=pos["y_m"] + (pos["y_obs"] - pos["y_m"]) * scale)
        Gn = build_graph(make_run(f"{layout}-{seed}-n{std}", out.layout, pos, out.tasks, observed=True))
        gn, zn = _graph_metrics(Gn)
        m = zones.merge(zn, on="zone", suffixes=("", "_obs"))
        noise_rows.append({
            "layout": layout, "seed": seed, "noise_std_m": std,
            "top10_overlap": len(set(zones["zone"].head(10)) & set(zn["zone"].head(10))),
            "same_hottest_zone": gn["hottest_zone"] == gm["hottest_zone"],
            "rho_wait_true_vs_obs": float(m["wait_s"].corr(m["wait_s_obs"], method="spearman")),
            "rho_drive_true_vs_obs": float(m["drive_s"].corr(m["drive_s_obs"], method="spearman")),
            "driven_km_true": gm["graph_driven_km"], "driven_km_obs": gn["graph_driven_km"],
            "skipped_hops": Gn.graph["skipped_hops"],
        })
    return row, noise_rows


def fleet_job(args) -> dict:
    layout, seed, robots = args
    sub = _sample(seed)
    out = run_once(sub, _CTX["flows"], _CTX["resources"], layout=layout, robots=robots,
                   speedup=_CTX["speedup"] / FRACTION, seed=seed, floor=_CTX["floors"][layout])
    return {"layout": layout, "seed": seed, "robots": robots, **_sim_metrics(out.positions, out.tasks)}
