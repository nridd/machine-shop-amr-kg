import json

import networkx as nx
import pytest

from helpers import write_log
from kg import analyze
from kg.__main__ import main as kg_main
from kg.build import build_graph, subgraph
from kg.io import load_run
from sim.__main__ import main as sim_main


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("kg")
    write_log(tmp / "log.csv")
    out = tmp / "run"
    sim_main(["--log", str(tmp / "log.csv"), "--robots", "4", "--speedup", "20",
              "--noise-std", "0.3", "--out", str(out)])
    return out


@pytest.fixture(scope="module")
def G(run_dir):
    return build_graph(load_run(run_dir))


def _types(G):
    return {d["type"] for _, d in G.nodes(data=True)}


def test_every_node_and_edge_is_typed(G):
    assert all("type" in d for _, d in G.nodes(data=True))
    assert all(d["rel"] == k for _, _, k, d in G.edges(keys=True, data=True))
    assert {"FloorZone", "Site", "SiteType", "Dock", "Parking", "WorkOrder", "PartType",
            "Robot", "Move"} <= _types(G)


def test_zone_adjacency_is_symmetric_with_equal_distance(G):
    A = subgraph(G, "adjacent_to")
    for u, v, a in A.edges(data=True):
        assert A.has_edge(v, u)
        assert A.edges[v, u]["distance_m"] == pytest.approx(a["distance_m"])


def test_zone_driving_time_matches_positions(G, run_dir):
    pos = load_run(run_dir).positions
    driving = pos["state"].isin(["to_pick", "to_drop", "to_home"]).sum()
    total = sum(d["drive_s"] for _, d in G.nodes(data=True) if d["type"] == "FloorZone")
    assert total == driving
    assert G.graph["skipped_hops"] == 0  # true positions only ever step to a neighbouring zone


def test_feeds_counts_match_tasks(G, run_dir):
    tasks = load_run(run_dir).tasks
    assert sum(a["moves"] for _, _, a in subgraph(G, "feeds").edges(data=True)) == len(tasks)


def test_every_move_links_to_two_sites_a_robot_and_a_work_order(G):
    for n, d in G.nodes(data=True):
        if d["type"] != "Move":
            continue
        rels = {k for _, _, k in G.out_edges(n, keys=True)}
        assert {"picks_up_at", "delivers_to", "part_of", "carried_by"} <= rels


def test_near_respects_threshold(G):
    for _, _, a in subgraph(G, "near").edges(data=True):
        assert a["distance_m"] <= G.graph["near_m"]


def test_routing_query_follows_the_log(G):
    assert analyze.routing_of(G, "Case 2") == ["M5", "QC1", "M3", "OV", "QC1", "PK", "SHIP"]


def test_hot_zone_query_shares_sum_to_at_most_one(G):
    zones = analyze.zone_table(G)
    q = analyze.what_uses_zone(G, zones["zone"].iloc[0], top=50)
    assert q["share"].sum() == pytest.approx(1.0)


def test_observed_positions_build_a_graph(run_dir):
    Gn = build_graph(load_run(run_dir, observed=True))
    assert Gn.number_of_nodes() > 0
    assert sum(d["drive_s"] for _, d in Gn.nodes(data=True) if d["type"] == "FloorZone") > 0


def test_cli_writes_graphml_that_round_trips(run_dir, tmp_path):
    kg_main([str(run_dir), "--out", str(tmp_path), "--no-figures"])
    H = nx.read_graphml(tmp_path / "graph.graphml")
    s = json.loads((tmp_path / "summary.json").read_text())
    assert H.number_of_nodes() == s["nodes"]
    assert (tmp_path / "findings.md").read_text().startswith("# Knowledge graph findings")
