"""Truth-free fixed-p Bernoulli benchmark and worst case over the shape family (idea-repo#4 requests 1 and 2; Preregistration rev. 8).

usage: python -m analysis.a_h9m              (reads results/tables/H9D_errors.csv and, if present, H9M_errors.csv)

Cell group = (fam, v, k_nom, rho_nom) = a network; cell = (group, shape, sigma).  The shape family is the set of shapes of the grid (H9D: four shapes
that bend at low g; H9M: their mirror images, curvature at high g; "all": both).  For each group and family the truth-free fixed-p benchmarks are
  p_mean    = argmin over the Bernoulli(p) grid {.1..9} of the mean nRMSE of REG-L over the family's (shape, sigma) cells,
  p_minimax = argmin of the max nRMSE over the same cells,
chosen without knowing which shape is true (the family is the only information used); they are labelled post hoc for the H9D shapes (idea-repo's
calculation) and registered (Preregistration rev. 8) for H9M and "all".  A design wins a cell when its REG-L nRMSE is below the benchmark's in that cell.
Tables (results/tables):
  H9M_benchmark_p.csv   group x family: p_mean, p_minimax, their mean / max nRMSE
  H9M_win.csv           design x family x benchmark: share of cells won, median nRMSE ratio, and the same split by sigma and by class of shape
  H9M_worst_case.csv    group x family x design: mean and max nRMSE over the family's cells (worst case over shapes), with Bernoulli(.5) and both benchmarks
  H9D_vs_bern_truthfree.csv   the H9D_vs_bern layout against the p_mean benchmark (rows of the design, benchmark columns *_bern)
"""
import os
import sys

import numpy as np
import pandas as pd

OUT = "results/tables"
GROUP = ["fam", "v", "k_nom", "rho_nom"]
PS = {"bern_p1": .1, "bern_p2": .2, "bern_p3": .3, "bern_p4": .4, "bern": .5, "bern_p6": .6, "bern_p7": .7, "bern_p8": .8, "bern_p9": .9}
DESIGNS = ["gcr", "planted_Uext", "planted_U9", "planted_U3", "bern"]


def load_family():
    parts = {}
    for g, name in (("H9D", "H9D"), ("H9M", "H9M")):
        f = f"{OUT}/{g}_errors.csv"
        if os.path.exists(f):
            e = pd.read_csv(f)
            e = e[e.est == "L"].copy()
            e["grid"] = g
            parts[name] = e
    fams = dict(parts)
    if len(parts) == 2:
        fams["all"] = pd.concat(parts.values(), ignore_index=True)
        # the sigmoid with its threshold at .5 is its own mirror image (s(g) = 1 - s(1-g)), so sig_in_m reproduces sig_in: only the concave shapes are new
        # in H9M.  "bent" is the family with both curvature directions (concave and concave_m, with their community-heterogeneous versions).
        fams["bent"] = fams["all"][fams["all"]["shape"].str.contains("concave")].copy()
    return fams


def benchmarks(e):
    """per group: p_mean, p_minimax (truth-free over the family) and the cell tables of the Bernoulli grid."""
    b = e[e.design.isin(PS)].copy()
    b["p"] = b.design.map(PS)
    rows = []
    for gk, g in b.groupby(GROUP):
        s = g.groupby("p").nrmse.agg(mean="mean", max="max")
        rows.append(dict(zip(GROUP, gk), p_mean=s["mean"].idxmin(), p_minimax=s["max"].idxmin(), mean_at_p_mean=s["mean"].min(), max_at_p_minimax=s["max"].min(),
                         mean_at_p5=s.loc[.5, "mean"], max_at_p5=s.loc[.5, "max"], cells=int(g.groupby(["shape", "sigma", "grid"]).ngroups)))
    return pd.DataFrame(rows)


def attach(e, bm, which):
    """rows of every design with the REG-L nRMSE of the benchmark Bernoulli(p_which) of its group in the same cell."""
    b = e[e.design.isin(PS)].copy()
    b["p"] = b.design.map(PS)
    key = GROUP + ["shape", "sigma"]
    pick = bm[GROUP + [which]].rename(columns={which: "p_bench"})
    bb = b.merge(pick, on=GROUP)
    bb = bb[np.isclose(bb.p, bb.p_bench)][key + ["nrmse", "bias", "sd", "rmse"]].rename(columns=lambda c: c + "_bench" if c not in key else c)
    return e.merge(bb, on=key)


def main():
    fams = load_family()
    bps, wins, worst = [], [], []
    for name, e in fams.items():
        bm = benchmarks(e)
        bm["family"] = name
        bps.append(bm)
        cls = lambda s: "A" if s in ("concave", "sig_in", "comm_concave", "comm_sig_in", "concave_m", "sig_in_m", "comm_concave_m", "comm_sig_in_m") else "B"
        for which in ("p_mean", "p_minimax"):
            m = attach(e, bm, which)
            m = m[m.design.isin(DESIGNS)].copy()
            m["win"] = m.nrmse < m.nrmse_bench
            m["ratio"] = m.nrmse / m.nrmse_bench
            m["class"] = m["shape"].map(cls)
            for by in (["design"], ["design", "sigma"], ["design", "shape"], ["design", "rho_nom", "k_nom"]):
                t = m.groupby(by).agg(win=("win", "mean"), median_ratio=("ratio", "median"), cells=("win", "size")).reset_index()
                t["family"], t["benchmark"], t["by"] = name, which, "+".join(by[1:]) or "all"
                wins.append(t)
        # worst case over the family's shapes, per group and design (both sigma, and per sigma)
        w = e[e.design.isin(DESIGNS + list(PS))].groupby(GROUP + ["design"]).nrmse.agg(mean="mean", max="max").reset_index()
        w["family"] = name
        w = w.merge(bm[GROUP + ["p_mean", "p_minimax", "mean_at_p_mean", "max_at_p_minimax"]], on=GROUP)
        worst.append(w)
    bp = pd.concat(bps, ignore_index=True)
    bp.to_csv(f"{OUT}/H9M_benchmark_p.csv", index=False)
    wn = pd.concat(wins, ignore_index=True)
    wn.to_csv(f"{OUT}/H9M_win.csv", index=False)
    pd.concat(worst, ignore_index=True).to_csv(f"{OUT}/H9M_worst_case.csv", index=False)
    if "H9D" in fams:   # the H9D_vs_bern layout against the truth-free mean benchmark
        e = fams["H9D"]
        m = attach(e, benchmarks(e), "p_mean")
        m = m[m.design.isin(DESIGNS)].copy()
        m["nrmse_ratio_tf"] = m.nrmse / m.nrmse_bench
        m.to_csv(f"{OUT}/H9D_vs_bern_truthfree.csv", index=False)
    # hindsight oracle: best Bernoulli(p) of each cell (chosen with the truth); share of cells in which a design is below it
    orc = []
    for name, e in fams.items():
        if name in ("H9D", "H9M", "all", "bent"):
            k = GROUP + ["shape", "sigma"]
            b = e[e.design.isin(PS)]
            o = b.groupby(k + ["grid"]).nrmse.min().rename("nrmse_oracle_p").reset_index()
            m = e[e.design.isin(DESIGNS[:4])].merge(o, on=k + ["grid"])
            m["win"], m["ratio"] = m.nrmse < m.nrmse_oracle_p, m.nrmse / m.nrmse_oracle_p
            t = m.groupby("design").agg(win=("win", "mean"), median_ratio=("ratio", "median"), cells=("win", "size")).reset_index()
            t["family"] = name
            orc.append(t)
    pd.concat(orc, ignore_index=True).to_csv(f"{OUT}/H9M_oracle_p.csv", index=False)
    pd.set_option("display.width", 220)
    print(bp.groupby("family")[["p_mean", "p_minimax"]].agg(lambda x: sorted(x.unique())).to_string())
    print(wn[wn.by == "all"].round(3).to_string())


if __name__ == "__main__":
    main()
