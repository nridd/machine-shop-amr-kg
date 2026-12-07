"""Statistics, tables and charts for the experiment runs."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

LAYOUT_NAMES = {"functional": "Grouped by type", "flow": "Placed by flow"}
COLORS = {"functional": "#5c6c79", "flow": "#e8590c"}
INK, MUTED = "#1c2125", "#5a646b"

METRICS = [
    ("median_lead_s", "Median move time (s)", "{:.1f}"),
    ("p90_lead_s", "90th-percentile move time (s)", "{:.1f}"),
    ("mean_lead_s", "Mean move time (s)", "{:.1f}"),
    ("driven_km", "Distance driven (km)", "{:.1f}"),
    ("wait_share", "Share of driving time waiting", "{:.1%}"),
    ("parked_share", "Share of robot time parked", "{:.1%}"),
    ("top10_wait_share", "Waiting in the 10 worst zones", "{:.1%}"),
    ("rho_betweenness_drive", "Spearman: zone betweenness vs driving", "{:.2f}"),
    ("rho_betweenness_wait", "Spearman: zone betweenness vs waiting", "{:.2f}"),
]


def mean_ci(x: pd.Series, conf: float = 0.95) -> tuple[float, float]:
    """Mean and half-width of its t-based confidence interval."""
    x = pd.Series(x).dropna()
    if len(x) < 2:
        return float(x.mean()), float("nan")
    half = stats.t.ppf((1 + conf) / 2, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
    return float(x.mean()), float(half)


def _fmt(fmt: str, m: float, h: float) -> str:
    return f"{fmt.format(m)} ± {fmt.replace('+', '').format(h)}"


def layout_comparison(runs: pd.DataFrame) -> pd.DataFrame:
    """Paired comparison by replicate: flow minus functional."""
    a = runs[runs["layout"] == "functional"].set_index("seed").sort_index()
    b = runs[runs["layout"] == "flow"].set_index("seed").sort_index()
    seeds = a.index.intersection(b.index)
    rows = []
    for col, label, fmt in METRICS:
        x, y = a.loc[seeds, col].astype(float), b.loc[seeds, col].astype(float)
        d = y - x
        dm, dh = mean_ci(d)
        t_p = stats.ttest_rel(y, x).pvalue if d.std() > 0 else float("nan")
        w_p = stats.wilcoxon(y, x).pvalue if (d != 0).any() else float("nan")
        rows.append({
            "metric": col, "label": label, "n": len(seeds),
            "functional": _fmt(fmt, *mean_ci(x)), "flow": _fmt(fmt, *mean_ci(y)),
            "difference": _fmt(fmt, dm, dh),
            "relative_change": dm / x.mean() if x.mean() else float("nan"),
            "flow_better_in": int((d < 0).sum()) if col in ("median_lead_s", "p90_lead_s", "mean_lead_s",
                                                            "driven_km", "wait_share") else None,
            "paired_t_p": t_p, "wilcoxon_p": w_p,
        })
    return pd.DataFrame(rows)


def fleet_table(fleet: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (lay, r), g in fleet.groupby(["layout", "robots"]):
        row = {"layout": lay, "robots": r, "n": len(g)}
        for col in ("median_lead_s", "p90_lead_s", "wait_share", "parked_share", "delivered_share"):
            row[col], row[col + "_ci"] = mean_ci(g[col])
        rows.append(row)
    return pd.DataFrame(rows)


def noise_table(noise: pd.DataFrame) -> pd.DataFrame:
    noise = noise.assign(driven_inflation=noise["driven_km_obs"] / noise["driven_km_true"] - 1)
    rows = []
    for (lay, std), g in noise.groupby(["layout", "noise_std_m"]):
        row = {"layout": lay, "noise_std_m": std, "n": len(g),
               "same_hottest_zone": float(g["same_hottest_zone"].mean())}
        for col in ("top10_overlap", "rho_wait_true_vs_obs", "rho_drive_true_vs_obs", "driven_inflation"):
            row[col], row[col + "_ci"] = mean_ci(g[col])
        rows.append(row)
    return pd.DataFrame(rows)


def _p(p: float) -> str:
    return "–" if p != p else ("< 0.001" if p < 0.001 else f"{p:.3f}")


def write_report(runs: pd.DataFrame, noise: pd.DataFrame, fleet: pd.DataFrame, out: Path) -> None:
    comp = layout_comparison(runs)
    ft = fleet_table(fleet)
    nt = noise_table(noise) if len(noise) else pd.DataFrame()
    comp.to_csv(out / "layout_comparison.csv", index=False)
    ft.to_csv(out / "fleet_summary.csv", index=False)
    if len(nt):
        nt.to_csv(out / "noise_summary.csv", index=False)
    _fleet_chart(ft, out / "fleet_sweep.png")
    _paired_chart(runs, out / "layout_paired.png")

    n = int(comp["n"].iloc[0])
    lines = [
        "# Experiment results", "",
        f"Each replicate: a random 80% of the work orders, a fresh robot seed, same move rate as the full log. "
        f"Values are mean ± 95% confidence half-width over replicates.", "",
        f"## Layouts ({n} paired replicates, {int(runs['robots'].iloc[0])} robots)", "",
        "| Metric | Grouped by type | Placed by flow | Difference (flow − type) | Change | Flow better in | Paired t p | Wilcoxon p |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in comp.itertuples():
        better = f"{int(r.flow_better_in)}/{r.n}" if pd.notna(r.flow_better_in) else "–"
        lines.append(f"| {r.label} | {r.functional} | {r.flow} | {r.difference} | {r.relative_change:+.0%} | "
                     f"{better} | {_p(r.paired_t_p)} | {_p(r.wilcoxon_p)} |")
    lines += ["", "Hottest zone across replicates:"]
    for lay, g in runs.groupby("layout"):
        vc = g["hottest_zone"].value_counts()
        lines.append(f"- {LAYOUT_NAMES[lay]}: zone {vc.index[0]} in {vc.iloc[0]}/{len(g)} replicates")

    lines += ["", "## Fleet size", "",
              "| Layout | Robots | Median move time (s) | p90 move time (s) | Driving time waiting | Robot time parked | Moves delivered |",
              "|---|---|---|---|---|---|---|"]
    for r in ft.sort_values(["layout", "robots"]).itertuples():
        lines.append(f"| {LAYOUT_NAMES[r.layout]} | {r.robots} | {_fmt('{:.0f}', r.median_lead_s, r.median_lead_s_ci)} | "
                     f"{_fmt('{:.0f}', r.p90_lead_s, r.p90_lead_s_ci)} | {_fmt('{:.1%}', r.wait_share, r.wait_share_ci)} | "
                     f"{_fmt('{:.0%}', r.parked_share, r.parked_share_ci)} | {r.delivered_share:.1%} |")

    if len(nt):
        lines += ["", "## Localization noise (graph from noisy positions vs. from true positions)", "",
                  "| Layout | Noise std | Same top-10 zones (of 10) | Same worst zone | Rank agreement, waiting | Rank agreement, driving | Distance overestimate |",
                  "|---|---|---|---|---|---|---|"]
        for r in nt.sort_values(["layout", "noise_std_m"]).itertuples():
            lines.append(f"| {LAYOUT_NAMES[r.layout]} | {r.noise_std_m} m | {_fmt('{:.1f}', r.top10_overlap, r.top10_overlap_ci)} | "
                         f"{r.same_hottest_zone:.0%} | {_fmt('{:.2f}', r.rho_wait_true_vs_obs, r.rho_wait_true_vs_obs_ci)} | "
                         f"{_fmt('{:.2f}', r.rho_drive_true_vs_obs, r.rho_drive_true_vs_obs_ci)} | "
                         f"{_fmt('{:+.0%}', r.driven_inflation, r.driven_inflation_ci)} |")
    (out / "results.md").write_text("\n".join(lines) + "\n")


def _style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#c7cdd1"); ax.spines["bottom"].set_color("#c7cdd1")
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(axis="y", color="#e6e9eb", lw=0.8)
    ax.set_axisbelow(True)


def _fleet_chart(ft: pd.DataFrame, path: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8), dpi=160)
    panels = [("median_lead_s", "Median move time (s)", 1), ("p90_lead_s", "90th-percentile move time (s)", 1),
              ("wait_share", "Share of driving time waiting", 100)]
    for ax, (col, title, scale) in zip(axes, panels):
        for lay, g in ft.groupby("layout"):
            g = g.sort_values("robots")
            m, h = g[col] * scale, g[col + "_ci"].fillna(0) * scale
            ax.plot(g["robots"], m, marker="o", ms=4, lw=1.8, color=COLORS[lay], label=LAYOUT_NAMES[lay])
            ax.fill_between(g["robots"], m - h, m + h, color=COLORS[lay], alpha=0.18, lw=0)
        ax.set_title(title + (" (%)" if scale == 100 else ""), fontsize=9.5, loc="left", color=INK)
        ax.set_xlabel("Robots", fontsize=8.5, color=MUTED)
        ax.set_xticks(sorted(ft["robots"].unique()))
        _style(ax)
    axes[0].legend(fontsize=8, frameon=False)
    fig.suptitle("Fleet size vs. service (mean and 95% CI over replicates)", fontsize=11, x=0.01, ha="left", color=INK)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def _paired_chart(runs: pd.DataFrame, path: Path) -> None:
    panels = [("median_lead_s", "Median move time (s)", 1), ("driven_km", "Distance driven (km)", 1),
              ("wait_share", "Driving time waiting (%)", 100), ("top10_wait_share", "Waiting in 10 worst zones (%)", 100)]
    a = runs[runs["layout"] == "functional"].set_index("seed").sort_index()
    b = runs[runs["layout"] == "flow"].set_index("seed").sort_index()
    seeds = a.index.intersection(b.index)
    fig, axes = plt.subplots(1, 4, figsize=(12, 3.6), dpi=160)
    for ax, (col, title, scale) in zip(axes, panels):
        for s in seeds:
            ax.plot([0, 1], [a.loc[s, col] * scale, b.loc[s, col] * scale], color="#adb5bd", lw=0.8, zorder=1)
        for i, (lay, df) in enumerate((("functional", a), ("flow", b))):
            v = df.loc[seeds, col] * scale
            ax.scatter(np.full(len(v), i), v, s=14, color=COLORS[lay], zorder=2)
            m, h = mean_ci(v)
            ax.errorbar(i + (0.12 if i else -0.12), m, yerr=h, fmt="D", ms=5, color=COLORS[lay], capsize=3, zorder=3)
        ax.set_xticks([0, 1], [LAYOUT_NAMES["functional"], LAYOUT_NAMES["flow"]], fontsize=8)
        ax.set_xlim(-0.4, 1.4)
        ax.set_title(title, fontsize=9.5, loc="left", color=INK)
        _style(ax)
    fig.suptitle(f"Layouts compared on the same {len(seeds)} replicates (lines join a replicate; diamond = mean ± 95% CI)",
                 fontsize=11, x=0.01, ha="left", color=INK)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
