"""Table 2 (C5b): coverage and width of the intervals for the pooled regression, by outcome class, design and graph family.

Input: experiment-repo results/summary/c5_cells.csv (grid e5_inference: ER, BA, SBM, n = 3000, mean degree 8 and 32, p in {0.1, 0.3, 0.5},
Bernoulli and cluster designs (10 clusters), 3 graph instances, 9 outcomes, R = 300 replications per cell, B = 100 bootstrap replicates; one row
per graph instance x design x p x degree x outcome). Estimator reg_frac (pooled fraction regression). Intervals est +- 1.96 SE with
hc = iid sandwich, cl = cluster-robust over the design clusters (cluster design) or Louvain communities (Bernoulli), bi = iid bootstrap,
bb = block bootstrap over the same blocks; B-A = bias-aware interval est +- (1.96 se_bb + D), D = corner disagreement of the replication.
Coverage is the coverage of the GATE over replications with a defined SE (cell file: cov_*), the defined share is shown for the block bootstrap
(the others are defined in every replication). Entries are means over the cells of the row (18 or 126 graph-instance x p x degree x outcome cells);
the MC SE of such a mean is sqrt(sum_cells c (1 - c) / R_defined) / cells. |bias|/SD is the mean over the cells of |bias| / SD of the estimator.
Writes tables/table2_inference.tex (main: linear and non-linear g), table2_full.tex (adds the count-linear outcome), table2_cells.csv, table2_inference.json.
Usage: python table2_inference.py C5_CELLS_CSV OUTDIR
"""
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pool as poolmod

TYPES = ["hc", "cl", "bi", "bb"]
NEED = (["curv", "fam", "design", "p", "R", "bias_frac", "sd_frac", "cov_reg_frac_bias_aware", "width_reg_frac_bb",
         "width_reg_frac_bias_aware", "def_reg_frac_bb"] + [f"cov_reg_frac_{t}" for t in TYPES] + [f"def_reg_frac_{t}" for t in TYPES])
CLASSES = [("linear", "linear $g$"), ("nonlinear_g", "non-linear $g$"), ("countlin", "linear in count")]
DESIGNS = [("bern", "Bern."), ("cluster", "Cluster")]
FAMS = ["ER", "BA", "SBM"]


def pooled(d):
    g = d.groupby(["curv", "design", "fam"])
    rows = []
    for (cv, ds, fam), q in g:
        r = dict(curv=cv, design=ds, fam=fam, cells=len(q), R=int(q.R.min()), bias_over_sd=float((q.bias_frac.abs() / q.sd_frac).mean()))
        for t in TYPES + ["bias_aware"]:
            col = f"cov_reg_frac_{t}"
            c = q[col].values
            dfn = q["def_reg_frac_bb" if t == "bias_aware" else f"def_reg_frac_{t}"].values * q.R.values
            r[t] = float(np.nanmean(c))
            r[t + "_se"] = float(np.sqrt(np.nansum(c * (1 - c) / dfn)) / len(c))
        r["def_bb"] = float(q.def_reg_frac_bb.mean())
        r["def_bb_min"] = float(q.def_reg_frac_bb.min())
        r["width_bb"] = float(q.width_reg_frac_bb.mean())
        r["width_ba"] = float(q.width_reg_frac_bias_aware.mean())
        rows.append(r)
    return pd.DataFrame(rows)


def tabular(t, classes):
    L = [r"\begin{tabular}{llrrrrrrrrr}", r"\toprule",
         r"Truth & Design, graph & $|$bias$|$/SD & \multicolumn{4}{c}{Coverage} & B-A & Def. bb & \multicolumn{2}{c}{Width} \\",
         r"\cmidrule(lr){4-7} \cmidrule(lr){10-11}",
         r" & & & hc & cl & bi & bb & cov. & & bb & B-A \\", r"\midrule"]
    first = True
    for cv, lab in classes:
        if not first:
            L.append(r"\midrule")
        first = False
        n = 0
        for ds, dlab in DESIGNS:
            for fam in FAMS:
                r = t[(t.curv == cv) & (t.design == ds) & (t.fam == fam)]
                if len(r) != 1:
                    raise SystemExit(f"c5_cells.csv: {len(r)} pooled rows for {cv}/{ds}/{fam}")
                r = r.iloc[0]
                head = lab if n == 0 else ""
                L.append(f"{head} & {dlab}, {fam} & {r.bias_over_sd:.2f} & {r.hc:.2f} & {r.cl:.2f} & {r.bi:.2f} & {r.bb:.2f} & "
                         f"{r.bias_aware:.2f} & {r.def_bb:.2f} & {r.width_bb:.2f} & {r.width_ba:.2f} \\\\")
                n += 1
    L += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(L) + "\n"


def main():
    src, outdir = sys.argv[1], sys.argv[2]
    d = pd.read_csv(src)
    poolmod.need(d, NEED, src)
    poolmod.complete(d, ["curv", "fam", "design", "R", "bias_frac", "sd_frac", "def_reg_frac_bb", "width_reg_frac_bb"], src)
    t = pooled(d)
    os.makedirs(outdir, exist_ok=True)
    open(os.path.join(outdir, "table2_inference.tex"), "w").write(tabular(t, CLASSES[:2]))
    open(os.path.join(outdir, "table2_full.tex"), "w").write(tabular(t, CLASSES))
    t.round(5).to_csv(os.path.join(outdir, "table2_cells.csv"), index=False)
    rev = subprocess.run(["git", "-C", os.path.dirname(os.path.abspath(src)), "rev-parse", "--short=12", "HEAD"], capture_output=True,
                         text=True).stdout.strip()
    main_ = t[t.curv.isin(["linear", "nonlinear_g"])]
    meta = {"input": os.path.basename(src), "input_commit": f"experiment-repo main {rev}", "script": "figtab/table2_inference.py",
            "config": {"graphs": FAMS, "n": int(d.n.iloc[0]) if "n" in d else 3000, "mean_degree": sorted(d.mean_deg.round(0).unique().tolist()),
                       "p": sorted(d.p.unique().tolist()), "designs": {"bern": "Bernoulli", "cluster": "10 clusters"},
                       "instances": 3, "R_per_cell_min_max": [int(d.R.min()), int(d.R.max())], "B": 100,
                       "estimator": "reg_frac", "nominal": 0.95, "cells_rows": sorted(t.cells.unique().tolist())},
            "intervals": "hc iid sandwich; cl cluster-robust over design clusters (cluster) or Louvain communities (Bernoulli); "
                         "bi iid bootstrap; bb block bootstrap over the same blocks; B-A est +- (1.96 se_bb + D)",
            "coverage_over": "replications with a defined SE; def_bb is the share defined for the block bootstrap (hc, cl, bi: always defined)",
            "mc_se_coverage_max_main": round(float(max(main_[t_ + "_se"].max() for t_ in TYPES + ["bias_aware"])), 3),
            "def_bb_min_cell": round(float(d.def_reg_frac_bb.min()), 3),
            "def_bb_range_main_rows": [round(float(main_.def_bb.min()), 2), round(float(main_.def_bb.max()), 2)],
            "mean_over": "cells of a row (graph instance x p x mean degree x outcome); cell-to-cell spread is not an MC error and is in table2_cells.csv only as the mean",
            "rows_main": "linear and non-linear g (non-linear includes the Gamma = 2 forms)"}
    json.dump(meta, open(os.path.join(outdir, "table2_inference.json"), "w"), indent=1)
    print("wrote table2_inference.tex, table2_full.tex, table2_cells.csv, table2_inference.json")


main()
