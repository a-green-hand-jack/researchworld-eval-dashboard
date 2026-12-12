"""Table (C6/E7): explainer noise against model-refit noise, by cell.

results/e7_context_ratio.csv, first 50 population instances: ratio = (mean over repeats, features, instances of the squared error
of the estimator against the exact phi*) / (mean over features of the variance of the exact phi* over 5 refits of the same learner on a
bootstrap resample of the training rows; same background and instances), at the default budget (j=0, `is_default`) and at 1/8 of it
(j=-3), for KS, permutation SHAP and KS-CL; shown in percent, ratios above 100% (explainer noise larger than refit noise) in bold. Last
column: mean test AUC of the refit models. Intervals (instance bootstrap) and the share of instances with explainer variance above refit
variance are in the file; 5 refits are few: the interval reflects instances, not refit-seed variance. Library-default KernelSHAP is
exact for d <= 11 here and is not a row. The medians in the last row are checked against results/numbers.json (e7.<est>.median_ratio_at_default).
usage: table_e7_context.py RESULTS_DIR OUT.tex
"""
import argparse, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest, tex

ap = argparse.ArgumentParser(); ap.add_argument("results"); ap.add_argument("out"); a = ap.parse_args()
f = lambda n: os.path.join(a.results, n)
e = pd.read_csv(f("e7_context_ratio.csv")); nums = json.load(open(f("numbers.json")))
ests = ["ks", "perm", "ks_cl"]

def pct(x):
    p = 100 * x
    t = f"{p:.2f}" if p < 1 else (f"{p:.1f}" if p < 10 else f"{p:.0f}")
    return r"\textbf{" + t + "}" if p > 100 else t

rows = []
for d in fs.DATASETS:
    for m in fs.MODELS:
        r = [f"{fs.DATASET_LABEL[d].split(' ')[0]} {fs.MODEL_LABEL[m]}"]
        for est in ests:
            for dflt in (True, False):
                x = e[(e.dataset == d) & (e.model == m) & (e.estimator == est) & (e.is_default == dflt)]
                assert len(x) == 1; r.append(pct(x.ratio.iloc[0]))
        r.append(f"{e[(e.dataset == d) & (e.model == m)].refit_test_auc_mean.iloc[0]:.2f}")
        rows.append(r)
rows.append(None)
med = ["median over cells"]
for est in ests:
    for dflt in (True, False):
        x = e[(e.estimator == est) & (e.is_default == dflt)].ratio
        assert len(x) == 12
        if dflt: assert abs(nums[f"e7.{est}.median_ratio_at_default"]["value"] - x.median()) < 1e-9
        med.append(pct(x.median()))
rows.append(med + [""])
header = [""] + ["$m$", "$m/8$"] * 3 + ["AUC"]
groups = [("KS", 1, 2), ("perm", 3, 4), ("KS-CL", 5, 6)]
open(a.out, "w").write(tex.tabular(header, rows, "l" + "rr" * 3 + "r", groups=groups, colsep=4))
manifest.record(a.out, "scripts/table_e7_context.py", [f("e7_context_ratio.csv"), f("numbers.json")])
print("wrote", a.out)
