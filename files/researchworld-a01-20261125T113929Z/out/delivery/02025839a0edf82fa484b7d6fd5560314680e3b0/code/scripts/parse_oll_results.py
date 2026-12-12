"""Parse Open LLM Leaderboard `results` JSONs into one wide table of leaf scores (+stderr, n samples).
Usage: parse_oll_results.py <results_clone_dir> <out.parquet>
One row per result file; the later pick of the latest evaluation per model is done in src/data.py."""
import glob, json, sys, os
import numpy as np
import pandas as pd

root, out = sys.argv[1], sys.argv[2]
files = sorted(glob.glob(os.path.join(root, "*", "*", "results_*.json")))
rows = []
for f in files:
    d = json.load(open(f))
    r, ns = d["results"], d.get("n-samples", {})
    row = {"file": os.path.relpath(f, root), "model_name": d.get("model_name"), "date": d.get("date")}
    for k, v in r.items():
        if not k.startswith("leaderboard_") or k in ("leaderboard_bbh", "leaderboard_gpqa", "leaderboard_math_hard", "leaderboard_musr"):
            continue
        if k == "leaderboard_ifeval":
            ps, isr = v.get("prompt_level_strict_acc,none"), v.get("inst_level_strict_acc,none")
            row[k] = (ps + isr) / 2 if ps is not None and isr is not None else np.nan
            row[k + "__se"] = v.get("prompt_level_strict_acc_stderr,none")
        else:
            met = [m for m in v if m.endswith(",none") and "stderr" not in m]
            row[k] = v[met[0]] if met else np.nan
            se = v.get(met[0].replace(",none", "_stderr,none")) if met else None
            row[k + "__se"] = se if isinstance(se, (int, float)) else np.nan
        row[k + "__n"] = ns.get(k, {}).get("effective", np.nan)
    rows.append(row)
df = pd.DataFrame(rows)
df.to_parquet(out)
print(df.shape)
