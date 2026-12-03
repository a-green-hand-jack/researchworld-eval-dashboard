"""results/tables/runtimes.csv: per grid, rows, targets, wall seconds of the solver rows (`seconds`, summed; includes time spent waiting for a CPU when
jobs share a host) and, for runs made after the runner recorded it, process CPU seconds (`cpu_seconds`: user+system time of the solver call, all threads).
The main grids were run with up to 17 jobs on 2 CPUs, so their wall seconds overstate CPU time; REPRODUCE.md section 6 gives the CPU-time calibration."""
import glob, os, re, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT

rows = []
for f in sorted(glob.glob(f"{ROOT}/results/raw/*.parquet")):
    d = pd.read_parquet(f)
    if "seconds" not in d:
        continue
    name = os.path.basename(f)[:-8]
    ordinal = d.rule.isin(["borda", "copeland"])
    cpu = d.cpu_seconds.sum() if "cpu_seconds" in d else float("nan")
    rows.append(dict(file=name, rows=len(d), targets=d.target.nunique(), wall_seconds=d.seconds.sum(), cpu_seconds=cpu,
                     cpu_seconds_ordinal_rules=d.seconds[ordinal].sum(), max_row_seconds=d.seconds.max()))
t = pd.DataFrame(rows)
t["group"] = t.file.str.replace(r"_s\d+$", "", regex=True)
g = t.groupby("group").agg(files=("file", "count"), rows=("rows", "sum"), targets=("targets", "sum"), wall_seconds=("wall_seconds", "sum"), cpu_seconds=("cpu_seconds", lambda x: x.sum(min_count=1)),
                           cpu_seconds_ordinal_rules=("cpu_seconds_ordinal_rules", "sum"), max_row_seconds=("max_row_seconds", "max")).reset_index()
g.loc[len(g)] = ["TOTAL", g.files.sum(), g.rows.sum(), g.targets.sum(), g.wall_seconds.sum(), g.cpu_seconds.sum(min_count=1), g.cpu_seconds_ordinal_rules.sum(), g.max_row_seconds.max()]
g["wall_hours"] = g.wall_seconds / 3600; g["cpu_hours"] = g.cpu_seconds / 3600
g.to_csv(f"{ROOT}/results/tables/runtimes.csv", index=False)
print(g.round(2).to_string())
