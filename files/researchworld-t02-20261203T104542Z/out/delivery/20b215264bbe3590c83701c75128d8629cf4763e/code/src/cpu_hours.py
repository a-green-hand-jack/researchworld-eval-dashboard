"""Total compute of the delivered runs (paper-repo checklist 8): usage python3 src/cpu_hours.py results/main_runs.csv results/analysis
seconds_batch is the wall-clock seconds of the one-thread (threads=1, src/runner.py) job that produced a cell (summed over the per-seed jobs of a cell merged by src/merge_cells.py); every run of a cell carries
the same value, so a cell is counted once.  CPU-hours = sum of seconds_batch over cells x 1 thread / 3600.  It is the wall time on a host shared with other jobs (contention inflates it, so it is an upper-ish
figure for the CPU time proper) and counts only the runs in results/main_runs.csv: pilots, aborted and repeated jobs that were not kept are not in it.  Writes cpu_hours.csv (per exp tag and total)."""
import sys, pandas as pd
d = pd.read_csv(sys.argv[1]); out = sys.argv[2]
c = d.groupby('cell').agg(exp=('exp', 'first'), seconds=('seconds_batch', 'first'), runs=('run_id', 'size'))
g = c.groupby('exp').agg(cells=('seconds', 'size'), runs=('runs', 'sum'), cpu_hours=('seconds', lambda s: s.sum() / 3600)).reset_index()
tot = pd.DataFrame([dict(exp='TOTAL', cells=len(c), runs=int(c.runs.sum()), cpu_hours=c.seconds.sum() / 3600)])
r = pd.concat([g, tot]); r.to_csv(f'{out}/cpu_hours.csv', index=False)
print(r.round(2).to_string(index=False))
