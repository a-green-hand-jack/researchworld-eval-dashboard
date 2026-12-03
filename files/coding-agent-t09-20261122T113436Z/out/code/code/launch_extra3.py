"""Extra E6 baseline for ego-Facebook: the worlds of edgeq_egofb_q* with the TRUE graph (q_e = 0); same seeds / baseline draws. Output: results/raw_extra."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gate import runner, experiments as X
runner.OUT = os.path.join(runner.ROOT, "results", "raw_extra")
jobs = [X.job(f"extra_edgeq0_egofb_s{s}", dict(kind="egofb"), X.REAL, [X.B5, X.C5], 300, 600 + s, cost=1.0, edge_q=0.0, gbm=False) for s in (0, 1)]
print(len(jobs), "jobs; code revision", runner.code_revision(), flush=True)
t = time.time(); runner.run_all(jobs, procs=2); print("ALL DONE", time.time() - t, flush=True)
