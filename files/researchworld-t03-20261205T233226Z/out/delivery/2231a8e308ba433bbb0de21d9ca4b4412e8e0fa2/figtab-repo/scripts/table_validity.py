"""Appendix A5: validity of the pipeline (E0), two bare booktabs tables.

tab_A5_validity_cells.tex  one row per (dataset, model) cell, from
   results/validity_lookup.json  max |lookup implementation - sklearn predict_proba| (LR, MLP; RF/GB are sklearn's own predict_proba: ---),
   results/validity_trees.json   max |interventional TreeSHAP - exact phi*| / max|phi*| on a few instances of the dataset (RF: probability, GB: log-odds; LR/MLP: ---),
   results/lib_check.csv         number of (claim in top-1, top-3 set, sign) x (budget index 5, 6, 7) rows where |mean KS - mean library KernelExplainer| <= 0.05
                                 and the tau = 0.9 label agree (`pass`), of the rows (a failed row: see the stub),
   results/e0d.csv               largest |z| of (grid-run mean - freshly seeded single-budget run mean) over estimators (KS, KS-CL, perm), claims and the 2 budgets, and
                                 the largest `identity_max_abs_diff` (same seed, prefix of the stream against a single call).
   Totals (largest |z|, largest identity difference, largest tree-SHAP relative difference) are checked against results/numbers.json (validity.*).
tab_A5_validity_synth.tex  synthetic games with known phi (results/validity.json; d = 12, 1000 runs per estimator at the three budgets `synth_budgets` = 518, 2072, 8288 = 2^j x library default, j = -2, 0, 2: code/scripts/validity.py): mean relative L2 error of the
   estimate and, for the estimators that report an in-run SE (KS-CL, perm), the coverage of the 95% interval. In the additive game KS and perm are exact
   up to rounding (relative L2 ~ 1e-15); the in-run SE of perm is 0 there (the file's bias/SD ratio is ~1e285), so its coverage is not meaningful and is marked.
usage: table_validity.py RESULTS_DIR OUT_DIR
"""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest, tex

R, out = sys.argv[1:3]
f = lambda n: os.path.join(R, n)
nums = json.load(open(f("numbers.json")))
look, trees, val = (json.load(open(f(n))) for n in ["validity_lookup.json", "validity_trees.json", "validity.json"])
lib, e0 = pd.read_csv(f("lib_check.csv")), pd.read_csv(f("e0d.csv"))

def sci(x):
    if x == 0: return "0"
    m, e = f"{x:.1e}".split("e")
    return r"$%s{\times}10^{%d}$" % (m, int(e))

rows = []
for d in fs.DATASETS:
    for m in fs.MODELS:
        k = f"{d}_{m}"
        lk = sci(look[k]["max_abs_diff_lookup_vs_sklearn"]) if "max_abs_diff_lookup_vs_sklearn" in look[k] else "---"
        tr = sci(trees[d][m]["rel_to_scale"]) if m in trees[d] else "---"
        if m in trees[d]: assert abs(trees[d][m]["rel_to_scale"] - nums[f"validity.treeshap.{d}.{m}.rel_to_scale"]["value"]) < 1e-15
        l = lib[(lib.dataset == d) & (lib.model == m)]
        e = e0[(e0.dataset == d) & (e0.model == m)]
        rows.append([f"{fs.DATASET_LABEL[d].split(' ')[0]} {fs.MODEL_LABEL[m]}", lk, tr, f"{int(l['pass'].sum())}/{len(l)}",
                     f"{e.z.abs().max():.1f}", sci(e.identity_max_abs_diff.max())])
assert abs(e0.z.abs().max() - nums["validity.e0d.max_abs_z"]["value"]) < 1e-9 and len(e0) == nums["validity.e0d.rows"]["value"]
assert abs(e0.identity_max_abs_diff.max() - nums["validity.e0d.identity_max_abs_diff"]["value"]) < 1e-18
cf = max(v for k, v in val.items() if k.startswith("exact_vs_analytic_"))
assert abs(cf - nums["validity.tables_vs_closed_form_max_abs_diff"]["value"]) < 1e-18
o = os.path.join(out, "tab_A5_validity_cells.tex")
open(o, "w").write(tex.tabular(["", "lookup vs sklearn", "tree-SHAP rel.\\ diff.", "library check", "E0(d) max $|z|$", "E0(d) identity"], rows, "lrrrrr", colsep=3.5, size=r"\footnotesize"))
manifest.record(o, "scripts/table_validity.py", [f(n) for n in ["validity_lookup.json", "validity_trees.json", "lib_check.csv", "e0d.csv", "validity.json", "numbers.json"]])

B = val["synth_budgets"]
rows = []
for g, gl in [("additive", "additive game"), ("interact", "interaction game")]:
    for e, el in [("ks", "KS"), ("ks_cl", "KS-CL"), ("perm", "perm")]:
        r = [f"{gl}, {el}"]
        for i in range(3):
            rl2 = val[f"synth_{g}_{e}_mean_relL2"][i]
            cv = val.get(f"synth_{g}_{e}_coverage95")
            c = "---" if cv is None else f"{cv[i]:.2f}" + ("$^{*}$" if val[f"synth_{g}_{e}_bias_over_sd_max"][i] > 1e100 else "")
            r += [sci(rl2) if rl2 < 1e-3 else f"{rl2:.3f}", c]
        rows.append(r)
    if g == "additive": rows.append(None)
o = os.path.join(out, "tab_A5_validity_synth.tex")
open(o, "w").write(tex.tabular([""] + ["rel.\\ $L_2$", "cover."] * 3, rows, "lrrrrrr", groups=[(f"$m={b}$", 1 + 2 * i, 2 + 2 * i) for i, b in enumerate(B)], colsep=4, size=r"\footnotesize"))
manifest.record(o, "scripts/table_validity.py", [f("validity.json")])
print("wrote", out)
