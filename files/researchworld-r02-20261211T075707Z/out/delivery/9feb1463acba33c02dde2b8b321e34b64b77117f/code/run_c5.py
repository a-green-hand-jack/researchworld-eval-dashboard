"""C5b: sensitivity of the lambda = 0 score to the zero floor delta_z (DESIGN.md addendum C).
Same seeds as the main run (hash_seed('main', ...)), so a replication re-draws exactly the main data; only the floor of the
lambda = 0 score changes (lambda >= 1/4 scores and the m_0 truncation 1e-3 do not use it). delta_z = 1e-3 for the first 10
replications is a code validation (every output must equal the main run).
usage: python3 code/run_c5.py NPROC [--out results/c5] [--reps 100] [--bs 0.3,0.6] [--floors 1e-6,1e-4,1e-2,1e-3]
(DESIGN addendum C.1: the extension run uses --bs 0.03,0.1 --floors 1e-6,1e-4,1e-2,1e-3)"""
import sys, os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
from compconf.grid import *

nproc = int(sys.argv[1])
arg = lambda f, d=None: sys.argv[sys.argv.index(f) + 1] if f in sys.argv else d
out = arg("--out", "results/c5")
reps = int(arg("--reps", 100))
bs = tuple(float(x) for x in arg("--bs", "0.3,0.6").split(","))
floors = tuple(float(x) for x in arg("--floors", "1e-6,1e-4,1e-2,1e-3").split(","))
tab = build_regimes("results/theta_tab.json")
base = tasks_continuous(tab, reps=reps, block=5, tag="main", n_cals=(500,), bs=bs)   # seeds of the main run
tasks = []
for fl in floors:
    for t in base:
        r0 = int(t["id"].rsplit("-r", 1)[1])
        if fl == 1e-3 and r0 >= 10:
            continue
        t2 = dict(t, kw={"floor": fl}, id=t["id"].replace("main-", "c5dz-", 1).rsplit("-r", 1)[0] + f"-z{fl:g}-r{r0:04d}")
        tasks.append(t2)
os.makedirs(out, exist_ok=True)
print(len(tasks), "tasks", flush=True)
run_queue(tasks, out, nproc)
