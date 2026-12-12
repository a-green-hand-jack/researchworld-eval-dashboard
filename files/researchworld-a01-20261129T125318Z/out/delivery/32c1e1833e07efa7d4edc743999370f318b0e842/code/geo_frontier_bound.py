"""Certified lower bound on the geometric-mean frontier C(k) (least points with at most k tasks raised), to size the gap of the
heuristic upper bound `invest_ext.depth_atmost_k` (grid MILP + water-filling + swap search) reported in results/frontier_*_geo.csv.
Relaxation: gain_j(d) = log(a_j + d) - log(a_j), a_j = x_tj + EPS_GEO, is concave, so it lies below each of its tangents;
the MILP  min sum d_j  s.t. d_j <= u_j z_j, h_j <= tangent_i(d_j) for all tangent points i, sum h_j >= need, sum z_j <= k
is a relaxation of the exact problem (its optimum is a lower bound; 300 tangent points per task, geometric spacing).
   python code/geo_frontier_bound.py <out.csv>"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix
import invest as I, datasets

def lower_bound(X, t, cap, k, ntan=300, tlimit=120):
    x = X[t]; c = I.caps(X, t, cap); m = len(x); tau = I._threshold(X, t, ("pmean", 0))
    a = x + I.EPS_GEO; u = c - x
    need = m * np.log(tau + 1e-11) - np.log(a).sum()
    J = [j for j in range(m) if u[j] > 1e-12]; q = len(J)
    # variables: d (q), h (q), z (q)
    nv = 3 * q; rows = []; lo = []; hi = []
    A = lil_matrix((q * ntan + q + 2, nv)); r = 0
    for i, j in enumerate(J):
        d0s = np.concatenate([[0.0], np.geomspace(1e-4, u[j], ntan - 1)])
        for d0 in d0s:   # h_i <= log(a+d0) - log(a) + (d - d0)/(a+d0)
            A[r, q + i] = 1; A[r, i] = -1 / (a[j] + d0); lo.append(-np.inf); hi.append(np.log(a[j] + d0) - np.log(a[j]) - d0 / (a[j] + d0)); r += 1
    for i, j in enumerate(J):     # d <= u z
        A[r, i] = 1; A[r, 2 * q + i] = -u[j]; lo.append(-np.inf); hi.append(0); r += 1
    A[r, q:2 * q] = 1; lo.append(need); hi.append(np.inf); r += 1
    A[r, 2 * q:] = 1; lo.append(-np.inf); hi.append(k); r += 1
    cost = np.concatenate([np.ones(q), np.zeros(2 * q)])
    ub = np.concatenate([u[J], np.full(q, np.inf), np.ones(q)])
    integ = np.concatenate([np.zeros(2 * q), np.ones(q)])
    res = milp(cost, constraints=LinearConstraint(A.tocsr()[:r], lo, hi), integrality=integ, bounds=Bounds(np.zeros(nv), ub),
               options={"time_limit": tlimit, "mip_rel_gap": 1e-7})
    if res.status == 2: return np.inf, "infeasible"
    return float(getattr(res, "mip_dual_bound", res.fun)), ("optimal" if res.status == 0 else "limit")

if __name__ == "__main__":
    out = sys.argv[1]; rows = []
    for ds, N, clean in [("helm57", 79, False), ("ollfine", 100, True)]:
        df = datasets.load(ds, None, clean=clean).iloc[:N]; X = df.values   # as run_frontier.py: the first N rows by mean score
        F = pd.read_csv(f"results/frontier_{ds}_geo.csv")
        F = F[(F.status == "ok") & (~F.plateau.astype(bool)) & (F.k > 0)]
        for _, r in F.iterrows():
            t = int(r.rank_mean) - 1; assert df.index[t] == r.target
            cap = eval(r.cap); lb, st = lower_bound(X, t, cap, int(r.k))
            rows.append(dict(dataset=ds, target=r.target, cap=r.cap, k=int(r.k), upper=r.depth, lower=lb, solver_status=st,
                             rel_gap=(r.depth - lb) / r.depth if r.depth > 0 else 0.0)); print(rows[-1], flush=True)
            pd.DataFrame(rows).to_csv(out, index=False)
