"""Build the knowledge graph for a run folder, analyze it, and write the results.

    python -m kg data/sim/flow --out data/kg/flow
    python -m kg data/sim/flow-noisy --observed --out data/kg/flow-noisy

Writes graph.graphml (open in Gephi, Neo4j, or networkx), nodes.csv,
edges.csv, one CSV per analysis table, three figures, summary.json, and
findings.md.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import networkx as nx
import pandas as pd

from . import analyze, plot
from .build import build_graph
from .io import load_run


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m kg", description=__doc__.splitlines()[0])
    p.add_argument("run", type=Path, help="run folder (see docs/data-format.md)")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--zone-size", type=int, default=3, help="floor zone side, in cells")
    p.add_argument("--near-m", type=float, default=12.0, help="aisle distance for the 'near' relation")
    p.add_argument("--observed", action="store_true",
                   help="use measured positions (x_obs/y_obs) instead of true ones")
    p.add_argument("--no-figures", action="store_true")
    a = p.parse_args(argv)

    run = load_run(a.run, observed=a.observed)
    G = build_graph(run, zone_size=a.zone_size, near_m=a.near_m)
    out = a.out
    out.mkdir(parents=True, exist_ok=True)

    nx.write_graphml(G, out / "graph.graphml")
    pd.DataFrame([{"id": n, **d} for n, d in G.nodes(data=True)]).to_csv(out / "nodes.csv", index=False)
    pd.DataFrame([{"source": u, "target": v, **d} for u, v, d in G.edges(data=True)]).to_csv(
        out / "edges.csv", index=False)

    zones = analyze.zone_table(G)
    sites = analyze.site_table(G)
    routes = analyze.route_table(G)
    moves_closer = analyze.relocation_suggestions(routes)
    robots = analyze.robot_table(G)
    struct = analyze.structure_vs_traffic(zones)
    hot = zones["zone"].iloc[0]
    hot_routes = analyze.what_uses_zone(G, hot, by="route")
    hot_parts = analyze.what_uses_zone(G, hot, by="part")
    for name, df in [("zones", zones), ("sites", sites), ("routes", routes),
                     ("relocation_suggestions", moves_closer), ("robots", robots),
                     ("hot_zone_routes", hot_routes), ("hot_zone_parts", hot_parts)]:
        df.to_csv(out / f"{name}.csv", index=False)

    summary = {**analyze.summary(G), "observed_positions": a.observed, "zone_size": a.zone_size,
               "structure_vs_traffic": struct, "hottest_zone": hot}
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    (out / "findings.md").write_text(_findings(summary, zones, sites, moves_closer, robots,
                                               hot_routes, hot_parts))

    if not a.no_figures:
        name = run.layout.get("layout", run.name)
        plot.floor_traffic(G, run, out / "floor_traffic.png",
                           title=f"Floor zones: robot traffic and waiting ({name} layout)")
        plot.process_graph(G, run, out / "process_graph.png",
                           title=f"Process layer: part moves between sites ({name} layout)")
        plot.schema(G, out / "schema.png")

    print((out / "findings.md").read_text())


def _md(df: pd.DataFrame, cols: list[str], fmt: dict | None = None) -> str:
    fmt = fmt or {}
    head = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    rows = ""
    for r in df[cols].itertuples(index=False):
        rows += "| " + " | ".join(fmt.get(c, "{}").format(v) for c, v in zip(cols, r)) + " |\n"
    return head + rows


def _findings(s, zones, sites, closer, robots, hot_routes, hot_parts) -> str:
    st = s["structure_vs_traffic"]
    return f"""# Knowledge graph findings: {s['run']}

Graph: {s['nodes']:,} nodes, {s['edges']:,} edges. Node types: {', '.join(f'{k} {v:,}' for k, v in s['node_types'].items())}.

Moves delivered: {s['delivered']:,} / {s['moves']:,}. Median move time {s['median_lead_s']:.0f} s (p90 {s['p90_lead_s']:.0f} s).
Robots drove {s['total_driven_km']:.1f} km and spent {s['total_wait_h']:.1f} h blocked while working on moves.

## Where robots wait

The 10 worst floor zones hold **{st['top10_wait_share_of_all_wait']:.0%}** of all waiting.

{_md(zones.head(8), ['zone', 'x_m', 'y_m', 'drive_s', 'wait_s', 'wait_share', 'betweenness'],
     {'x_m': '{:.1f}', 'y_m': '{:.1f}', 'drive_s': '{:,.0f}', 'wait_s': '{:,.0f}', 'wait_share': '{:.0%}', 'betweenness': '{:.3f}'})}
Floor structure alone (zone betweenness in the aisle graph) vs. what robots did, Spearman rank correlation over {st['zones_with_traffic']} zones with traffic: driving **{st['spearman_betweenness_drive']:.2f}**, waiting **{st['spearman_betweenness_wait']:.2f}**.

### What uses the worst zone ({s['hottest_zone']})

{_md(hot_routes, ['route', 'robot_seconds', 'share'], {'robot_seconds': '{:,}', 'share': '{:.0%}'})}
{_md(hot_parts, ['part', 'robot_seconds', 'share'], {'robot_seconds': '{:,}', 'share': '{:.0%}'})}
## Hub sites (PageRank on part flow)

{_md(sites.head(6), ['site', 'kind', 'moves_in', 'moves_out', 'feeds_from', 'feeds_to', 'pagerank'], {'pagerank': '{:.3f}'})}
## Machine pairs worth moving closer

Busy routes longer than the median, ranked by the robot travel saved if the pair were 10 m apart.

{_md(closer, ['from', 'to', 'moves', 'aisle_m', 'mean_wait_s', 'saving_m_if_10m_apart'],
     {'aisle_m': '{:.0f}', 'mean_wait_s': '{:.1f}', 'saving_m_if_10m_apart': '{:,.0f}'})}
## Robots

{_md(robots, ['robot', 'moves', 'busy_share', 'wait_share_of_driving'], {'busy_share': '{:.0%}', 'wait_share_of_driving': '{:.0%}'})}"""


if __name__ == "__main__":
    main()
