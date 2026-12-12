"""E0: seconds per explainer run from the pilot cells (results/pilot/*.json) -> results/pilot/pilot_cost.csv.
Run from the repo root after `bash src/pilot.sh`."""
import glob, json, os, pandas as pd
M_BG = 100
rows = []
for f in sorted(glob.glob("results/pilot/*.json")):
    m = json.load(open(f))
    for key, a in m["arms"].items():
        arm, s = key.split("__")
        rows.append(dict(ds=m["dataset"], model=m["model"], d=m["d"], arm=arm, s=int(s), sec_run=a["sec_per_run"],
                         coal=a["coalitions_per_run"], acc=m["acc"], auc=m["auc"],
                         us_per_row=a["sec_per_run"] / (a["coalitions_per_run"] * M_BG) * 1e6))
out = os.environ.get("PILOT_OUT", "results/pilot/pilot_cost.csv")
pd.DataFrame(rows).to_csv(out, index=False)
print(len(rows), "rows ->", out)
