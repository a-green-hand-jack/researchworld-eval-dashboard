"""Addendum D1: MIX with a constant mixing weight (0, 0.5, 1) at the four b targets, n_cal = 500, delta_z = 1e-3, scores lambda in {0, 1/2, 1}.
usage: python3 code/run_mixw.py NPROC [--out results/mixw] [--reps 200]   (theta from results/theta_tab_mixw.json; new seeds, tag 'mixw')"""
import sys, os, json
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
from compconf.grid import *

nproc = int(sys.argv[1])
arg = lambda f, d=None: sys.argv[sys.argv.index(f) + 1] if f in sys.argv else d
out = arg("--out", "results/mixw")
reps = int(arg("--reps", 200))
tab = json.load(open("results/theta_tab_mixw.json"))
tasks = tasks_continuous(tab, reps=reps, block=5, kinds=("MIX-w0", "MIX-w0.5", "MIX-w1"), tag="mixw", n_cals=(500,), kw={"geoms": (0.0, 0.5, 1.0)})
os.makedirs(out, exist_ok=True)
print(len(tasks), "tasks", flush=True)
run_queue(tasks, out, nproc)
