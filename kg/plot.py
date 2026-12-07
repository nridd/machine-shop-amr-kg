"""Figures for the report: floor traffic graph, process graph, and graph schema."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from .build import subgraph  # noqa: E402
from .io import Run  # noqa: E402

FLOOR, MACHINE, INK, MUTED = "#e9ecee", "#6b7b88", "#1c2125", "#5a646b"
WAIT_CMAP = LinearSegmentedColormap.from_list("wait", ["#f1d27a", "#e8590c", "#a61e1e"])
KIND_COLORS = {
    "Turning & Milling": "#1c7ed6", "Turning": "#4dabf7", "Milling": "#74c0fc",
    "Grinding": "#2b8a3e", "Lapping": "#69db7c", "Laser Marking": "#9c36b5",
    "Wire Cutting": "#cc5de8", "Sinking": "#e599f7", "Heat Treatment": "#e8590c",
    "Deburring": "#fab005", "Quality Check": "#c92a2a", "Packing": "#495057",
    "Store": "#868e96", "Shipping": "#868e96", "Other": "#adb5bd",
}


def _floor(ax, run: Run, label_sites: bool = True) -> None:
    free = run.free
    ax.imshow(np.where(free, 1.0, 0.0), cmap=matplotlib.colors.ListedColormap([MACHINE, FLOOR]),
              extent=(0, free.shape[1] * run.cell_m, free.shape[0] * run.cell_m, 0), interpolation="nearest")
    if label_sites:
        for s in run.layout["sites"]:
            ax.text((s["c0"] + s["w"] / 2) * run.cell_m, (s["r0"] + s["h"] / 2) * run.cell_m, s["code"],
                    ha="center", va="center", fontsize=6.5, color="white", fontweight="bold")
    ax.set_xlim(0, free.shape[1] * run.cell_m)
    ax.set_ylim(free.shape[0] * run.cell_m, 0)
    ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    for side in ax.spines.values():
        side.set_visible(False)


def floor_traffic(G: nx.MultiDiGraph, run: Run, path: Path, title: str | None = None) -> None:
    """Zone graph over the floor: edge width = robot crossings, node size = driving
    time, node colour = waiting time."""
    fig, ax = plt.subplots(figsize=(11, 5.6), dpi=160)
    _floor(ax, run)
    zones = {n: d for n, d in G.nodes(data=True) if d["type"] == "FloorZone"}
    trav = {}
    for u, v, k, a in G.edges(keys=True, data=True):
        if k == "adjacent_to":
            key = tuple(sorted((u, v)))
            trav[key] = trav.get(key, 0) + a["traversals"]
    tmax = max(trav.values()) or 1
    for (u, v), t in trav.items():
        ax.plot([zones[u]["x"], zones[v]["x"]], [zones[u]["y"], zones[v]["y"]], color=INK,
                alpha=0.15 + 0.6 * (t / tmax) ** 0.5, lw=0.3 + 4.5 * (t / tmax) ** 0.5,
                solid_capstyle="round", zorder=2)
    xs = [d["x"] for d in zones.values()]
    ys = [d["y"] for d in zones.values()]
    drive = np.array([d["drive_s"] for d in zones.values()])
    wait = np.array([d["wait_s"] for d in zones.values()])
    sizes = 6 + 260 * np.sqrt(drive / max(drive.max(), 1))
    sc = ax.scatter(xs, ys, s=sizes, c=wait / 3600, cmap=WAIT_CMAP, edgecolors="white",
                    linewidths=0.5, zorder=3, vmin=0)
    cb = fig.colorbar(sc, ax=ax, fraction=0.025, pad=0.01)
    cb.set_label("Robot-hours waiting in zone", fontsize=8)
    cb.ax.tick_params(labelsize=7)
    ax.set_title(title or "Floor zones: robot traffic and waiting", fontsize=11, loc="left", color=INK, pad=16)
    ax.text(0, 1.005, "Node = 3 × 3 m floor zone (size: robot driving time). Line = zone border (width: robot crossings).",
            transform=ax.transAxes, fontsize=7.5, color=MUTED, va="bottom")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def process_graph(G: nx.MultiDiGraph, run: Run, path: Path, top_edges: int = 45, title: str | None = None) -> None:
    """Sites at their floor positions; arrows = part moves between them."""
    F = subgraph(G, "feeds")
    fig, ax = plt.subplots(figsize=(11, 5.6), dpi=160)
    _floor(ax, run, label_sites=False)
    pos = {n: (G.nodes[n]["x"], G.nodes[n]["y"]) for n in F}
    edges = sorted(F.edges(data=True), key=lambda e: -e[2]["moves"])[:top_edges]
    mmax = edges[0][2]["moves"]
    nx.draw_networkx_edges(F, pos, edgelist=[(u, v) for u, v, _ in edges], ax=ax,
                           width=[0.4 + 5 * (a["moves"] / mmax) ** 0.7 for _, _, a in edges],
                           edge_color=INK, alpha=0.55, arrows=True, arrowsize=7,
                           connectionstyle="arc3,rad=0.12", node_size=200)
    pr = nx.pagerank(F, weight="moves")
    kinds = [G.nodes[n]["kind"] for n in F]
    nx.draw_networkx_nodes(F, pos, ax=ax, node_size=[60 + 1800 * pr[n] for n in F],
                           node_color=[KIND_COLORS.get(k, "#adb5bd") for k in kinds],
                           edgecolors="white", linewidths=0.8)
    for n in F:
        x, y = pos[n]
        ax.text(x, y + 1.1 + 9 * pr[n], G.nodes[n]["label"], ha="center", va="top", fontsize=6.5,
                color=INK, fontweight="bold", zorder=5,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))
    seen = sorted(set(kinds), key=list(KIND_COLORS).index)
    ax.legend(handles=[plt.Line2D([], [], marker="o", ls="", color=KIND_COLORS[k], label=k) for k in seen],
              fontsize=6.5, loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False)
    ax.set_title(title or "Process layer: part moves between sites", fontsize=11, loc="left", color=INK, pad=16)
    ax.text(0, 1.005, f"Arrow width: part moves (top {top_edges} routes). Node size: PageRank on the feeds graph.",
            transform=ax.transAxes, fontsize=7.5, color=MUTED, va="bottom")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def schema(G: nx.MultiDiGraph, path: Path) -> None:
    """The graph's node types and relations, with counts."""
    types: dict[str, int] = {}
    for _, d in G.nodes(data=True):
        types[d["type"]] = types.get(d["type"], 0) + 1
    counts: dict[tuple[str, str, str], int] = {}
    for u, v, k in G.edges(keys=True):
        key = (G.nodes[u]["type"], G.nodes[v]["type"], k)
        counts[key] = counts.get(key, 0) + 1
    # One label per pair of node types, listing every relation between them.
    rels: dict[tuple[str, str], list[str]] = {}
    for (a, b, rel), n in counts.items():
        rels.setdefault((a, b), []).append(f"{rel} ({n:,})")
    loop_side = {"Site": "right", "FloorZone": "below"}
    pos = {
        "FloorZone": (0.0, 0.0), "Dock": (1.6, 0.9), "Parking": (-1.6, 0.9), "Site": (1.6, 2.4),
        "SiteType": (3.4, 3.2), "Robot": (-1.6, 2.4), "Move": (0.0, 3.4), "WorkOrder": (0.0, 5.0),
        "PartType": (1.9, 5.0),
    }
    layer = {"FloorZone": "#2b8a3e", "Dock": "#2b8a3e", "Parking": "#2b8a3e", "Site": "#2b8a3e",
             "SiteType": "#2b8a3e", "WorkOrder": "#1c7ed6", "PartType": "#1c7ed6",
             "Robot": "#e8590c", "Move": "#e8590c"}
    fig, ax = plt.subplots(figsize=(9, 6.4), dpi=160)
    for (a, b), labels in rels.items():
        (x1, y1), (x2, y2) = pos[a], pos[b]
        text = "\n".join(labels)
        if a == b:
            if loop_side.get(a) == "right":
                ax.annotate("", xy=(x1 + 0.3, y1 - 0.22), xytext=(x1 + 0.3, y1 + 0.22),
                            arrowprops=dict(arrowstyle="->", color=MUTED, connectionstyle="arc3,rad=-1.5", lw=1))
                ax.text(x1 + 0.72, y1, text, ha="left", va="center", fontsize=7, color=INK)
            else:
                ax.annotate("", xy=(x1 + 0.22, y1 - 0.3), xytext=(x1 - 0.22, y1 - 0.3),
                            arrowprops=dict(arrowstyle="->", color=MUTED, connectionstyle="arc3,rad=1.5", lw=1),
                            zorder=5)
                ax.text(x1, y1 - 0.72, text, ha="center", va="top", fontsize=7, color=INK)
            continue
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="->", color=MUTED, lw=1, shrinkA=22, shrinkB=22,
                                    connectionstyle="arc3,rad=0.08"))
        ax.text((x1 + x2) / 2, (y1 + y2) / 2, text, ha="center", va="center", fontsize=7,
                color=INK, bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.85))
    for t, (x, y) in pos.items():
        if t not in types:
            continue
        ax.add_patch(plt.Circle((x, y), 0.36, color=layer[t], zorder=3))
        ax.text(x, y + 0.04, t, ha="center", va="center", color="white", fontsize=7.5, fontweight="bold", zorder=4)
        ax.text(x, y - 0.16, f"{types[t]:,}", ha="center", va="center", color="white", fontsize=7, zorder=4)
    ax.legend(handles=[plt.Line2D([], [], marker="o", ls="", ms=9, color=c, label=l) for l, c in
                       (("Spatial layer", "#2b8a3e"), ("Process layer", "#1c7ed6"), ("Movement layer", "#e8590c"))],
              loc="lower right", fontsize=8, frameon=False)
    ax.set_xlim(-2.6, 4.6); ax.set_ylim(-1.4, 5.7)
    ax.set_aspect("equal"); ax.axis("off")
    ax.set_title("Knowledge graph schema: node types and relations (counts)", fontsize=11, loc="left", color=INK)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
