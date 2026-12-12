"""E9: alignment of the baseline's community effect with the design clusters (coarse = uncapped Louvain, random = random groups). Output: results/raw_align."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gate import runner, experiments as X
runner.OUT = os.path.join(runner.ROOT, "results", "raw_align")
jobs = X.block("align", R=300)
print(len(jobs), "jobs; code revision", runner.code_revision(), flush=True)
t = time.time(); runner.run_all(jobs, procs=4); print("ALL DONE", time.time() - t, flush=True)
