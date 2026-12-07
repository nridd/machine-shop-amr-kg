"""Shared test data: a small log in the same format as Production_Data.csv."""
import pandas as pd


def write_log(path, n_cases=30):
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
