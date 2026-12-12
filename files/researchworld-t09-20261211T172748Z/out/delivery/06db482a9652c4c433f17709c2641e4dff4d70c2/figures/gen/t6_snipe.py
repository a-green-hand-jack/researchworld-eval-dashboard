r"""Appendix Table A6 (C12): SNIPE(1) and SNIPE(2) against the Chin regression.
A  Paired RMSE ratio SNIPE / Chin (geometric mean over cells, two-stage bootstrap 95% interval), Bernoulli designs, s > 0, noise level 0.5, original and confirmatory
   blocks separately (`snipe/sn_ratio.csv`, groups `design=bern, set=original|confirmatory`, level `all mechanisms` / `mechanism x`); last row: clustered SNIPE(1) under
   cluster designs (`design=cluster, set=original`; SNIPE(2) is undefined there).
B  By target degree d (Bernoulli, all blocks pooled): median SD ratio SNIPE(1)/Chin (`snipe/sn_sd.csv`) and share of cells in which SNIPE(1), SNIPE(2) has the lower RMSE
   (`snipe/sn_wins.csv`, `mechanism x p_half x d_target`, shares re-pooled over p = 1/2 and p != 1/2 with the cell counts as weights).
D  Where SNIPE has the lower RMSE: counts of those cells in which the regression beats DM / Hajek, and SNIPE is lowest of five (`snipe/sn_wins_vs_comparators.csv`; rows with a target degree only).
C  Bias on (a), (b), (f), normalised by the GATE: mean over cells and the share of cells more than 3 MC-SE from 0 (`snipe/sn_unbiased.csv`, `all p`, `all` blocks).
Usage: t6_snipe.py RESULTS_DIR OUT_DIR
"""
import argparse
import pathlib

import numpy as np
import pandas as pd

import common

ap = argparse.ArgumentParser()
ap.add_argument("data"); ap.add_argument("out")
a = ap.parse_args()
S = pathlib.Path(a.data) / "snipe"
_, meta = common.load(a.data, "cells")
o = common.out_dir(meta, a.out)
MN = dict(zip("abcdefgh", ["(a) linear", "(b) count", "(c) saturating", "(d) threshold", "(e) multi-hop", "(f) interaction", "(g) convex$^*$", "(h) sigmoid$^*$"]))
neg = lambda s: s.replace("-", "$-$")

# ---- A
r = pd.read_csv(S / "sn_ratio.csv")
def rr(group, level, est):
    k = r[(r.group == group) & (r.level == level) & (r.estimator == est)]
    return k.iloc[0] if len(k) else None
def cell(k):
    return "--" if k is None else f"{k.geo_mean_ratio_to_chin:.2f} [{k.ratio_ci_lo:.2f}, {k.ratio_ci_hi:.2f}]"
tex = [r"\noindent\textbf{A}\enspace paired RMSE ratio, SNIPE over Chin regression (geometric mean over cells, 95\% interval)\par\smallskip",
       r"{\setlength{\tabcolsep}{3pt}\begin{tabular}{@{}lrr@{\hspace{9pt}}rr@{}}", r"\toprule",
       r"& \multicolumn{2}{c}{original block} & \multicolumn{2}{c}{confirmatory block} \\", r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}",
       r"& SNIPE(1) & SNIPE(2) & SNIPE(1) & SNIPE(2) \\", r"\midrule"]
A = []
rows = [(m, f"mechanism {m}") for m in "abcdefgh"] + [("all", "all mechanisms")]
for m, lev in rows:
    ks = [rr(f"design=bern, set={st}", lev, e) for st in ("original", "confirmatory") for e in ("snipe1", "snipe2")]
    lab = "all mechanisms" if m == "all" else MN[m]
    if m == "all":
        tex.append(r"\midrule")
    tex.append(lab + " & " + " & ".join(cell(k) for k in ks) + r" \\")
    for (st, e), k in zip([(s, e) for s in ("original", "confirmatory") for e in ("snipe1", "snipe2")], ks):
        if k is not None:
            A.append(dict(panel="A", set=st, design="bernoulli", mechanism=m, estimator=e, n_cells=int(k.n_cells), geo_mean_ratio=k.geo_mean_ratio_to_chin, ci_lo=k.ratio_ci_lo, ci_hi=k.ratio_ci_hi,
                          share_cells_below_1=k.share_cells_below_1))
kc = rr("design=cluster, set=original", "all mechanisms", "snipe1")
tex.append(r"clustered SNIPE(1)$^\ddagger$ & " + cell(kc) + r" & -- & -- & -- \\")
A.append(dict(panel="A", set="original", design="cluster", mechanism="all", estimator="snipe1", n_cells=int(kc.n_cells), geo_mean_ratio=kc.geo_mean_ratio_to_chin, ci_lo=kc.ratio_ci_lo,
              ci_hi=kc.ratio_ci_hi, share_cells_below_1=kc.share_cells_below_1))
tex += [r"\bottomrule", r"\end{tabular}}", r"\medskip", ""]

# ---- B
sd = pd.read_csv(S / "sn_sd.csv"); sd = sd[sd.mechanism != "all"].set_index(["mechanism", "d_target"])
w = pd.read_csv(S / "sn_wins.csv"); w = w[w.by == "mechanism x p_half x d_target"].copy()
w["k"] = w.share_snipe_lower_rmse * w.n_cells
sh = w.groupby(["estimator", "mechanism", "d_target"]).agg(n=("n_cells", "sum"), k=("k", "sum")); sh["share"] = sh.k / sh.n
D = [5, 20, 80]
tex += [r"\noindent\textbf{B}\enspace by degree $d$: SD ratio SNIPE(1)/Chin (median) and share of cells in which SNIPE has the lower RMSE\par\smallskip",
        r"{\setlength{\tabcolsep}{4pt}\begin{tabular}{@{}lrrr@{\hspace{14pt}}rrr@{\hspace{14pt}}rrr@{}}", r"\toprule",
        r"& \multicolumn{3}{c}{SD ratio} & \multicolumn{3}{c}{SNIPE(1) wins} & \multicolumn{3}{c}{SNIPE(2) wins} \\",
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}\cmidrule(lr){8-10}", r"$d=$ & " + " & ".join(str(d) for d in D * 3) + r" \\", r"\midrule"]
for m in "abcdefgh":
    v = [f"{sd.loc[(m, d)].median_sd_ratio_snipe1:.1f}" for d in D] + [f"{100 * sh.loc[(e, m, d)].share:.0f}\\%" for e in ("snipe1", "snipe2") for d in D]
    tex.append(MN[m] + " & " + " & ".join(v) + r" \\")
    for d in D:
        A.append(dict(panel="B", set="all", design="bernoulli", mechanism=m, d=d, n_cells=int(sh.loc[("snipe1", m, d)].n), median_sd_ratio_snipe1=sd.loc[(m, d)].median_sd_ratio_snipe1,
                      share_lower_rmse_snipe1=sh.loc[("snipe1", m, d)].share, share_lower_rmse_snipe2=sh.loc[("snipe2", m, d)].share))
tex += [r"\bottomrule", r"\end{tabular}}", r"\medskip", ""]

# ---- C
u = pd.read_csv(S / "sn_unbiased.csv"); u = u[(u.p_set == "all p") & (u.set == "all")].set_index(["estimator", "mechanism"])
tex += [r"\noindent\textbf{C}\enspace bias in units of the GATE, and share of cells more than 3 MC-SE from zero\par\smallskip",
        r"{\setlength{\tabcolsep}{3pt}\begin{tabular}{@{}lrrrr@{}}", r"\toprule",
        r"& \multicolumn{2}{c}{SNIPE(1)} & \multicolumn{2}{c}{SNIPE(2)} \\", r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}",
        r"& mean bias & $>3$ MC-SE & mean bias & $>3$ MC-SE \\", r"\midrule"]
for m in "abf":
    cs = []
    for e in ("snipe1", "snipe2"):
        k = u.loc[(e, m)]
        cs += [neg(f"{k.mean_bias:.4f}") + ("$^\\dagger$" if not k.claimed else ""), f"{100 * k.share_beyond_3_se:.1f}\\%"]
        A.append(dict(panel="C", mechanism=m, estimator=e, n_cells=int(k.n_cells), mean_bias_over_gate=k.mean_bias, max_abs_bias=k.max_abs_bias, share_beyond_3_se=k.share_beyond_3_se,
                      max_abs_z=k.max_abs_z, claimed_unbiased=bool(k.claimed)))
    tex.append(MN[m] + " & " + " & ".join(cs) + r" \\")
tex += [r"\bottomrule", r"\end{tabular}}", r"\medskip", ""]

# ---- D
v = pd.read_csv(S / "sn_wins_vs_comparators.csv"); v = v[v.d_target.notna()]
tex += [r"\noindent\textbf{D}\enspace cells in which SNIPE has the lower RMSE than the regression: counts of those cells won by the regression against DM and H\'ajek$_q$ (threshold $q$)\par\smallskip",
        r"{\setlength{\tabcolsep}{3pt}\begin{tabular}{@{}lrrrrrrr@{}}", r"\toprule",
        r"& & & \multicolumn{4}{c}{regression better than} & SNIPE \\", r"\cmidrule(lr){4-7}",
        r"& cells & SNIPE lower & DM & H\'ajek$_{.75}$ & H\'ajek$_1$ & all three & lowest of 5 \\", r"\midrule"]
for _, k in v.sort_values(["estimator", "mechanism", "d_target"]).iterrows():
    e = "SNIPE(1)" if k.estimator == "snipe1" else "SNIPE(2)"
    tex.append(f"{e}, ({k.mechanism}), $d={int(k.d_target)}$ & {int(k.n_cells_all)} & {int(k.n_cells_snipe_lower)} & {int(k.chin_beats_dm)} & {int(k.chin_beats_hajek75)} & "
               f"{int(k.chin_beats_hajek100)} & {int(k.chin_beats_all_three)} & {int(k.snipe_beats_all_three)} " + r"\\")
    A.append(dict(panel="D", estimator=k.estimator, mechanism=k.mechanism, d=int(k.d_target), n_cells=int(k.n_cells_all), n_snipe_lower=int(k.n_cells_snipe_lower),
                  chin_beats_dm=int(k.chin_beats_dm), chin_beats_hajek75=int(k.chin_beats_hajek75), chin_beats_hajek100=int(k.chin_beats_hajek100),
                  chin_beats_all_three=int(k.chin_beats_all_three), snipe_lowest_of_five=int(k.snipe_beats_all_three)))
tex += [r"\bottomrule", r"\end{tabular}}"]
(o / "t6_snipe.tex").write_text("\n".join(tex) + "\n")
pd.DataFrame(A).to_csv(o / "t6_snipe.csv", index=False)
print("rows:", len(A))
