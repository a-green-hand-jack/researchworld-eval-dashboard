"""R10 (post hoc, idea-repo#10): per-task price of the mean, z-mean, median and min rules on HELM-MMLU subsets under the exact solvers, many more draws than the A' curves, own incumbent.
usage: run_r10.py SCHEME OUT.csv [draws=300] [shard n_shards]
SCHEME: A  random subsets without replacement, m on a fine odd grid (seeds [20260101, m, d] = the draws of run_curves.py for m in 5,9,15,25,41,57)
        B  subsets drawn WITH replacement from the 57 tasks (finite-population control), m up to 121
        P  parity: every m = 5..13 without replacement (the even-m solver is exact for m <= 12)
Targets as in run_curves.py (ranks 2,3,4,5,6,8,11,16,21,31 of the subset mean); price = cost in sigma units (sum of delta_j / sigma_j) at caps inf, 1, 2, 4 sigma per task."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from lbprice import solvers as SV, rules as R
from lbprice.e2 import BIG
scheme, out = sys.argv[1:3]
draws = int(sys.argv[3]) if len(sys.argv) > 3 else 300
shard, ns = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 else (0, 1)
S0 = pd.read_csv("data_proc/helm_mmlu_em.csv", index_col=0).values * 100.0
POOL = S0.shape[1]; SEED = {"A": 20260101, "B": 20260102, "P": 20260103}[scheme]
MS = {"A": (5, 7, 9, 11, 13, 15, 19, 25, 29, 33, 37, 41, 45, 49, 53), "B": (5, 9, 15, 25, 41, 57, 81, 121), "P": tuple(range(5, 14))}[scheme]
CAPS = (None, 1.0, 2.0, 4.0); RULES = ("mean", "zmean", "median", "min")


def median_cont(S, t, sig, cap):
    """Counterfactual median with a CONTINUOUS required count m/2 (instead of ceil(m/2)): the cost of lifting the smallest shortfalls (in sigma units) until a count of m/2 - a tasks is reached, the last task fractionally.
    Only the discreteness of the required count differs from the exact median (same incumbent level V, same caps, same shortfalls)."""
    m = S.shape[1]; riv = np.delete(np.arange(S.shape[0]), t)
    V = R.scores(S, "median")[riv].max() + SV.EPS_AGG; s = S[t]
    a = int((s >= V - 1e-12).sum()); need = m / 2.0 - a
    if need <= 0: return 0.0, True
    d = V - s; caps = np.minimum(BIG if cap is None else cap * sig, 100.0 - s)
    cand = np.where((s < V - 1e-12) & (d <= caps + 1e-12))[0]
    c = np.sort(d[cand] / sig[cand])
    if len(c) < need: return np.nan, False
    k = int(np.floor(need)); frac = need - k
    return float(c[:k].sum() + (frac * c[k] if frac > 1e-12 else 0.0)), True


jobs = [(m, d) for m in MS for d in range(draws)]
if scheme == "A": jobs += [(57, 0)]
rows = []; t0 = time.time()
for k, (m, d) in enumerate(jobs):
    if k % ns != shard: continue
    rng = np.random.default_rng([SEED, m, d])
    cols = np.sort(rng.choice(POOL, m, replace=(scheme == "B"))) if m < POOL or scheme == "B" else np.arange(POOL)
    S = S0[:, cols]; sig = S.std(axis=0); A = S.mean(axis=1); order = np.argsort(-A, kind="stable"); targets = order[[1, 2, 3, 4, 5, 7, 10, 15, 20, 30]]
    for t in targets:
        for rule in RULES:
            for cap in CAPS:
                p = SV.price(rule, S, t, BIG if cap is None else cap * sig, objective="depth", ceil=100.0, kappa=1.0 / sig, gamma=1, rivals=None, time_limit=20.0, sigma=sig, w=None)
                rows.append(dict(scheme=scheme, m=m, draw=d, target=int(t), rule=rule, cap="inf" if cap is None else cap, cost=p["cost"] if p["feasible"] else np.nan, feasible=bool(p["feasible"])))
            for cap in CAPS:
                c, f = median_cont(S, t, sig, cap)
                rows.append(dict(scheme=scheme, m=m, draw=d, target=int(t), rule="median_cont", cap="inf" if cap is None else cap, cost=c if f else np.nan, feasible=bool(f)))
    if k % 25 == 0:
        print(scheme, m, d, len(rows), round(time.time() - t0), flush=True)
pd.DataFrame(rows).to_csv(out, index=False)
print("done", len(rows), round(time.time() - t0))
