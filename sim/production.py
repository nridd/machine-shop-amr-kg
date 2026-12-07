"""Read the machine-shop event log and turn it into part moves.

Source: Dafna Levy (2014): Production Analysis with Process Mining Technology.
4TU.ResearchData. https://doi.org/10.4121/uuid:68726926-5ac5-4fab-b873-ee76ea412399

Each row of the log is one work session of a work order ("case") on a
resource (machine, quality check, packing...). Whenever a case's next session
is on a different resource, its parts have to be carried there: that is one
move. Every case also starts with a move out of the raw material store and
ends with a move to shipping.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

RAW_STORE = "Raw Material Store"
SHIPPING = "Shipping"

# Checked in this order, so "Turning & Milling" wins over "Turning".
KINDS = [
    ("Turning & Milling", "Turning & Milling"),
    ("Turning", "Turning"),
    ("Milling", "Milling"),
    ("Grinding", "Grinding"),
    ("Lapping", "Lapping"),
    ("Laser", "Laser Marking"),
    ("Wire Cut", "Wire Cutting"),
    ("Sinking", "Sinking"),
    ("Oven", "Heat Treatment"),
    ("Deburring", "Deburring"),
    ("Quality Check", "Quality Check"),
    ("Packing", "Packing"),
]


def resource_kind(name: str) -> str:
    if name == RAW_STORE:
        return "Store"
    if name == SHIPPING:
        return "Shipping"
    for key, kind in KINDS:
        if key.lower() in name.lower():
            return kind
    return "Other"


def resource_code(name: str) -> str:
    """Short label for drawings: M4, QC1, PK, ..."""
    fixed = {RAW_STORE: "RAW", SHIPPING: "SHIP", "Packing": "PK", "Oven": "OV",
             "Manual Deburring": "DB"}
    if name in fixed:
        return fixed[name]
    if m := re.search(r"Machine\s*(\d+)", name):
        return f"M{m.group(1)}"
    if m := re.search(r"Quality Check\s*(\d+)", name):
        return f"QC{m.group(1)}"
    return "".join(w[0] for w in name.split())[:3].upper()


def load_log(path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="latin-1")
    df.columns = [re.sub(r"\s+", " ", c).strip() for c in df.columns]
    for col in ("Start Timestamp", "Complete Timestamp"):
        df[col] = pd.to_datetime(df[col], format="%Y/%m/%d %H:%M:%S.%f")
    df["Resource"] = df["Resource"].str.strip()
    return df.sort_values(["Case ID", "Start Timestamp", "Complete Timestamp"]).reset_index(drop=True)


def part_moves(log: pd.DataFrame) -> pd.DataFrame:
    """One row per move: case, part, from, to, and the time the parts were ready."""
    rows = []
    for case, g in log.groupby("Case ID", sort=False):
        part = g["Part Desc."].iloc[0]
        qty = int(g["Work Order Qty"].iloc[0])
        # Collapse back-to-back sessions on the same resource into one visit.
        visits = []
        for res, start, end in zip(g["Resource"], g["Start Timestamp"], g["Complete Timestamp"]):
            if visits and visits[-1][0] == res:
                visits[-1][2] = max(visits[-1][2], end)
            else:
                visits.append([res, start, end])
        rows.append((case, part, qty, RAW_STORE, visits[0][0], visits[0][1]))
        for (a, _, a_end), (b, _, _) in zip(visits, visits[1:]):
            rows.append((case, part, qty, a, b, a_end))
        rows.append((case, part, qty, visits[-1][0], SHIPPING, visits[-1][2]))
    moves = pd.DataFrame(rows, columns=["case", "part", "qty", "from", "to", "ready_at"])
    return moves.sort_values("ready_at", kind="stable").reset_index(drop=True)


def flow_table(moves: pd.DataFrame) -> pd.DataFrame:
    """Number of moves between each ordered pair of resources."""
    return (moves.groupby(["from", "to"]).size().rename("moves").reset_index()
            .sort_values("moves", ascending=False, ignore_index=True))
