"""Questions a plant manager can ask of the knowledge graph."""
from __future__ import annotations

import networkx as nx
import numpy as np
import pandas as pd

from .build import subgraph


def _nodes(G, kind: str) -> list[tuple[str, dict]]:
    return [(n, d) for n, d in G.nodes(data=True) if d["type"] == kind]


# ---- floor --------------------------------------------------------------
def zone_table(G: nx.MultiDiGraph) -> pd.DataFrame:
    """Every floor zone: traffic, waiting, and how central it is in the aisle network.

    ``betweenness`` is the share of shortest dock-to-dock paths through the
    zone, computed from the floor alone, before any robot moves.
    """
    A = subgraph(G, "adjacent_to").to_undirected()
    btw = nx.betweenness_centrality(A, weight="distance_m", normalized=True)
    cross = {}
    for u, v, k, a in G.edges(keys=True, data=True):
        if k == "adjacent_to":
            cross[v] = cross.get(v, 0) + a["traversals"]
    rows = []
    for n, d in _nodes(G, "FloorZone"):
        rows.append({"zone": d["label"], "x_m": d["x"], "y_m": d["y"], "area_m2": d["area_m2"],
                     "drive_s": d["drive_s"], "wait_s": d["wait_s"],
                     "wait_share": d["wait_s"] / d["drive_s"] if d["drive_s"] else 0.0,
                     "entries": cross.get(n, 0), "betweenness": btw.get(n, 0.0)})
    return pd.DataFrame(rows).sort_values("wait_s", ascending=False, ignore_index=True)


def structure_vs_traffic(zones: pd.DataFrame) -> dict:
    """Does floor structure alone (betweenness) predict where robots drive and wait?"""
    z = zones[zones["drive_s"] > 0]
    return {
        "zones_with_traffic": int(len(z)),
        "spearman_betweenness_drive": float(z["betweenness"].corr(z["drive_s"], method="spearman")),
        "spearman_betweenness_wait": float(z["betweenness"].corr(z["wait_s"], method="spearman")),
        "top10_wait_share_of_all_wait": float(z["wait_s"].nlargest(10).sum() / max(z["wait_s"].sum(), 1)),
    }


# ---- machines and routes -----------------------------------------------
def site_table(G: nx.MultiDiGraph) -> pd.DataFrame:
    F = subgraph(G, "feeds")
    pr = nx.pagerank(F, weight="moves") if F.number_of_edges() else {}
    near = subgraph(G, "near")
    rows = []
    for n, d in _nodes(G, "Site"):
        rows.append({
            "site": d["label"], "name": d["name"], "kind": d["kind"],
            "moves_in": sum(a["moves"] for _, _, a in F.in_edges(n, data=True)) if n in F else 0,
            "moves_out": sum(a["moves"] for _, _, a in F.out_edges(n, data=True)) if n in F else 0,
            "feeds_from": F.in_degree(n) if n in F else 0,
            "feeds_to": F.out_degree(n) if n in F else 0,
            "pagerank": pr.get(n, 0.0),
            "sites_within_near_m": near.out_degree(n) if n in near else 0,
        })
    return pd.DataFrame(rows).sort_values("pagerank", ascending=False, ignore_index=True)


def route_table(G: nx.MultiDiGraph) -> pd.DataFrame:
    """Every machine-to-machine route: volume, aisle distance, and how moves fared."""
    stats = {}
    for n, d in _nodes(G, "Move"):
        src = next(v for _, v, k in G.out_edges(n, keys=True) if k == "picks_up_at")
        dst = next(v for _, v, k in G.out_edges(n, keys=True) if k == "delivers_to")
        stats.setdefault((src, dst), []).append((d["lead_s"], d["wait_s"], d["driven_m"]))
    rows = []
    for u, v, k, a in G.edges(keys=True, data=True):
        if k != "feeds":
            continue
        s = np.array(stats.get((u, v), [(np.nan, np.nan, np.nan)]), dtype=float)
        rows.append({"from": G.nodes[u]["label"], "to": G.nodes[v]["label"], "moves": a["moves"],
                     "aisle_m": a["aisle_m"], "travel_m": a["moves"] * a["aisle_m"],
                     "median_lead_s": float(np.nanmedian(s[:, 0])), "mean_wait_s": float(np.nanmean(s[:, 1])),
                     "mean_driven_m": float(np.nanmean(s[:, 2]))})
    t = pd.DataFrame(rows).sort_values("travel_m", ascending=False, ignore_index=True)
    t["travel_share"] = t["travel_m"] / t["travel_m"].sum()
    return t


def relocation_suggestions(routes: pd.DataFrame, top: int = 8) -> pd.DataFrame:
    """Busy routes that are long: the machine pairs most worth moving closer.

    Excludes the store and shipping, which sit on fixed walls.
    """
    fixed = {"RAW", "SHIP"}
    r = routes[~routes["from"].isin(fixed) & ~routes["to"].isin(fixed)].copy()
    r = r[r["aisle_m"] > r["aisle_m"].median()]
    # Saving if the pair were 10 m apart (a neighbouring slot across the aisle).
    r["saving_m_if_10m_apart"] = r["moves"] * (r["aisle_m"] - 10).clip(lower=0)
    return r.sort_values("saving_m_if_10m_apart", ascending=False).head(top).reset_index(drop=True)


def robot_table(G: nx.MultiDiGraph) -> pd.DataFrame:
    carried = {}
    for u, v, k in G.edges(keys=True):
        if k == "carried_by":
            carried[v] = carried.get(v, 0) + 1
    rows = [{"robot": d["label"], "moves": carried.get(n, 0), "busy_share": d["busy_share"],
             "wait_share_of_driving": d["wait_share"]} for n, d in _nodes(G, "Robot")]
    return pd.DataFrame(rows).sort_values("robot", ignore_index=True)


# ---- knowledge-graph queries ---------------------------------------------
def what_uses_zone(G: nx.MultiDiGraph, zone: str, by: str = "route", top: int = 5) -> pd.DataFrame:
    """Which routes (or part types) account for the robot time spent in a zone.

    Walks zone <-passes_through- move -picks_up_at/delivers_to-> site.
    """
    zid = zone if zone.startswith("zone:") else f"zone:{zone}"
    tally: dict[str, float] = {}
    for m, _, k, a in G.in_edges(zid, keys=True, data=True):
        if k != "passes_through":
            continue
        if by == "part":
            key = G.nodes[m]["part"]
        else:
            src = next(v for _, v, kk in G.out_edges(m, keys=True) if kk == "picks_up_at")
            dst = next(v for _, v, kk in G.out_edges(m, keys=True) if kk == "delivers_to")
            key = f"{G.nodes[src]['label']} → {G.nodes[dst]['label']}"
        tally[key] = tally.get(key, 0) + a["seconds"]
    s = pd.Series(tally, name="robot_seconds").sort_values(ascending=False)
    out = s.head(top).reset_index().rename(columns={"index": by})
    out["share"] = out["robot_seconds"] / s.sum() if s.sum() else 0.0
    return out


def sites_near(G: nx.MultiDiGraph, code: str) -> pd.DataFrame:
    sid = f"site:{code}"
    rows = [{"site": G.nodes[v]["label"], "kind": G.nodes[v]["kind"], "aisle_m": a["distance_m"]}
            for _, v, k, a in G.out_edges(sid, keys=True, data=True) if k == "near"]
    return pd.DataFrame(rows, columns=["site", "kind", "aisle_m"]).sort_values("aisle_m", ignore_index=True)


def routing_of(G: nx.MultiDiGraph, work_order: str) -> list[str]:
    """Sites a work order visits, in order."""
    wid = f"workorder:{work_order}"
    seq = []
    for _, v, k, a in G.out_edges(wid, keys=True, data=True):
        if k == "visits":
            seq += [(int(s), G.nodes[v]["label"]) for s in a["seq"].split(",")]
    return [label for _, label in sorted(seq)]


def summary(G: nx.MultiDiGraph) -> dict:
    moves = [d for _, d in _nodes(G, "Move")]
    lead = np.array([m["lead_s"] for m in moves if m["delivered"]])
    types: dict[str, int] = {}
    for _, d in G.nodes(data=True):
        types[d["type"]] = types.get(d["type"], 0) + 1
    rels: dict[str, int] = {}
    for _, _, k in G.edges(keys=True):
        rels[k] = rels.get(k, 0) + 1
    return {
        "run": G.graph["run"], "nodes": G.number_of_nodes(), "edges": G.number_of_edges(),
        "node_types": types, "relations": rels,
        "moves": len(moves), "delivered": int(len(lead)),
        "median_lead_s": float(np.median(lead)) if len(lead) else None,
        "p90_lead_s": float(np.percentile(lead, 90)) if len(lead) else None,
        "total_driven_km": sum(m["driven_m"] for m in moves) / 1000,
        "total_wait_h": sum(m["wait_s"] for m in moves) / 3600,
        "skipped_hops": G.graph.get("skipped_hops", 0),
    }
