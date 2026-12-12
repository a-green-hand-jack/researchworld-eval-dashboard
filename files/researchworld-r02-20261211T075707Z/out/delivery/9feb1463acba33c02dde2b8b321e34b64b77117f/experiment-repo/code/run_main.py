"""Main grid (DESIGN.md rev. 2): continuous grid + DM grid + tie panel through one dynamic queue.
usage: python3 run_main.py NPROC [--ncal 100,500] [--no-dm] [--no-ties] [--only-extra] [--out results/main] [--reverse]
Task ids and seeds do not depend on where a task runs, so subsets can run in separate jobs (e.g. on another host) and be merged."""
import sys, os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
from compconf.grid import *

nproc = int(sys.argv[1])
arg = lambda f, d=None: sys.argv[sys.argv.index(f) + 1] if f in sys.argv else d
ncals = tuple(int(x) for x in arg("--ncal", "100,500,2000").split(","))
out = arg("--out", "results/main")
tab = build_regimes("results/theta_tab.json")
tasks = [] if "--only-extra" in sys.argv else tasks_continuous(tab, reps=200, block=10, tag="main", n_cals=ncals)
if "--no-dm" not in sys.argv:
    tasks += tasks_dm(tab, reps=200, block=20, tag="main", n_cals=ncals if "--only-extra" not in sys.argv else (100, 500, 2000))
if "--no-ties" not in sys.argv:
    tasks += tasks_ties(reps=400, block=20)
# longest first: n_cal=2000 cells, then 500, then 100
tasks.sort(key=lambda t: (-t["n_cal"] if t["kind"] == "cont" else 0, t["id"]))
if "--reverse" in sys.argv:  # a second host works from the other end of the list
    tasks.reverse()
os.makedirs(out, exist_ok=True)
print(len(tasks), "tasks", flush=True)
run_queue(tasks, out, nproc)
