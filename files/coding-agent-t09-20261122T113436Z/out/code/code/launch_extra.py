"""Extra experiments E8 (dose design, oracle-form regression, high-p Bernoulli). Output: results/raw_extra. Resumable."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gate import runner, experiments as X
runner.OUT = os.path.join(runner.ROOT, "results", "raw_extra")
jobs = X.block("extra", R=300)
print(len(jobs), "jobs; code revision", runner.code_revision(), flush=True)
t = time.time(); runner.run_all(jobs, procs=4); print("ALL DONE", time.time() - t, flush=True)
