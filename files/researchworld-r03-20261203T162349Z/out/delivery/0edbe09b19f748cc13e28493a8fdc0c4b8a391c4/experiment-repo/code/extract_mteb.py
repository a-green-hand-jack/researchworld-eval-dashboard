"""Extract a long table (model, revision, task, split, subset, main_score) from the pinned MTEB results checkout."""
import json, sys, os, glob
import pandas as pd
root, out = sys.argv[1], sys.argv[2]
rows = []
for f in glob.glob(os.path.join(root, "results", "*", "*", "*.json")):
    parts = f.split(os.sep)
    model, rev, task = parts[-3], parts[-2], parts[-1][:-5]
    if task == "model_meta":
        continue
    try:
        d = json.load(open(f))
    except Exception:
        continue
    sc = d.get("scores")
    if not isinstance(sc, dict):
        continue
    for split, lst in sc.items():
        for e in lst:
            ms = e.get("main_score")
            if ms is None:
                continue
            rows.append((model, rev, d.get("task_name", task), split, e.get("hf_subset", "default"),
                         float(ms), d.get("mteb_version")))
df = pd.DataFrame(rows, columns=["model", "revision", "task", "split", "subset", "main_score", "mteb_version"])
df.to_parquet(out)
print(df.shape, df.model.nunique(), df.task.nunique())
