"""Tab A8 (appendix, post hoc): the language-model matrices (family split, random 20% targets, PPCA, per-benchmark squared z error).

One row per matrix, reading results/llm/: claims.csv (claim sel_greedyA, split family: k-cells in which greedy A beats random with a
family-clustered 95% interval excluding 0, n_cells_hold of n_cells), paired.csv (pair ridge-vs-ppca|random at k = 3: ridge minus PPCA,
negative = ridge better, with its 95% interval), law_ratio.csv (family split, selections greedyA and random x metrics per_bench and
aggregate x the k grid: cells whose 95% interval of real / predicted error excludes 1, split by side) for the matrix and its two
negative controls (columns permuted; rank-1 + noise). Matrix sizes (models x columns) are those of the results README
(Language-model matrices section); `groups` is n_families of law_ratio.csv: the held-out groups, which are also the bootstrap clusters.
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

a = common.parse(__doc__)
prelim = common.require_final(a.results, ["llm/*.csv"], a.preliminary)
cl = common.load(a.results, "llm/claims.csv")
pa = common.load(a.results, "llm/paired.csv")
lr = common.load(a.results, "llm/law_ratio.csv")
SIZE = {"lite28": (91, 28), "olb2": (4508, 40), "olb1": (7102, 62), "olb12": (402, 102)}   # results README, Language-model matrices
ROWS = [("lite28", "HELM Lite"), ("olb2", "OLB v2"), ("olb12", "OLB v1+v2 overlap"), ("olb1", "OLB v1")]
f3 = lambda x: f"{1e3 * x:.1f}".replace("-", "$-$")


def excl(m):
    d = lr[(lr.matrix == m) & (lr.split == "family")]
    up, dn = int((d.ratio_lo > 1).sum()), int((d.ratio_hi < 1).sum())
    return up, dn, len(d)


def fmt(m):
    up, dn, n = excl(m)
    return f"{up + dn}/{n}" + (f" ({up} above, {dn} below)" if dn else "")


def fmt_short(m):
    up, dn, n = excl(m)
    return f"{up + dn}/{n}" + ((" (all $<1$)" if dn == up + dn else f" ({dn} $<1$)") if dn else "")


L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{lrrcccccc}", r"\toprule",
     r" & & & greedy A & ridge $-$ PPCA & \multicolumn{3}{c}{law-ratio cells excluding 1} \\",
     r"\cmidrule(lr){6-8}",
     r"Matrix & models & columns & beats random & $k=3$, $10^{-3}$ [95\% CI] & matrix & permuted & rank-1 \\", r"\midrule"]
rows = []
for m, lab in ROWS:
    c = cl[(cl.matrix == m) & (cl.split == "family") & (cl.claim_id == "sel_greedyA")].iloc[0]
    p = pa[(pa.matrix == m) & (pa.split == "family") & (pa.pair == "ridge-vs-ppca|random") & (pa.k == 3)].iloc[0]
    nm, nc = SIZE[m]
    L.append(f"{lab} & {nm:,} & {nc} & {int(c.n_cells_hold)}/{int(c.n_cells)} & {f3(p['diff'])} [{f3(p.lo)}, {f3(p.hi)}] & "
             f"{fmt_short(m)} & {fmt_short(m + '_permuted_columns')} & {fmt_short(m + '_rank1_noise')} \\\\")
    rows.append((m, nm, nc, c.n_cells_hold, c.n_cells, p["diff"], p.lo, p.hi, fmt(m), fmt(m + "_permuted_columns"), fmt(m + "_rank1_noise"),
                 int(lr[(lr.matrix == m) & (lr.split == "family")].n_families.iloc[0])))
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
os.makedirs(a.outdir, exist_ok=True)
open(os.path.join(a.outdir, "tab8_llm.tex"), "w").write(("% PRELIMINARY\n" if prelim else "") + "\n".join(L) + "\n")
per = "; ".join(f"{lab}: {r[8]} (permuted {r[9]}, rank-1 {r[10]}), {r[11]} held-out groups" for (m, lab), r in zip(ROWS, rows))
md = ("Tab A8 (appendix, post hoc; sources `llm/claims.csv`, `llm/paired.csv`, `llm/law_ratio.csv`; matrix sizes from the results README) proposed caption: The four language-model matrices (OLB = Open LLM Leaderboard; v1+v2 overlap = models on both), family-held-out, "
      "targets = random 20% of the columns, PPCA inference, per-benchmark error in squared z units. 'greedy A beats random': k-cells (of the k grid, cells where both arms are defined) at which greedy A has the lower error with a "
      "family-clustered 95% bootstrap interval excluding 0. 'ridge minus PPCA': paired difference at k = 3 with random selection, in units of 10^-3 z^2 (negative: ridge better), 95% family-clustered interval. "
      "Law-ratio cells: real error over the exact finite-sample prediction, over the k grid x selection (greedy A, random) x metric (per-benchmark, mean over T); a cell counts when its 95% interval excludes 1; "
      "cells below 1 (the law over-predicts) are marked, all other counted cells are above 1. The two right-hand columns give the same count for the negative controls "
      "(columns permuted within the matrix; rank-1 plus noise), which carry no benchmark structure or only one factor: the rate at which the interval excludes 1 is not by itself evidence of structure. "
      "Open LLM Leaderboard v1 has no category-held-out targets (57 of 62 columns are MMLU subtasks) and, as the only matrix with cells below 1, the law over-predicts its error. "
      "HELM Lite is the run-level matrix of 91 models by 28 columns from 9 scenario families (results README); olb1 and olb2 histories are capped at 3,000 rows; groups smaller than 20 rows are packed into shared held-out folds, which are the bootstrap clusters.\n"
      f"Per matrix, law-ratio cells excluding 1: {per}.\n")
open(os.path.join(a.outdir, "tab8_llm.md"), "w").write(md)
common.provenance(a.results, a.outdir, "tab8_llm", ["llm/claims.csv", "llm/paired.csv", "llm/law_ratio.csv"])
