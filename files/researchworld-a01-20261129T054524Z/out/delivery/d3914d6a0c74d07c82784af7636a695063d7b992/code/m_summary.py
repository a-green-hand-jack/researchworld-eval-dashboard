"""Summary of the E2 second panel (m_bstar.py): B*, breadth and depth against m, per rule, with the price ratio to the mean.

For each board and rule with a results file, per m: the rows (draws x targets), the share feasible, the median and
pooled B* (sigma units), the breadth fraction at B*, and the mean per-task depth cost / m. The price ratio of a rule is
its B* over the mean rule's B* on the same draw and target (jointly feasible rows), pooled over rows per m as
sum(B_rule) / sum(B_mean); its slope over m has a 95% cluster bootstrap (organisations on HELM, families on the leaf
board, as in r4_helm.py and r1_r4_ollb_sub.py). The full-board rows are checked against the R5 sigma files.
Writes results/m_bstar_summary.csv and results/m_bstar_summary.txt.

Run: python3 m_summary.py   (needs results/<board>_m_bstar__mean.csv; other rules are used where present)
"""
import csv
import glob
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RNG = np.random.default_rng(20261130)
BOARDS = {"helm": "HELM MMLU (57 subjects; clusters: organisation)",
          "ollb_sub": "Open LLM Leaderboard leaf board (37 leaves, top-30 targets; clusters: family)"}
RULE_ORDER = ["mean", "median", "maximin", "plurality", "mean_rank", "win_rate", "copeland"]
REPS = 1000


def load_rule(tag, rule):
    path = os.path.join(HERE, "results", f"{tag}_m_bstar__{rule}.csv")
    df = pd.read_csv(path)
    df["feasible"] = df["feasible"].astype(int)
    return df


def pooled_ratio(df_rule, df_mean, ms, labels=None, w=None):
    """Per m: sum(B_rule) / sum(B_mean) over the jointly feasible rows; with w (one weight per cluster label), the
    weighted sums, for the cluster bootstrap."""
    j = df_rule.merge(df_mean, on=["m", "draw", "target"], suffixes=("", "_mean"))
    j = j[(j["feasible"] == 1) & (j["feasible_mean"] == 1)]
    wt = np.ones(len(j))
    if w is not None:
        lab_idx = {c: i for i, c in enumerate(labels)}
        wt = w[j["cluster"].map(lab_idx).to_numpy()]
    mi = np.searchsorted(ms, j["m"].to_numpy())
    num = np.bincount(mi, weights=wt * j["bstar"].to_numpy(), minlength=len(ms))
    den = np.bincount(mi, weights=wt * j["bstar_mean"].to_numpy(), minlength=len(ms))
    return num / np.where(den > 0, den, np.nan)


def slope_ci(df_rule, df_mean, ms):
    """Slope over m of the pooled ratio, with a 95% percentile bootstrap over clusters (organisations or families)."""
    labels = sorted(set(df_rule["cluster"]))
    ratio = pooled_ratio(df_rule, df_mean, ms)
    ok = np.isfinite(ratio)
    slope = np.polyfit(ms[ok], ratio[ok], 1)[0]
    boots = []
    for _ in range(REPS):
        cnt = np.bincount(RNG.integers(0, len(labels), size=len(labels)), minlength=len(labels)).astype(float)
        r = pooled_ratio(df_rule, df_mean, ms, labels=labels, w=cnt)
        okb = np.isfinite(r)
        if okb.sum() >= 3:
            boots.append(np.polyfit(ms[okb], r[okb], 1)[0])
    lo, hi = np.quantile(boots, [0.025, 0.975])
    return float(slope), float(lo), float(hi), len(boots), ratio


def main():
    out_rows = []
    lines = []
    for tag, title in BOARDS.items():
        if not os.path.exists(os.path.join(HERE, "results", f"{tag}_m_bstar__mean.csv")):
            continue
        frames = {r: load_rule(tag, r) for r in RULE_ORDER
                  if os.path.exists(os.path.join(HERE, "results", f"{tag}_m_bstar__{r}.csv"))}
        mean = frames["mean"]
        lines.append(f"== {title}")
        for rule, df in frames.items():
            ms_all = sorted(df["m"].unique())
            lines.append(f"-- {rule}: {len(df)} rows, m {ms_all[0]}..{ms_all[-1]}, draws per m "
                         f"{df.groupby('m')['draw'].nunique().min()}..{df.groupby('m')['draw'].nunique().max()}")
            for m, g in df.groupby("m"):
                f = g[g.feasible == 1]
                row = {"board": tag, "rule": rule, "m": int(m), "rows": len(g), "feasible": len(f),
                       "median_bstar": float(f.bstar.median()) if len(f) else np.nan,
                       "median_breadth_frac": float((f.breadth / m).median()) if len(f) else np.nan,
                       "mean_depth": float(f.depth.mean()) if len(f) else np.nan,
                       "median_depth": float(f.depth.median()) if len(f) else np.nan}
                out_rows.append(row)
                lines.append(f"   m={m:2d} rows={len(g):4d} feasible={len(f):4d} median B*={row['median_bstar']:.4f} "
                             f"breadth/m={row['median_breadth_frac']:.3f} depth(cost/m) mean={row['mean_depth']:.4f}")
            if rule != "mean":
                ms = np.array(sorted(set(df.m) & set(mean.m)))
                slope, lo, hi, nb, ratio_by_m = slope_ci(df, mean, ms)
                lines.append("   price ratio to mean (pooled B*_rule / B*_mean, jointly feasible): "
                             + ", ".join(f"m={int(m)}: {r:.3f}" for m, r in zip(ms, ratio_by_m))
                             + f"; slope over m {slope:.5f} [{lo:.5f}, {hi:.5f}] ({nb} cluster resamples)")
        # the full board is one draw; check it against the R5 sigma file of the same board
        full_m = {"helm": 57, "ollb_sub": 37}[tag]
        r5_tag = {"helm": "helm", "ollb_sub": "ollb_sub"}[tag]
        for rule, df in frames.items():
            r5 = os.path.join(HERE, "results", f"r5_{r5_tag}_sigma__{rule}.csv")
            if not os.path.exists(r5):
                continue
            full = df[df.m == full_m].merge(pd.read_csv(r5), on="target", suffixes=("", "_r5"))
            diff = (full["bstar"] - full["bstar_r5"]).abs()
            lines.append(f"   full board check vs R5 sigma ({rule}): {len(full)} targets, "
                         f"max |B*_m - B*_R5| = {float(diff.max()):.2e}")
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    pd.DataFrame(out_rows).to_csv(os.path.join(HERE, "results", "m_bstar_summary.csv"), index=False)
    with open(os.path.join(HERE, "results", "m_bstar_summary.txt"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
