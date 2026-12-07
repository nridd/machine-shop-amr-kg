import pandas as pd
import pytest

from sim import (
    SimConfig, build_floor, flow_table, layout_cost, load_log, moves_to_tasks, part_moves,
    resource_code, resource_kind, simulate,
)
from sim.production import RAW_STORE, SHIPPING

RESOURCES = [
    "Machine 4 - Turning & Milling", "Machine 5 - Turning & Milling", "Machine 2 - Round Grinding",
    "Machine 3 - Round Grinding", "Machine 1 - Lapping", "Machine 7- Laser Marking",
    "Quality Check 1", "Packing", "Oven",
]


def _write_log(path, n_cases=30):
    """A small log in the same format as Production_Data.csv."""
    routes = [
        ["Machine 4 - Turning & Milling", "Quality Check 1", "Machine 7- Laser Marking",
         "Machine 1 - Lapping", "Machine 2 - Round Grinding", "Quality Check 1", "Packing"],
        ["Machine 5 - Turning & Milling", "Machine 5 - Turning & Milling", "Quality Check 1",
         "Machine 3 - Round Grinding", "Oven", "Quality Check 1", "Packing"],
    ]
    rows, t = [], pd.Timestamp("2012-01-02 06:00")
    for i in range(n_cases):
        for res in routes[i % 2]:
            end = t + pd.Timedelta(minutes=40)
            rows.append({"Case ID": f"Case {i + 1}", "Activity": res, "Resource": res,
                         "Start Timestamp": t.strftime("%Y/%m/%d %H:%M:%S.000"),
                         "Complete Timestamp": end.strftime("%Y/%m/%d %H:%M:%S.000"),
                         "Work Order  Qty": 10, "Part Desc.": "Cable Head" if i % 2 else "Ballnut"})
            t = end + pd.Timedelta(minutes=5)
        t -= pd.Timedelta(hours=4, minutes=30)  # overlap cases so moves interleave
    pd.DataFrame(rows).to_csv(path, index=False)


@pytest.fixture(scope="module")
def log(tmp_path_factory):
    p = tmp_path_factory.mktemp("log") / "log.csv"
    _write_log(p)
    return load_log(p)


@pytest.fixture(scope="module")
def moves(log):
    return part_moves(log)


@pytest.fixture(scope="module")
def run(log, moves):
    floor = build_floor(sorted(log["Resource"].unique()), flow_table(moves), "functional")
    tasks = moves_to_tasks(moves, floor, speedup=20)
    return floor, simulate(floor, tasks, SimConfig(robots=4, seed=1))


def test_kinds_and_codes():
    assert resource_kind("Machine 4 - Turning & Milling") == "Turning & Milling"
    assert resource_kind("Machine 15 - Turning") == "Turning"
    assert resource_kind("Quality Check 2") == "Quality Check"
    assert resource_code("Machine 7- Laser Marking") == "M7"
    assert resource_code("Wire Cut - Machine 13") == "M13"
    assert resource_code("Quality Check 1") == "QC1"


def test_moves_follow_each_route(moves):
    case = moves[moves["case"] == "Case 2"]
    hops = list(zip(case["from"], case["to"]))
    # Two back-to-back sessions on Machine 5 are one visit, not a move.
    assert hops == [
        (RAW_STORE, "Machine 5 - Turning & Milling"),
        ("Machine 5 - Turning & Milling", "Quality Check 1"),
        ("Quality Check 1", "Machine 3 - Round Grinding"),
        ("Machine 3 - Round Grinding", "Oven"),
        ("Oven", "Quality Check 1"),
        ("Quality Check 1", "Packing"),
        ("Packing", SHIPPING),
    ]
    assert moves["ready_at"].is_monotonic_increasing


def test_flow_layout_cuts_part_travel(log, moves):
    flows = flow_table(moves)
    res = sorted(log["Resource"].unique())
    functional = build_floor(res, flows, "functional")
    flow = build_floor(res, flows, "flow")
    assert layout_cost(flow, flows) <= layout_cost(functional, flows)


def test_every_site_dock_is_reachable(run):
    floor, _ = run
    park = floor.parking[0]
    for s in floor.sites.values():
        for dock in (s.dock_in, s.dock_out):
            assert floor.free[dock]
            assert floor.dist_to(dock)[park] >= 0


def test_robots_never_share_a_cell(run):
    _, res = run
    assert not res.positions.duplicated(["step", "row", "col"]).any()


def test_robots_stay_off_machines(run):
    floor, res = run
    p = res.positions
    assert floor.free[p["row"], p["col"]].all()


def test_robots_move_at_most_one_cell_per_step(run):
    _, res = run
    p = res.positions.sort_values(["robot_id", "step"])
    g = p.groupby("robot_id")
    jump = g["row"].diff().abs() + g["col"].diff().abs()
    assert jump.dropna().max() <= 1


def test_every_move_is_delivered_in_order(run):
    _, res = run
    t = res.tasks
    assert t["completed_step"].notna().all()
    assert (t["created_step"] <= t["assigned_step"]).all()
    assert (t["assigned_step"] <= t["picked_step"]).all()
    assert (t["picked_step"] <= t["completed_step"]).all()
