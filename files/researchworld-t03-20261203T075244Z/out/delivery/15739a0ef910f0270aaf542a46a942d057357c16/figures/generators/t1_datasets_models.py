"""T1: datasets, explained sets and model test AUC (mean over model seeds, range in parentheses omitted: min-max).
Reads results/datasets_models.csv. Usage: python t1_datasets_models.py RESULTS_DIR OUTFILE"""
import sys
import pandas as pd

res, out = sys.argv[1], sys.argv[2]
import glob, os
done = {os.path.basename(p)[6:-4] for p in glob.glob(f"{res}/cells_*.csv")}  # only datasets whose explainer runs are delivered
df = pd.read_csv(f"{res}/datasets_models.csv")
df = df[df.dataset.isin(done)]
NAMES = {"pima": "Pima", "acs_income": "ACS-Income", "acs_employment": "ACS-Employment", "german": "German", "arrhythmia": "Arrhythmia"}
MODELS = ["lr", "rf", "xgb", "mlp"]
rows = []
for ds in [d for d in NAMES if d in set(df.dataset)]:
    g = df[df.dataset == ds]
    r = g.iloc[0]
    cells = []
    for m in MODELS:
        a = g[g.model == m].test_auc
        cells.append(f"{a.mean():.3f}" + (f" ({len(a)})" if len(a) < 3 else "") if len(a) else "--")
    rows.append(f"{NAMES[ds]} & {int(r.n_total):,} & {int(r.d)} & {r.pos_rate:.2f} & {int(r.n_explained)} & {int(r.background_size)} & " + " & ".join(cells) + r" \\")
tex = "\n".join([r"\begin{tabular}{lrrrrrcccc}", r"\toprule",
                 r" & & & & \multicolumn{2}{c}{explained} & \multicolumn{4}{c}{test AUC} \\",
                 r"\cmidrule(lr){5-6}\cmidrule(lr){7-10}",
                 r"Dataset & $n$ & $d$ & pos.\ rate & $N$ & $b$ & LR & RF & XGB & MLP \\", r"\midrule", *rows, r"\bottomrule", r"\end{tabular}"]) + "\n"
open(out, "w").write(tex)
