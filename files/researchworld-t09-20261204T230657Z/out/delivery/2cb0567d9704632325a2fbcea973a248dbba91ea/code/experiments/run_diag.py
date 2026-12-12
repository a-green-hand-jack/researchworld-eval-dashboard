"""C5: diagnostic operating characteristics. One row per replicate experiment (assignment + outcome) with
data-computable diagnostics and the realised error of the Chin fraction-OLS GATE estimate.

python experiments/run_diag.py GRAPH [--R 100] -> results/diag_GRAPH.csv
Graphs ER/BA/SBM/WS at n=2000, mean degree {5,20,80}; mechanisms linear, sat, convex, thresh75, interact, count
with beta_deg in {0, 0.5}; Bernoulli(0.5) and p=0.25; sigma=1.
"""
import argparse
import sys
import warnings

sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
from experiments.common import *  # noqa
from gatelib import features as ft, multi

MECHS = ["linear", "sat", "convex", "thresh75", "interact", "count"]
MAPS = ("frac", "frac_quad", "count_dm", "both", "count", "frac_deg")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("graph")
    ap.add_argument("--R", type=int, default=100)
    ap.add_argument("--n", type=int, default=2000)
    a = ap.parse_args()
    out = []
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
                    ests, ses, levs = {}, {}, {}
                    for fm in MAPS:
                        cols = ft.design_matrix(fm, T, F, Z, F2, d, p, e.dbar, ld)
                        Bc = ft.ols_batch(cols, y)
                        c = ft.contrast(fm, e.d, p, e.dbar, e.ld)
                        ests[fm] = Bc[:, 1:] @ c
                        X = np.stack([np.ones_like(y)] + [np.broadcast_to(q, y.shape) for q in cols], axis=2)
                        res = y - np.einsum("mrk,rk->mr", X, Bc)
                        XtXi = np.linalg.inv(np.einsum("mrk,mrl->rkl", X, X))
                        meat = np.einsum("mrk,mrl,mr->rkl", X, X, res ** 2)
                        cc = np.concatenate([[0.0], c])
                        ses[fm] = np.sqrt(np.einsum("k,rkl,rlj,rjq,q->r", cc, XtXi, meat, XtXi, cc))   # HC0 SE
                        levs[fm] = np.sqrt(np.einsum("k,rkl,l->r", cc, XtXi, cc) / len(T))             # leverage (per unit sigma)
                    cov010 = ((F >= 0.9) | (F <= 0.1)).mean(0)
                    cov025 = ((F >= 0.75) | (F <= 0.25)).mean(0)
                    # support of F in this experiment: 1% and 99% quantiles of the units' realised exposure fractions
                    qlo = np.quantile(F, 0.01, axis=0)
                    qhi = np.quantile(F, 0.99, axis=0)
                    for r in range(a.R):
                        row = dict(graph=a.graph, dbar=e.dbar, n=e.n, mech=mn, beta_deg=bd, p=p, rep=r, gate=cell.gate,
                                   err_frac=ests["frac"][r] - cell.gate, est_frac=ests["frac"][r],
                                   err_count_dm=ests["count_dm"][r] - cell.gate, err_quad=ests["frac_quad"][r] - cell.gate,
                                   se_hc=ses["frac"][r], lev=levs["frac"][r], cov010=cov010[r], cov025=cov025[r],
                                   qlo=qlo[r], qhi=qhi[r], gap=(1 - qhi[r]) + qlo[r],
                                   dis_quad=abs(ests["frac_quad"][r] - ests["frac"][r]),
                                   dis_count_dm=abs(ests["count_dm"][r] - ests["frac"][r]),
                                   dis_both=abs(ests["both"][r] - ests["frac"][r]),
                                   dis_count=abs(ests["count"][r] - ests["frac"][r]),
                                   dis_deg=abs(ests["frac_deg"][r] - ests["frac"][r]))
                        for fm in MAPS:   # per feature map: error, HC SE, leverage, largest disagreement with the other maps
                            row[f"err__{fm}"] = ests[fm][r] - cell.gate
                            row[f"se__{fm}"] = ses[fm][r]
                            row[f"lev__{fm}"] = levs[fm][r]
                            row[f"dis__{fm}"] = max(abs(ests[fm][r] - ests[j][r]) for j in MAPS if j != fm)
                        out.append(row)
        print(a.graph, deg, len(out), flush=True)
    pd.DataFrame(out).to_csv(os.path.join(RES, f"diag_{a.graph}.csv"), index=False)
