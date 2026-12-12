"""K = 10 cells (DESIGN.md addendum B). usage: python3 code/run_k10.py NPROC [--pilot] [--out DIR] [--reps R] [--ncal 100,500] [--kinds LN-het,DIR,MIX,LN-hom]
--pilot: pilot seeds (tag 'pilotk10'), 4 replications of the cells; results never reported."""
import sys, os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
from compconf.grid import *

nproc = int(sys.argv[1])
arg = lambda f, d=None: sys.argv[sys.argv.index(f) + 1] if f in sys.argv else d
pilot = "--pilot" in sys.argv
out = arg("--out", "results/k10_pilot" if pilot else "results/k10")
reps = int(arg("--reps", 4 if pilot else 60))
ncals = tuple(int(x) for x in arg("--ncal", "100,500").split(","))
KINDS10, BS10 = tuple(arg("--kinds", "LN-het,DIR,MIX,LN-hom").split(",")), (0.1, 0.3, 0.6)
tab = build_regimes("results/theta_tab.json", K=10, kinds=KINDS10, bs=BS10)
tasks = tasks_continuous(tab, reps=reps, block=5 if not pilot else 2, K=10, n_cals=ncals, kinds=KINDS10, bs=BS10,
                         tag="pilotk10" if pilot else "k10", kw={"n_vol": 50, "n_cx": 1000})
tasks.sort(key=lambda t: (-t["n_cal"], t["id"]))
os.makedirs(out, exist_ok=True)
print(len(tasks), "tasks", flush=True)
run_queue(tasks, out, nproc)
