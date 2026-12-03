"""results/tables/runtimes_reduced.csv: CPU seconds (user+system, all threads) and peak resident memory per script of one clean run of
`scripts/run_all.sh reduced`, from the log written by a wrapper around python3 (columns: user s, system s, wall s, max RSS MB, exit code, arguments).
Usage: python analysis/runtimes_reduced.py LOGFILE"""
import os, sys
import pandas as pd
from common import ROOT

log = sys.argv[1]
rows = []
for line in open(log):
    u, s, w, rss, rc, cmd = line.rstrip("\n").split("\t")
    rows.append(dict(command=cmd, cpu_seconds=float(u) + float(s), wall_seconds=float(w), max_rss_mb=int(rss), exit_code=int(rc)))
d = pd.DataFrame(rows)
d.loc[len(d)] = ["TOTAL", d.cpu_seconds.sum(), d.wall_seconds.sum(), d.max_rss_mb.max(), int(d.exit_code.abs().sum())]
d["cpu_hours"] = d.cpu_seconds / 3600
d.round(3).to_csv(f"{ROOT}/results/tables/runtimes_reduced.csv", index=False)
print(d.round(2).to_string())
