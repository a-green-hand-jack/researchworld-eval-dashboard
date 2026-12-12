"""Addendum D2: region baselines (ellipsoid, per-coordinate boxes, per-coordinate CQR) next to the raw lambda balls on the K = 3 continuous grid,
n_cal = 500, SAME seeds as the main run (tag 'main': same data), 200 replications.
usage: python3 code/run_k3_baselines.py NPROC [--out results/k3_baselines] [--reps 200]"""
import sys, os, json
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
from compconf.grid import *

nproc = int(sys.argv[1])
arg = lambda f, d=None: sys.argv[sys.argv.index(f) + 1] if f in sys.argv else d
out = arg("--out", "results/k3_baselines")
reps = int(arg("--reps", 200))
tab = json.load(open("results/theta_tab.json"))
tasks = [dict(t, kind="baselines", id=t["id"].replace("main-", "bl-", 1)) for t in tasks_continuous(tab, reps=reps, block=5, tag="main", n_cals=(500,))]
os.makedirs(out, exist_ok=True)
print(len(tasks), "tasks", flush=True)
run_queue(tasks, out, nproc)
