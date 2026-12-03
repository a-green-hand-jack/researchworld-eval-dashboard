"""results/RECORD_LOG.csv: for each run-record file, the group of its job and the time (UTC) of the first and the last commit that touched it.

usage (repo root, inside the study's git history; not part of the delivered reproduction):  python3 code/scripts/record_log.py
The commit times show which records existed in the repository when each amendment of the prediction file was committed (results/PREDICTION_LOG.csv).
Written files are committed after the runs ended, so a time is an upper bound on when the first record of the file was written.
"""
import csv, json, os, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
idx = json.load(open(os.path.join(ROOT, "code/specs/jobs/index.json")))
rows = []
for name, v in sorted(idx.items()):
    f = v["out"]
    t = subprocess.run(["git", "log", "--format=%cI", "--", f], capture_output=True, text=True, cwd=ROOT).stdout.split()
    if not t: continue
    n = sum(1 for _ in open(os.path.join(ROOT, f))) if os.path.exists(os.path.join(ROOT, f)) else ""
    rows.append(dict(job=name, group=v["group"], records_file=f, n_records=n, first_commit_utc=t[-1].replace("+00:00", "Z"), last_commit_utc=t[0].replace("+00:00", "Z")))
with open(os.path.join(ROOT, "results", "RECORD_LOG.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(rows), "files")
