"""Sum of in-process seconds per task kind (wall seconds under a contended host, not CPU-normalised) -> results/tables/compute.csv"""
import glob, pickle, pandas as pd, sys
rows = []
for d in ["raw", "raw_m8"]:
    for f in glob.glob(f"/work/results/{d}/*.pkl"):
        x = pickle.load(open(f, "rb")); key, kind, n, m, R = x["task"]
        rows.append(dict(dir=d, world=key.split("_")[0] if key.startswith("synth") else key, kind=kind, secs=x["secs"], reps=len(x["recs"])))
df = pd.DataFrame(rows).groupby(["dir", "world", "kind"]).agg(tasks=("secs", "size"), reps=("reps", "sum"), hours=("secs", lambda s: s.sum() / 3600)).reset_index()
df.to_csv("/work/results/tables/compute.csv", index=False); print(df.round(2).to_string()); print("total task-hours", df.hours.sum())
