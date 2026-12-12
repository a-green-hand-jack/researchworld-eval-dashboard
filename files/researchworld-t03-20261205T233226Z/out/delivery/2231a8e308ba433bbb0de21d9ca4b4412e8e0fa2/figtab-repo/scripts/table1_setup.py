"""Table 1: what was run. Datasets and models of the headline grid (results/model_level.csv), instances and runs
scored per cell (results/setting_level.csv, estimator kernel_paired, population set; asserted to be 100 instances x 100
runs in every cell, stated in the caption), the share of the 100 population instances whose two largest |phi*| are
near-tied (gap < 1e-3 max|phi*|, `near_tied` of results/instance_level.parquet; shown as a count out of 100) and the share left unseparated by the
reference (`unseparated`: none in any cell, asserted; no column), and the measured milliseconds per evaluation of the value
function v_x (K = 50 background rows through the fitted model, one core) at the library-default budget:
`model_evals` seconds of results/timing_<dataset>.csv divided by the default budget (median of 3 on a contended host,
so an upper bound). Writes a bare booktabs tabular.
usage: table1_setup.py RESULTS_DIR OUT.tex
"""
import os, sys
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest, tex

R, out = sys.argv[1:3]
f = lambda n: os.path.join(R, n)
ml = pd.read_csv(f("model_level.csv"))
sl = pd.read_csv(f("setting_level.csv"))
sl = sl[(sl.estimator == "kernel_paired") & (sl.instance_set == "population") & (sl.estimand == "vs_reference")]
sc = sl.groupby(["dataset", "model"])[["n_instances", "n_repeats"]].agg(["min", "max"])
dflt = sl[sl.is_default].groupby("dataset").budget.first()
il = pd.read_parquet(f("instance_level.parquet"))
il = il[(il.instance_set == "population")].drop_duplicates(["dataset", "model", "instance"])
nt = il.groupby(["dataset", "model"]).near_tied.mean()
assert not il.unseparated.any()   # no instance is unseparated (stated in the caption stub), so no column

def ms_per_eval(d, m):
    t = pd.read_csv(f(f"timing_{d}.csv"))
    t = t[(t.budget == dflt[d]) & (t.component == "model_evals") & (t.model == m)]
    return 1000 * float(t.seconds_median.iloc[0]) / dflt[d]

def ms_fmt(x):
    return f"{x:.2f}" if x < 1 else f"{x:.1f}"

rows = []
for d in fs.DATASETS:
    g = ml[ml.dataset == d].set_index("model")
    for k, m in enumerate([m for m in fs.MODELS if m in g.index]):
        r = g.loc[m]; first = k == 0
        lo, hi = sc.loc[(d, m), ("n_instances", "min")], sc.loc[(d, m), ("n_instances", "max")]
        rl, rh = sc.loc[(d, m), ("n_repeats", "min")], sc.loc[(d, m), ("n_repeats", "max")]
        assert lo == hi == 100 and rl == rh == 100, (d, m, lo, hi, rl, rh)   # the caption says 100 instances x 100 runs per cell
        rows.append([
            fs.DATASET_LABEL[d].split(" ")[0] if first else "",
            str(int(r.d)) if first else "",
            (f"{int(r.n_train):,}".replace(",", r"\,") + "/" + f"{int(r.n_test):,}".replace(",", r"\,")) if first else "",
            f"{100 * r.pos_rate:.0f}" if first else "",
            fs.MODEL_LABEL[m], f"{r.test_auc:.3f}", f"{r.test_acc:.3f}",
            f"{100 * nt[(d, m)]:.0f}", ms_fmt(ms_per_eval(d, m))])
    rows.append(None)
rows = rows[:-1]
header = ["Dataset", "$d$", "train/test", "pos.\\ (\\%)", "Model", "AUC", "Acc.", "near-tied", "ms/eval"]
open(out, "w").write(tex.tabular(header, rows, "lrrrlrrrr", colsep=4.5, size=r"\footnotesize"))
manifest.record(out, "scripts/table1_setup.py", [f(n) for n in
                ["model_level.csv", "setting_level.csv", "instance_level.parquet"] + [f"timing_{d}.csv" for d in fs.DATASETS]])
print("wrote", out)
