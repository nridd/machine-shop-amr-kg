"""Build the spatial knowledge graph for one run.

The graph is a ``networkx.MultiDiGraph``. Every node has a ``type`` and
every edge a ``rel`` (also used as the edge key), so one graph holds three
layers that can be queried together:

Spatial layer (from the floor)
    FloorZone   a square patch of drivable floor (``zone_size`` cells a side);
                the abstraction that turns millions of x/y samples into a
                graph a manager can read
    Site        machine, quality check, packing, store or shipping
    SiteType    process type (Grinding, Quality Check, ...)
    Dock        where robots drop off (in) or pick up (out) at a site
    Parking     a robot parking spot

    zone  -adjacent_to->  zone       drivable border between patches (both ways)
    site  -instance_of->  site type
    site  -has_dock->     dock
    dock  -located_in->   zone
    parking -located_in-> zone
    site  -near->         site       aisle distance dock-to-dock <= ``near_m``

Process layer (from the production log)
    WorkOrder, PartType
    work order -of_part->    part type
    work order -visits->     site        (``seq`` = order in the routing)
    site       -feeds->      site        (``moves`` = part moves between them)
    site       -processes->  part type   (``visits``)

Movement layer (from robot positions)
    Robot, Move (one per part move)
    robot -parks_at->       parking
    move  -picks_up_at->    site
    move  -delivers_to->    site
    move  -carried_by->     robot
    move  -part_of->        work order
    move  -passes_through-> zone        (``seconds`` spent there while driving)

    zone -adjacent_to-> zone edges carry ``traversals`` (robot crossings in
    that direction); zone nodes carry ``drive_s`` (robot-seconds driving
    there) and ``wait_s`` (robot-seconds blocked there).
"""
from __future__ import annotations

from collections import deque

import networkx as nx
import numpy as np
import pandas as pd

from .io import Run

DRIVING = {"to_pick", "to_drop", "to_home"}


def zone_id(r: int, c: int, size: int) -> str:
    return f"zone:{r // size:02d}-{c // size:02d}"


def build_graph(run: Run, zone_size: int = 3, near_m: float = 12.0) -> nx.MultiDiGraph:
    G = nx.MultiDiGraph(run=run.name, zone_size=zone_size, near_m=near_m, cell_m=run.cell_m)
    _add_floor(G, run, zone_size)
    dist = _add_sites(G, run, zone_size, near_m)
    _add_process(G, run, dist)
    _add_movement(G, run, zone_size)
    return G


def add_edge(G: nx.MultiDiGraph, u: str, v: str, rel: str, **attrs) -> None:
    G.add_edge(u, v, key=rel, rel=rel, **attrs)


# ---- spatial layer ------------------------------------------------------
def _add_floor(G, run: Run, size: int) -> None:
    free, cell = run.free, run.cell_m
    h, w = free.shape
    cells: dict[str, list[tuple[int, int]]] = {}
    for r, c in zip(*np.nonzero(free)):
        cells.setdefault(zone_id(r, c, size), []).append((int(r), int(c)))
    for z, cs in cells.items():
        rows, cols = zip(*cs)
        G.add_node(z, type="FloorZone", label=z.split(":")[1], cells=len(cs),
                   area_m2=len(cs) * cell * cell,
                   x=(np.mean(cols) + 0.5) * cell, y=(np.mean(rows) + 0.5) * cell,
                   drive_s=0.0, wait_s=0.0)
    for r, c in zip(*np.nonzero(free)):
        for rr, cc in ((r + 1, c), (r, c + 1)):
            if rr < h and cc < w and free[rr, cc]:
                a, b = zone_id(r, c, size), zone_id(rr, cc, size)
                if a != b and not G.has_edge(a, b, "adjacent_to"):
                    d = float(np.hypot(G.nodes[a]["x"] - G.nodes[b]["x"], G.nodes[a]["y"] - G.nodes[b]["y"]))
                    add_edge(G, a, b, "adjacent_to", distance_m=d, traversals=0)
                    add_edge(G, b, a, "adjacent_to", distance_m=d, traversals=0)


def _bfs(free: np.ndarray, src: tuple[int, int]) -> np.ndarray:
    h, w = free.shape
    dist = np.full((h, w), -1, dtype=np.int32)
    dist[src] = 0
    q = deque([src])
    while q:
        r, c = q.popleft()
        for rr, cc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if 0 <= rr < h and 0 <= cc < w and free[rr, cc] and dist[rr, cc] < 0:
                dist[rr, cc] = dist[r, c] + 1
                q.append((rr, cc))
    return dist


def _add_sites(G, run: Run, size: int, near_m: float) -> dict[tuple[str, str], float]:
    """Sites, types, docks, parking, and ``near`` edges. Returns aisle distances (m)."""
    cell = run.cell_m
    sites = run.layout["sites"]
    for s in sites:
        sid = f"site:{s['code']}"
        G.add_node(sid, type="Site", label=s["code"], name=s["name"], kind=s["kind"],
                   x=(s["c0"] + s["w"] / 2) * cell, y=(s["r0"] + s["h"] / 2) * cell)
        tid = f"sitetype:{s['kind']}"
        G.add_node(tid, type="SiteType", label=s["kind"])
        add_edge(G, sid, tid, "instance_of")
        for role in ("in", "out"):
            r, c = s[f"dock_{role}"]
            did = f"dock:{s['code']}:{role}"
            G.add_node(did, type="Dock", label=f"{s['code']} {role}", role=role,
                       row=r, col=c, x=(c + 0.5) * cell, y=(r + 0.5) * cell)
            add_edge(G, sid, did, "has_dock", role=role)
            add_edge(G, did, zone_id(r, c, size), "located_in")
    for i, (r, c) in enumerate(run.layout["parking"]):
        pid = f"parking:P{i + 1:02d}"
        G.add_node(pid, type="Parking", label=f"P{i + 1}", row=r, col=c,
                   x=(c + 0.5) * cell, y=(r + 0.5) * cell)
        add_edge(G, pid, zone_id(r, c, size), "located_in")

    # Aisle distance from each site's out dock to every other site's in dock.
    free = run.free
    dist: dict[tuple[str, str], float] = {}
    for a in sites:
        field = _bfs(free, tuple(a["dock_out"]))
        for b in sites:
            if a is b:
                continue
            d = field[tuple(b["dock_in"])]
            if d >= 0:
                dist[(a["name"], b["name"])] = float(d) * cell
                if d * cell <= near_m:
                    add_edge(G, f"site:{a['code']}", f"site:{b['code']}", "near", distance_m=float(d) * cell)
    return dist


# ---- process layer ------------------------------------------------------
def _add_process(G, run: Run, dist: dict) -> None:
    code = {s["name"]: s["code"] for s in run.layout["sites"]}
    t = run.tasks.sort_values(["case", "created_step"], kind="stable")

    for (a, b), g in t.groupby(["from", "to"]):
        add_edge(G, f"site:{code[a]}", f"site:{code[b]}", "feeds",
                 moves=len(g), aisle_m=dist.get((a, b), float("nan")))

    for case, g in t.groupby("case", sort=False):
        wo = f"workorder:{case}"
        part = g["part"].iloc[0]
        G.add_node(wo, type="WorkOrder", label=case, moves=len(g))
        G.add_node(f"part:{part}", type="PartType", label=part)
        add_edge(G, wo, f"part:{part}", "of_part")
        for seq, site in enumerate(g["to"], start=1):
            # A work order can revisit a site; keep one edge with every position.
            sid = f"site:{code[site]}"
            if G.has_edge(wo, sid, "visits"):
                G.edges[wo, sid, "visits"]["seq"] += f",{seq}"
            else:
                add_edge(G, wo, sid, "visits", seq=str(seq))

    for (site, part), g in t.groupby(["to", "part"]):
        add_edge(G, f"site:{code[site]}", f"part:{part}", "processes", visits=len(g))


# ---- movement layer -----------------------------------------------------
def _add_movement(G, run: Run, size: int) -> None:
    p = run.positions
    code = {s["name"]: s["code"] for s in run.layout["sites"]}
    zones = [zone_id(r, c, size) for r, c in zip(p["row"], p["col"])]
    p = p.assign(zone=zones, driving=p["state"].isin(DRIVING))
    known = p["zone"].map(lambda z: z in G)  # noisy samples can land on a machine

    # Robot-seconds driving and waiting in each zone.
    d = p[p["driving"] & known]
    for z, n in d.groupby("zone").size().items():
        G.nodes[z]["drive_s"] = float(n)
    for z, n in d[d["waiting"]].groupby("zone").size().items():
        G.nodes[z]["wait_s"] = float(n)

    # Zone-to-zone crossings, per robot, between consecutive samples.
    p_known = p[known]
    same_robot = p_known["robot_id"].eq(p_known["robot_id"].shift())
    prev = p_known["zone"].shift()
    hops = p_known[same_robot & p_known["zone"].ne(prev)].assign(prev=prev)
    skipped = 0
    for (a, b), n in hops.groupby(["prev", "zone"]).size().items():
        if G.has_edge(a, b, "adjacent_to"):
            G.edges[a, b, "adjacent_to"]["traversals"] += int(n)
        else:
            skipped += int(n)  # jump over a zone: noise, or a sampling gap
    G.graph["skipped_hops"] = skipped

    # Robots and their parking spots.
    parking = {(n["row"], n["col"]): k for k, n in G.nodes(data=True) if n["type"] == "Parking"}
    for rid, g in p.groupby("robot_id"):
        G.add_node(f"robot:{rid}", type="Robot", label=rid,
                   busy_share=float((g["state"] != "idle").mean()),
                   wait_share=float(g.loc[g["driving"], "waiting"].mean()) if g["driving"].any() else 0.0)
        # Home = the cell where the robot spends most of its parked time.
        idle = g[g["state"] == "idle"]
        if len(idle):
            home = idle.groupby(["row", "col"]).size().idxmax()
            home = (int(home[0]), int(home[1]))
            if home in parking:
                add_edge(G, f"robot:{rid}", parking[home], "parks_at")

    # One node per move, linked to sites, robot, work order and the zones it crossed.
    on_task = p[p["task_id"] != ""]
    moved = (on_task.groupby("robot_id")["row"].diff().abs() + on_task.groupby("robot_id")["col"].diff().abs()).fillna(0)
    on_task = on_task.assign(moved=(moved > 0) & on_task["driving"])
    per_move = on_task.groupby("task_id").agg(
        wait_s=("waiting", "sum"), driven_cells=("moved", "sum"))
    through = on_task[on_task["driving"] & known.loc[on_task.index]].groupby(["task_id", "zone"]).size()

    for row in run.tasks.to_dict("records"):
        tid = row["task_id"]
        mid = f"move:{tid}"
        done = not pd.isna(row["completed_step"])
        stats = per_move.loc[tid] if tid in per_move.index else None
        G.add_node(mid, type="Move", label=tid, part=row["part"],
                   lead_s=float(row["completed_step"] - row["created_step"]) if done else float("nan"),
                   wait_s=float(stats["wait_s"]) if stats is not None else 0.0,
                   driven_m=float(stats["driven_cells"]) * run.cell_m if stats is not None else 0.0,
                   delivered=bool(done))
        add_edge(G, mid, f"site:{code[row['from']]}", "picks_up_at")
        add_edge(G, mid, f"site:{code[row['to']]}", "delivers_to")
        add_edge(G, mid, f"workorder:{row['case']}", "part_of")
        if isinstance(row["robot_id"], str):
            add_edge(G, mid, f"robot:{row['robot_id']}", "carried_by")
    for (tid, z), n in through.items():
        add_edge(G, f"move:{tid}", z, "passes_through", seconds=int(n))


def subgraph(G: nx.MultiDiGraph, rel: str) -> nx.DiGraph:
    """The simple directed graph of one relation, with its edge attributes."""
    H = nx.DiGraph()
    for u, v, k, a in G.edges(keys=True, data=True):
        if k == rel:
            H.add_node(u, **G.nodes[u])
            H.add_node(v, **G.nodes[v])
            H.add_edge(u, v, **a)
    return H
