"""Loaders shared by the figure/table generators. Reads only the analysis's result files
(experiment-repo `results/`, files of the figtab schema); computes no statistic beyond per-replicate ratios (k*/n, k*/sqrt(I))
and descriptive summaries (median, inter-quartile range) of replicates.

RESULTS_DIR (env or first argument of each script) points at a checkout of experiment-repo/results.
"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import style  # noqa: E402

RES = Path(os.environ.get("RESULTS_DIR", "/hutian/exp/results"))
OUT_FIG = Path(os.environ.get("FIG_DIR", Path(__file__).parent.parent / "work"))
OUT_TAB = Path(os.environ.get("TAB_DIR", Path(__file__).parent.parent / "work"))


def need(df, cols, name):
    miss = [c for c in cols if c not in df.columns]
    if miss:
        raise SystemExit(f"{name}: missing columns {miss}")
    return df


def read(name):
    p = RES / name
    if not p.exists():
        raise SystemExit(f"missing result file {p}")
    return pd.read_csv(p)


_REP = None


def replicates():
    """replicates.csv (board x fact x arm x challenger); the columns every script relies on are checked once."""
    global _REP
    if _REP is None:
        _REP = need(read("replicates.csv"), ["design", "cell", "source", "replicate_id", "fact", "pair_mode", "arm", "k_star", "z", "sqrt_I",
                                              "B", "c", "k_over_n", "n_battles", "status", "k_star_is_upper_bound"], "replicates")
    return _REP


def f1(arm="RM"):
    """F1 (top-1 identity, min over challengers) rows of one arm: one row per leaderboard. Rows with k* = 0 (exact tie at the
    top) or no k* found within the search budget are returned with k_star NaN-masked out of log-scale plots by the caller."""
    r = replicates()
    return r[(r.fact == "F1") & (r.arm == arm)].copy()


# size-matched cells of Fig 1 / Fig 4 / T2: (design, cell, tick label). Matching levels: n ~ 1000 with 6 items,
# n ~ 1200 with 30 items (Arena grid cells; MT-Bench keys n = 1000; NBA seasons n ~ 1100, ~27 teams).
BLOCKS = [
    [("crowd", "m6n1000", "Arena\ncrowd"), ("expert", "keys-n1000", "MT\nhuman"), ("llm_judge", "keys-n1000", "MT\nGPT-4")],
    [("crowd", "m30n1200", "Arena\ncrowd"), ("sports", "season", "NBA\nseasons")],
]
CELLS = [c[:2] for b in BLOCKS for c in b]


def summary(x):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    return np.median(x), *np.percentile(x, [25, 75])


def save_fig(fig, name):
    OUT_FIG.mkdir(parents=True, exist_ok=True)
    p = OUT_FIG / f"{name}.pdf"
    fig.savefig(p)
    fig.savefig(OUT_FIG / f"{name}.png", dpi=200)
    print("wrote", p)


def plain_log(*axes):
    """Log axes labelled 0.01 / 1 / 100 instead of 10^x: mathtext superscripts print below the 7 pt floor."""
    from matplotlib.ticker import FuncFormatter, NullFormatter
    f = FuncFormatter(lambda v, _: f"{v:g}")
    for a in axes:
        a.set_major_formatter(f)
        a.set_minor_formatter(NullFormatter())


def block2_label():
    """Annotation of the second (size-matched) block: Arena m=30 cells and the NBA seasons differ in n and m, so both are named."""
    D = read("datasets.csv")
    nba = D[D.dataset.str.startswith("nba")].iloc[0]
    arena = f1("RM")
    n_ar = int(arena[(arena.design == "crowd") & (arena.cell == "m30n1200")].n_battles.median())
    return (f"Arena $n\\approx${n_ar}, $m{{=}}30$\nNBA $n\\approx${round(nba.n_per_season_median, -2):.0f}, "
            f"$m{{=}}${nba.items_per_season_min:.0f}\u2013{nba.items_per_season_max:.0f}")
