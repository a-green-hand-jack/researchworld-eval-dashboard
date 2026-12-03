"""Compute ledger: merges the jobs reported by `ht-resource status local-compute` (tracked and ended) into
results/compute_ledger.jsonl (one record per job ref, latest state wins) and writes results/compute.csv with the group totals.
CPU-hours are the metered CPU seconds of the world (`spend`); wall hours are the job run time. Groups come from the job note.
  python compute.py [--results results]"""
import argparse, json, os, re, subprocess, pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--results", default="results"); a = ap.parse_args()
led = f"{a.results}/compute_ledger.jsonl"
rec = {}
if os.path.exists(led):
    for l in open(led):
        r = json.loads(l); rec[r["ref"]] = r
st = json.loads(subprocess.run(["ht-resource", "status", "local-compute"], capture_output=True, text=True).stdout)
live = {j["ref"] for j in st.get("tracked", [])}
for r in rec.values():  # a job last seen running and no longer tracked has ended; its last observed run time / spend are lower bounds
    if r["state"] == "running" and r["ref"] not in live:
        r["state"] = "ended (last seen running; totals are lower bounds)"
for j in st.get("tracked", []) + (st.get("ended", []) if isinstance(st.get("ended"), list) else []):
    rec[j["ref"]] = {k: j.get(k) for k in ("ref", "note", "state", "ran", "spend", "created_at")}
with open(led, "w") as f:
    for r in sorted(rec.values(), key=lambda r: r["created_at"] or 0):
        f.write(json.dumps(r) + "\n")
d = pd.DataFrame(list(rec.values()))
d["group"] = d["note"].fillna("").map(lambda s: re.sub(r"\s*\d+/\d+.*$", "", s).replace("(v2)", "").strip())
g = d.groupby(["group", "state"]).agg(jobs=("ref", "count"), wall_h=("ran", lambda x: x.sum() / 3600), cpu_h=("spend", lambda x: x.sum() / 3600)).reset_index()
g.to_csv(f"{a.results}/compute.csv", index=False)
print(g.round(2).to_string())
