"""Appendix tables (bare booktabs tabulars), written to OUT_DIR:
tab_A4_daxis.tex          German at d = 10, 14, 17, 20 (results/daxis.csv, ks, tau 0.9): operating point per model and claim. The four datasets are different
                        retrained models on nested feature subsets, so d is confounded with the model and the subset (descriptive).
tab_A8_e3.tex             E3 (results/e3_prediction.csv): median over testable (cell, claim) rows of log2(predicted/measured operating point) and the number of
                        testable rows (reached on both sides and not already adequate at the pilot budget m0), per estimator and sigma source; the pooled
                        column is checked against results/numbers.json (e3.<estimator>.<source>.median_log2_error / .n).
tab_A9_bigrun.tex         one run at 4x the budget vs the mean of 4 runs (results/bigrun_control.csv): median of diff = small - big (mean of 4 minus single big
                        run, share of runs right per instance, mean over instances) and the share of (cell, budget) rows with diff < 0, checked against
                        results/numbers.json (bigrun.<est>.<claim>.median_diff / .share_diff_negative).
usage: tables_appendix.py RESULTS_DIR OUT_DIR [--est ks]
"""
import argparse, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest, tex

ap = argparse.ArgumentParser(); ap.add_argument("results"); ap.add_argument("out"); ap.add_argument("--est", default="ks"); a = ap.parse_args()
f = lambda n: os.path.join(a.results, n)
os.makedirs(a.out, exist_ok=True)
nums = json.load(open(f("numbers.json"))); code = fs.EST_CODE[a.est]
CL = ["top1", "topk3", "topk5", "rbo", "rank3exact", "sign", "signall", "rel_l2_le_0.10"]
SN = {"ks": "KS", "perm": "perm", "ks_cl": "KS-CL", "kernel_paired": "KS", "permutation_antithetic": "perm", "kernel_paired_cl": "KS-CL"}
SHORT = {"top1": "top-1", "topk3": "top-3 set", "topk5": "top-5 set", "rbo": "RBO", "rank3exact": "top-3 exact", "sign": "sign", "signall": "all signs", "rel_l2_le_0.10": "rel. $L_2$"}

# ---- d axis
dx = pd.read_csv(f("daxis.csv")); dx = dx[(dx.estimator == code)]
DN = ["german10", "german14", "german17", "german"]
CD = ["top1", "topk3", "rank3exact", "sign"]
rows = []
for c in CD:
    for m in fs.MODELS:
        r = [f"{SHORT[c]} {fs.MODEL_LABEL[m]}"]
        for d in DN:
            x = dx[(dx.dataset == d) & (dx.model == m) & (dx.claim == c)]
            assert len(x) == 1, (d, m, c)
            b = x.op_ii_budget.iloc[0]; r.append("n.r." if np.isnan(b) else f"{int(b)}")
        rows.append(r)
    rows.append(None)
open(os.path.join(a.out, "tab_A4_daxis.tex"), "w").write(tex.tabular([""] + ["$d$=10", "$d$=14", "$d$=17", "$d$=20"], rows[:-1], "lrrrr", colsep=4))

# ---- E3
e = pd.read_csv(f("e3_prediction.csv"))
e = e[(e.tau == 0.9)]
t = e[e.log2_error.notna() & ~e.op_measured_at_or_below_m0.astype(bool)]
rows = []
for est in ["kernel_paired", "permutation_antithetic", "kernel_paired_cl"]:
    for src, lab in [("oracle", "pilot SD"), ("inrun_split", "half-run"), ("inrun", "in-run SE")]:
        x = t[(t.estimator == est) & (t.sigma_source == src)]
        if (e.estimator == est).sum() and ((e.estimator == est) & (e.sigma_source == src)).sum() == 0: continue
        r = [f"{SN[est]}, {lab}"]
        for c in ["top1", "topk3", "sign"]:
            y = x[x.claim == c]; r.append(f"${y.log2_error.median() + 0.0:+.1f}$ ({len(y)})" if len(y) else "--- (0)")
        key = f"e3.{est}.{src}"
        assert abs(x.log2_error.median() - nums[key + ".median_log2_error"]["value"]) < 1e-9 and len(x) == nums[key + ".n"]["value"], key
        r.append(f"${x.log2_error.median() + 0.0:+.1f}$ ({len(x)})")
        rows.append(r)
open(os.path.join(a.out, "tab_A8_e3.tex"), "w").write(tex.tabular(["", "top-1", "top-3 set", "sign", "pooled"], rows, "lrrrr", colsep=4))

# ---- big run
b = pd.read_csv(f("bigrun_control.csv"))
rows = []
for est in ["ks", "perm", "ks_cl"]:
    r = [SN[est]]
    for c in ["top1", "top3set"]:
        x = b[(b.estimator == est) & (b.claim == c)]
        med, neg = x["diff"].median(), (x["diff"] < 0).mean()
        k = f"bigrun.{est}.{c}"
        assert abs(med - nums[k + ".median_diff"]["value"]) < 1e-9 and abs(neg - nums[k + ".share_diff_negative"]["value"]) < 1e-9, (k, med, neg)
        r += [f"${med + 0.0:+.4f}$", f"{neg:.2f}"]
    rows.append(r)
open(os.path.join(a.out, "tab_A9_bigrun.tex"), "w").write(tex.tabular(["", "median", "share $<0$", "median", "share $<0$"], rows, "lrrrr",
      groups=[("top-1", 1, 2), ("top-3 set", 3, 4)], colsep=4))
for n, ins in [("tab_A4_daxis.tex", ["daxis.csv"]), ("tab_A8_e3.tex", ["e3_prediction.csv", "numbers.json"]), ("tab_A9_bigrun.tex", ["bigrun_control.csv", "numbers.json"])]:
    manifest.record(os.path.join(a.out, n), "scripts/tables_appendix.py", [f(i) for i in ins])
print("wrote", a.out)
