"""Write results/compute.csv from the local-compute job log: job, note, wall seconds (`ran`), cpu_hours = host-counted CPU seconds (`spend`) / 3600. Usage: ht-resource status local-compute | compute.py OUT.csv  (existing rows are kept, new jobs appended)"""
import sys, json, os, pandas as pd
d = json.load(sys.stdin); out = sys.argv[1]
rows = []
for j in d.get("ended", []) + d.get("tracked", []):
    if j.get("role") not in (None, "experiment-repo") or j.get("ran") is None: continue
    rows.append(dict(job=j["ref"], note=j["note"], state=j["state"], wall_s=round(j["ran"]), cpu_hours=round(j["spend"] / 3600, 2) if j.get("spend") is not None else None))
new = pd.DataFrame(rows)
# the status log lists only the most recent ended jobs; the host's running total of CPU seconds over all this role's jobs is authoritative
tot = d.get("used", {}).get("spend")
if tot is not None: new = pd.concat([new, pd.DataFrame([dict(job="TOTAL_all_jobs_so_far", note="AUTHORITATIVE TOTAL in CPU-HOURS (host-counted CPU seconds over all jobs of this role / 3600; includes jobs no longer in the status log). Do not add to the per-job rows: they are a subset", state="total", wall_s=None, cpu_hours=round(tot / 3600, 1))])])
if os.path.exists(out): new = pd.concat([pd.read_csv(out), new]).drop_duplicates("job", keep="last")
new.sort_values("note").to_csv(out, index=False); print("compute", len(new), "rows; per-job cpu-hours listed", round(new[new.state != "total"].cpu_hours.sum(), 1), "; total row", new[new.state == "total"].cpu_hours.tolist())
