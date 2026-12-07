import numpy as np
import pandas as pd
import pytest

from experiments.stats import layout_comparison, mean_ci


def test_mean_ci_matches_t_interval():
    m, h = mean_ci(pd.Series([1.0, 2.0, 3.0, 4.0]))
    assert m == pytest.approx(2.5)
    # t(0.975, 3) * sd / sqrt(n) = 3.182 * 1.291 / 2
    assert h == pytest.approx(2.054, abs=1e-3)


def test_layout_comparison_pairs_by_seed():
    rng = np.random.default_rng(0)
    rows = []
    for s in range(10):
        base = 100 + rng.normal(0, 5)
        for lay, shift in (("functional", 0.0), ("flow", -20.0)):
            rows.append({"layout": lay, "seed": s, "median_lead_s": base + shift, "p90_lead_s": base,
                         "mean_lead_s": base, "driven_km": base, "wait_share": 0.2, "parked_share": 0.3,
                         "top10_wait_share": 0.8, "rho_betweenness_drive": 0.5, "rho_betweenness_wait": 0.3})
    comp = layout_comparison(pd.DataFrame(rows)).set_index("metric")
    assert comp.loc["median_lead_s", "relative_change"] < 0
    assert comp.loc["median_lead_s", "flow_better_in"] == 10
    assert comp.loc["median_lead_s", "wilcoxon_p"] < 0.01
