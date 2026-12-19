"""Journal figure files, drawn only from the saved result tables.

    python -m analysis.figures

Output: paper/figures/fig1_promised_delivered.{pdf,png}, paper/figures/fig2_networks.{pdf,png}
"""
from __future__ import annotations

import ast

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from alameda_traffic.config import REPO_ROOT  # noqa: E402

RES, OUT = REPO_ROOT / "analysis" / "results", REPO_ROOT / "paper" / "figures"
BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e4e4e4"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"], "font.size": 8.5, "axes.edgecolor": "#b5b5b5", "axes.linewidth": 0.6,
                     "text.color": INK, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": INK, "pdf.fonttype": 42, "svg.fonttype": "none"})


def lohi(col):
    return np.array([ast.literal_eval(v) for v in col]) * 100


def finish(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(OUT / f"{name}.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def bare(ax, grid):
    for s in ("top", "right", "left" if grid == "x" else "bottom"):
        ax.spines[s].set_visible(False)
    ax.grid(axis=grid, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def fig1():
    d = pd.read_csv(RES / "a2_top_plans.csv")
    d = d[d.window == "7 yr (2016-22)"]
    fig, ax = plt.subplots(figsize=(5.2, 3.1))
    bare(ax, "y")
    ax.axhline(100, color=INK, lw=0.9, ls=(0, (4, 3)), zorder=1)
    for strat, color, mk, dx, label in (("Empirical Bayes", BLUE, "o", 0.12, "Empirical Bayes"), ("raw history", ORANGE, "s", -0.12, "Raw KSI history")):
        g = d[d.strategy == strat].sort_values("budget")
        x, y, ci = np.arange(len(g)) + dx, g.ratio_netted.values * 100, lohi(g.ratio_netted_ci)
        ax.vlines(x, ci[:, 0], ci[:, 1], color=color, lw=2, zorder=2)
        ax.plot(x, y, mk, color=color, ms=7, mec="white", mew=1.2, zorder=3, label=label)
        for xi, yi in zip(x, y):
            ax.annotate(f"{yi:.0f}%", (xi, yi), xytext=(7, -9) if dx > 0 else (-7, 0), textcoords="offset points", ha="left" if dx > 0 else "right", va="center", fontsize=8)
    ax.set_xticks(range(4), [f"${b / 1e6:.0f}M" for b in sorted(d.budget.unique())])
    ax.set_xlim(-0.8, 3.6)
    ax.set_ylim(0, 130)
    ax.set_yticks(range(0, 121, 20), [f"{v}%" for v in range(0, 121, 20)])
    ax.tick_params(axis="y", labelcolor=MUTED)
    ax.set_xlabel("Budget")
    ax.set_ylabel("Share of promised reduction delivered")
    ax.text(-0.77, 101.5, "promise kept", ha="left", va="bottom", fontsize=7.5, color=MUTED)
    ax.legend(loc="lower right", frameon=False, ncols=2, fontsize=8.5, handletextpad=0.3, columnspacing=1.2)
    finish(fig, "fig1_promised_delivered")


def fig2():
    a = pd.read_csv(RES / "a2_rolling_hin.csv")
    a = a[(a.build == "2018-2022") & (a.period == "out of sample")]
    o = pd.read_csv(RES / "a2_oakland_hin.csv")
    o = o[(o.hin == "Oakland 2024 HIN") & (o.outcome == "ped+bike") & (o.period == "out of sample")]
    names = [("official", "Official network"), ("corridor", "Past crashes, smoothed\ninto corridors"), ("segment", "Past crashes, ranked\nsegment by segment"), ("Empirical", "Empirical Bayes ranking")]
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.5), sharey=True, gridspec_kw={"wspace": 0.12})
    for ax, d, title in ((axes[0], a, "Alameda CTC 2024 network"), (axes[1], o, "Oakland 2024 network")):
        bare(ax, "x")
        share = d[d.network.str.startswith("official")].length_share.iloc[0] * 100
        ax.axvline(share, color=INK, lw=0.9, ls=(0, (4, 3)), zorder=1)
        ax.text(share + 1.2, 3.56, f"share of road\nlength, {share:.1f}%", fontsize=7, color=MUTED, va="bottom", linespacing=1.1)
        for i, (key, _) in enumerate(names):
            r = d[d.network.str.startswith(key)].iloc[0]
            lo, hi = lohi([r.captured_ci])[0]
            color, mk = (ORANGE, "s") if i == 0 else (BLUE, "o")
            ax.hlines(3 - i, lo, hi, color=color, lw=2, zorder=2)
            ax.plot(r.captured * 100, 3 - i, mk, color=color, ms=7, mec="white", mew=1.2, zorder=3)
            ax.annotate(f"{r.captured * 100:.1f}%", (r.captured * 100, 3 - i), xytext=(0, 6), textcoords="offset points", ha="center", va="bottom", fontsize=8)
        ax.set_xlim(0, 75)
        ax.set_ylim(-0.5, 4.2)
        ax.set_xticks(range(0, 61, 20), [f"{v}%" for v in range(0, 61, 20)])
        ax.set_title(title, fontsize=9, loc="left", fontweight="bold", pad=4)
    axes[0].set_yticks([3, 2, 1, 0], [n for _, n in names])
    fig.supxlabel("Share of later serious walking and biking crashes captured", fontsize=8.5, y=-0.08)
    finish(fig, "fig2_networks")


if __name__ == "__main__":
    fig1()
    fig2()
    print("written to", OUT)
