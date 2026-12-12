"""Measured compute: sum of per-task wall seconds (single thread each) over the raw run files -> results/runtime.csv.
    python3 runtime.py <runs_dir> <out_csv>"""
import os, sys, glob, json, numpy as np, pandas as pd
rows = []
for f in sorted(glob.glob(f"{sys.argv[1]}/*.npz")):
    z = np.load(f); t = json.loads(str(z["task"]))
    rows.append(dict(dataset=t["ds"], model=t["model"], explainer=t["expl"], m=t["m"], space=t.get("space", "prob"), i0=t["i0"], i1=t["i1"], k0=t["k0"], k1=t["k1"],
                     n_instances=len(z["inst"]), n_runs=len(z["runs"]), model_rows=int(z["rows"]), wall_s=float(z["wall"])))
df = pd.DataFrame(rows); df.to_csv(sys.argv[2], index=False)
print(len(df), "tasks;", round(df.wall_s.sum() / 3600, 2), "CPU-h;", f"{df.model_rows.sum():.3e}", "model rows")
print(df.groupby(["explainer"]).wall_s.sum().div(3600).round(2).to_string())
