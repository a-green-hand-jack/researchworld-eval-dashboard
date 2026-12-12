"""Table 1 (C0): all estimators at the baseline configuration, bias / SD / RMSE and coverage by outcome form.

Input: experiment-repo results/summary/e0_baseline_cells.csv (grid e0_baseline: ER, n = 5000, mean degree about 10,
Bernoulli(0.3), tau = gamma = 1 so GATE = 2 in every cell, iid noise sigma = 1, baseline heterogeneity alpha_sd = 1,
R = 500 per instance, 4 graph instances; one row per instance x outcome x estimator). Per (outcome, estimator) the instances
are pooled: bias, SD, RMSE and coverage are the means over the 4 instances; the MC SE of the bias and RMSE is
sqrt(sum se^2)/4 from the file's per-instance SEs; SD is reported without SE (sd / sqrt(2 (R_total - 1)), about 1.6% of the SD).
Coverage = coverage of the GATE by the iid-sandwich (hc) interval at nominal 95%; empty where the file has none (the
estimator has no interval). Coverage is over replications with a defined SE; the file's def_hc is the defined share.
Writes tables/table1_baseline.tex (3 forms, main text), tables/table1_full_a.tex and table1_full_b.tex (all 5 forms, 3 + 2, every estimator
named below), tables/table1_cells.csv (the pooled numbers with their SEs) and tables/table1_baseline.json.
Usage: python table1_baseline.py E0_BASELINE_CELLS_CSV OUTDIR
"""
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pool as poolmod

NEED = ["graph", "n", "gseed", "design", "p", "outcome", "form", "estimator", "R", "n_nan", "gate", "bias", "bias_se", "sd",
        "rmse", "rmse_se", "cov_hc", "def_hc"]
FORMS = [("lin", "linear"), ("quad_b1", "quadratic"), ("thresh0.5", "step at $0.5$")]
ALL_FORMS = [("lin", "linear"), ("quad_b1", "quadratic"), ("sat4", "saturating"), ("convex4", "convex"),
             ("thresh0.5", "step at $0.5$")]
# (estimator in the file, row label, group)
ROWS = [("dim", "Difference in means", 0), ("yu", "Yu-type", 0), ("hu", "Han--Ugander-type", 0),
        ("chin_frac", "Chin (separate slopes)", 1), ("reg_frac", "Pooled, fraction", 1),
        ("reg_poly2", "Pooled, quadratic", 1),
        ("oracle_exposure", "Oracle exposure", 2), ("oracle_form", "Oracle form", 2)]
FULL_ROWS = ROWS[:3] + [("yu_pilot", "Yu-type (pilot baseline)", 0)] + ROWS[3:6] + [
    ("reg_int", "Pooled, with interaction", 1),
    ("chin_count", "Chin, separate slopes, count", 1), ("reg_count", "Pooled regression, count", 1),
    ("reg_frac_cov", "Pooled, fraction + covariates", 1), ("reg_poly3", "Pooled, cubic in fraction", 1)] + ROWS[6:]


def num(v, nd=2):
    s = f"{abs(v):.{nd}f}"
    return ("$-$" if v < 0 and float(s) != 0 else "") + s


def pooled(d, out_forms):
    d = d[d.outcome.isin([o for o, _ in out_forms])]
    g = d.groupby(["outcome", "estimator"])
    t = g.agg(k=("gseed", "size"), R=("R", "min"), bias=("bias", "mean"), sd=("sd", "mean"), rmse=("rmse", "mean"),
              cov=("cov_hc", "mean"), n_cov=("cov_hc", "count"), defined=("def_hc", "mean"),
              se_b=("bias_se", lambda v: float(np.sqrt((v ** 2).sum()))), se_r=("rmse_se", lambda v: float(np.sqrt((v ** 2).sum()))),
              n_nan=("n_nan", "sum")).reset_index()
    t["bias_se"] = t.se_b / t.k
    t["rmse_se"] = t.se_r / t.k
    return t.drop(columns=["se_b", "se_r"])


def tabular(t, rows, forms):
    nf = len(forms)
    L = [r"\begin{tabular}{l" + "rrrr" * nf + "}", r"\toprule"]
    L.append("Estimator & " + " & ".join(r"\multicolumn{4}{c}{" + lab + "}" for _, lab in forms) + r" \\")
    L.append(" ".join(f"\\cmidrule(lr){{{2 + 4 * i}-{5 + 4 * i}}}" for i in range(nf)))
    L.append(" & " + " & ".join("Bias & SD & RMSE & Cov." for _ in forms) + r" \\")
    L.append(r"\midrule")
    grp = None
    for est, lab, g in rows:
        if grp is not None and g != grp:
            L.append(r"\midrule")
        grp = g
        cells = []
        for oc, _ in forms:
            r = t[(t.outcome == oc) & (t.estimator == est)]
            if len(r) != 1:
                raise SystemExit(f"e0_baseline_cells.csv: {len(r)} pooled rows for {est} on {oc}")
            r = r.iloc[0]
            cells += [num(r.bias), num(r.sd), num(r.rmse), num(r["cov"]) if r.n_cov else "--"]
        L.append(lab + " & " + " & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(L) + "\n"


def main():
    src, outdir = sys.argv[1], sys.argv[2]
    d = pd.read_csv(src)
    poolmod.need(d, NEED, src)
    d = d[d.gate.notna() & (d.gate == 2)]
    for c in ["bias", "sd", "rmse", "bias_se", "rmse_se"]:
        if d[c].isna().any():
            raise SystemExit(f"{src}: missing values in {c}")
    t = pooled(d, ALL_FORMS)
    os.makedirs(outdir, exist_ok=True)
    open(os.path.join(outdir, "table1_baseline.tex"), "w").write(tabular(t, ROWS, FORMS))
    open(os.path.join(outdir, "table1_full_a.tex"), "w").write(tabular(t, FULL_ROWS, [ALL_FORMS[i] for i in (0, 1, 4)]))
    open(os.path.join(outdir, "table1_full_b.tex"), "w").write(tabular(t, FULL_ROWS, [ALL_FORMS[i] for i in (2, 3)]))
    t.round(5).to_csv(os.path.join(outdir, "table1_cells.csv"), index=False)
    shown = t[t.outcome.isin([o for o, _ in FORMS]) & t.estimator.isin([e for e, _, _ in ROWS])]
    nohu = shown[shown.estimator != "hu"]
    hu = shown[shown.estimator == "hu"]
    cov = shown[shown.n_cov > 0]
    rev = subprocess.run(["git", "-C", os.path.dirname(os.path.abspath(src)), "rev-parse", "--short=12", "HEAD"],
                         capture_output=True, text=True).stdout.strip()
    meta = {"input": os.path.basename(src), "input_commit": f"experiment-repo main {rev}",
            "script": "figtab/table1_baseline.py",
            "config": {"graph": "ER", "n": int(d.n.iloc[0]), "design": "bern", "p": float(d.p.iloc[0]), "gate": 2.0,
                       "alpha_sd": 1.0, "sigma": 1.0, "instances": int(t.k.max()), "R_per_instance": int(t.R.min())},
            "pooling": "mean over graph instances; bias and RMSE SE = sqrt(sum of per-instance SE^2)/k",
            "coverage_interval": "hc (iid sandwich), nominal 95%; mean over instances of the per-instance coverage over reps with a defined SE",
            "def_hc_min": float(d[d.cov_hc.notna()].def_hc.min()), "n_nan_total": int(d.n_nan.sum()),
            "bias_se_max_shown_except_hu": round(float(nohu.bias_se.max()), 3), "rmse_se_max_shown_except_hu": round(float(nohu.rmse_se.max()), 3),
            "bias_se_hu_range": [round(float(hu.bias_se.min()), 3), round(float(hu.bias_se.max()), 3)],
            "rmse_se_hu_range": [round(float(hu.rmse_se.min()), 3), round(float(hu.rmse_se.max()), 3)],
            "coverage_se_max": round(float(np.sqrt(0.25 / (cov.R * cov.k)).max()), 3),
            "rows_main": [e for e, _, _ in ROWS], "forms_main": [o for o, _ in FORMS]}
    json.dump(meta, open(os.path.join(outdir, "table1_baseline.json"), "w"), indent=1)
    print("wrote table1_baseline.tex, table1_full_a.tex, table1_full_b.tex, table1_cells.csv, table1_baseline.json")


main()
