"""C6: no-conformal logistic-normal region vs conformal regions (DESIGN.md addendum C).
Part 'main': the 16 K = 3 regimes (4 generators x b), n_cal = 500, SAME seeds as the main run, 200 replications.
Part 'dial': LN-het at b_target = 0.3 (theta held at its tuned value), gamma in {0, 0.4, 0.8, 1.2, 1.6}, n_cal = 500, new seeds.
usage: python3 code/run_c6.py NPROC [--out results/c6] [--reps 200]"""
import sys, os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
from compconf.grid import *

nproc = int(sys.argv[1])
arg = lambda f, d=None: sys.argv[sys.argv.index(f) + 1] if f in sys.argv else d
out = arg("--out", "results/c6")
reps = int(arg("--reps", 200))
tab = build_regimes("results/theta_tab.json")
tasks = []
for t in tasks_continuous(tab, reps=reps, block=20, tag="main", n_cals=(500,)):    # seeds of the main run
    tasks.append(dict(t, kind="c6", id=t["id"].replace("main-", "c6main-", 1)))
th, b = tab["LN-het|0.3|K3"]
for gam in (0.0, 0.4, 0.8, 1.2, 1.6):
    reg = dict(kind="LN-het", theta=th, b=b, K=3, d=3, gamma=gam, name=f"LN-het|g{gam}")
    for r0 in range(0, reps, 20):
        tasks.append(dict(id=f"c6dial-LN-het-g{gam}-n500-r{r0:04d}", kind="c6", regime=reg, n_cal=500,
                          seeds=[hash_seed("c6dial", gam, r) for r in range(r0, min(r0 + 20, reps))]))
os.makedirs(out, exist_ok=True)
print(len(tasks), "tasks", flush=True)
run_queue(tasks, out, nproc)
