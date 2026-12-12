"""C5: the exact worst-case bias of the realised fraction-map OLS GATE estimate over exposure-responses with |h''| <= B.

Regenerates the replicates of run_diag.py (same seeds; err_frac is checked against results/diag_GRAPH.csv) and, per replicate,
computes the kernel K(t) of the estimator on noise-free expected outcomes. The estimator is linear in the outcomes, est = sum_i w_i y_i,
w_i = c'(X'X)^-1 x_i, X = [1, T, F], c = (0, 1, 1). With h(F) = h'(0) F + int_0^1 (F - t)_+ h''(t) dt (Taylor, integral remainder) and
w'T = w'F = 1, w'1 = 0, the bias on outcomes tau T + h(F) is  int_0^1 h''(t) K(t) dt,  K(t) = sum_i w_i (F_i - t)_+ - (1 - t),
so the worst case over |h''| <= B is B int_0^1 |K(t)| dt (column `intK`; the bound is B x intK). Sign-constrained classes: over 0 <= h'' <= B the bias lies in [-B intKm, B intKp] (intKp = int K+, intKm = int K-), so |bias| <= B max(intKp, intKm); likewise for -B <= h'' <= 0.
Also writes the realised noise-free bias `bias_free` = w'(a + tau T + h(F)) - GATE (includes any degree-dependent baseline a_i).

python experiments/run_diag_bound.py GRAPH -> results/diagbound_GRAPH.csv
"""
import argparse
import sys
import warnings

sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
from experiments.common import *  # noqa
from experiments.run_diag import MECHS
from gatelib import features as ft, multi

TGRID = np.linspace(0.0, 1.0, 201)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("graph")
    ap.add_argument("--R", type=int, default=100)
    ap.add_argument("--n", type=int, default=2000)
    a = ap.parse_args()
    ref = pd.read_csv(os.path.join(RES, f"diag_{a.graph}.csv"))
    out = []
    maxdiff = 0.0
    for deg in (5, 20, 80):
        A = graphs.make(a.graph, n=a.n, mean_deg=deg, seed=1)
        for mn in MECHS:
            for bd in (0.0, 0.5):
                for p in (0.5, 0.25):
                    m = mech.get(mn, beta_deg=bd)
                    cell = sim.Cell(A, m, sigma=1.0, seed=seed_of("diag", a.graph, deg, "a"))
                    e = cell.expo
                    rng = np.random.default_rng(seed_of("diag", a.graph, deg, mn, bd, p))
                    T, F, Z, F2, y, d, ld = multi.observations(e, cell, "bernoulli", a.R, rng, p, None)
                    cols = ft.design_matrix("frac", T, F, Z, F2, d, p, e.dbar, ld)
                    X = np.stack([np.ones_like(y)] + [np.broadcast_to(q, y.shape) for q in cols], axis=2)   # n x R x 3
                    c = ft.contrast("frac", e.d, p, e.dbar, e.ld)                                        # (1, 1)
                    cc = np.concatenate([[0.0], c])
                    XtXi = np.linalg.inv(np.einsum("mrk,mrl->rkl", X, X))
                    W = np.einsum("k,rkl,mrl->mr", cc, XtXi, X)                                          # w_i per replicate (n x R)
                    est = (W * y).sum(0)
                    sel = ref[(ref.dbar == e.dbar) & (ref.mech == mn) & (ref.beta_deg == bd) & (ref.p == p)].sort_values("rep")
                    maxdiff = max(maxdiff, float(np.abs(est - cell.gate - sel.err_frac.values).max()))
                    mu = cell.mech.signal(cell.a[:, None], T, F, Z, F2, e.d[:, None], e.dbar)
                    bias_free = (W * mu).sum(0) - cell.gate
                    K = np.empty((len(TGRID), a.R))
                    for j, t in enumerate(TGRID):
                        K[j] = (W * np.maximum(F - t, 0.0)).sum(0) - (1 - t)
                    intK = np.trapezoid(np.abs(K), TGRID, axis=0)
                    intKp = np.trapezoid(np.maximum(K, 0.0), TGRID, axis=0)    # worst case over 0 <= h'' <= B is B x intKp (upward) or B x intKm (downward)
                    intKm = np.trapezoid(np.maximum(-K, 0.0), TGRID, axis=0)
                    # kernel check on in-class cells (one common h, constant baseline): bias = int h'' K dt
                    hpp = np.gradient(np.gradient(m.h(TGRID, TGRID * 10.0, TGRID, 0 * TGRID, 10.0, 10.0), TGRID), TGRID) if m.shape not in ("count", "interact", "twohop") else 0 * TGRID
                    bias_kernel = np.trapezoid(K * hpp[:, None], TGRID, axis=0)
                    for r in range(a.R):
                        out.append(dict(graph=a.graph, dbar=e.dbar, mech=mn, beta_deg=bd, p=p, rep=r, B=mech.curvature_bound(mn),
                                        intK=intK[r], intKp=intKp[r], intKm=intKm[r], bias_free=bias_free[r], bias_kernel=bias_kernel[r]))
        print(a.graph, deg, len(out), "max |err_frac regenerated - stored|", maxdiff, flush=True)
    pd.DataFrame(out).to_csv(os.path.join(RES, f"diagbound_{a.graph}.csv"), index=False)
