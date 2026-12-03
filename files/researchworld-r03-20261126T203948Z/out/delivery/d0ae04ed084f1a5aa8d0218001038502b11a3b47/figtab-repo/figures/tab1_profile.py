"""Tab 1 (appendix, C0): the data. One row per matrix of the main and appendix experiments.

Reads results/profile.csv: history models (rows), benchmarks (columns), share of missing cells in the history, test models and
test families (the family-held-out folds' test population: models that are complete on the matrix), share of variance explained by the
first one and first three principal components of the z-scored submatrix of the test (complete) models, and the rank chosen by nested CV on the design history
(`eff_rank_cv_median`; computed for the two main matrices only). Empty cells are not computed, not zero.
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

a = common.parse(__doc__)
p = common.load(a.results, "profile.csv")
prelim = common.require_final(a.results, ["profile.csv"], a.preliminary)
NAME = {"block60": "MTEB block60", "block40": "MTEB block40", "eng_v2": "MTEB(eng,v2)", "helm_mmlu": "HELM-MMLU"}


def f(x, fmt):
    return "--" if not np.isfinite(x) else fmt.format(x)


L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{lrrrrrrrr}", r"\toprule",
     r"Matrix & Models & Bench. & Missing & Test models & Test fam. & PC1 & PC1--3 & CV rank \\", r"\midrule"]
for m in NAME:
    r = p[p.matrix == m]
    if r.empty:
        continue
    r = r.iloc[0]
    L.append(f"{NAME[m]} & {int(r.n_models)} & {int(r.n_bench)} & {100 * r.missing_frac:.0f}\\% & {int(r.n_test_models)} & {int(r.n_test_families)} & "
             f"{100 * r.top_sv_share:.0f}\\% & {100 * r.top3_sv_share:.0f}\\% & {f(r.eff_rank_cv_median, '{:.0f}')} \\\\")
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
os.makedirs(a.outdir, exist_ok=True)
open(os.path.join(a.outdir, "tab1_profile.tex"), "w").write(("% PRELIMINARY\n" if prelim else "") + "\n".join(L) + "\n")
open(os.path.join(a.outdir, "tab1_profile.md"), "w").write(
    "Tab A1 proposed caption: The matrices (history = models used to fit; test models are those complete on all columns). Missing = share of missing cells in the history; "
    "PC1 / PC1--3 = share of the variance of the z-scored test-model submatrix explained by the first / first three principal components; "
    "CV rank = median rank chosen by nested CV on the design history (two main matrices only). HELM-MMLU is complete; MTEB matrices are greedy complete blocks (block60, block40) or "
    "the official task list of MTEB(eng, v2).\n")
common.provenance(a.results, a.outdir, "tab1_profile", ["profile.csv"])
