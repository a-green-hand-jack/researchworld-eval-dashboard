"""POST HOC (story-repo item 8 of experiment-repo#7; the E3 grid and E2 results had been seen).  Two outputs.
(1) results/e5_vs_e3_n0.csv, e5_vs_e3_n0_summary.csv: the closed-form crossover n* of E5 (cross-fitted sieve) for the spline learner of E3 on each
    benchmark pool, beside the interval-level n0 read off the E3 grid.
    * q_eff, tau, kappa3 from the pool (scripts/e4_predict.py `constants_for`, spline = f only, cubic, 3 knots, 7 dof, q=6; `src/idea_constants.py`),
      with rho REPLACED by the E2 out-of-fold lower bound V_r/sigma^2 of spline3 (e2_audit.csv) -- point estimate and CI upper -- so n* is an
      upper bound on the true crossover under the learners tried; rho <= 0 gives n* undefined (inf: no crossing found).
    * n* at each grid cell uses that cell's r = N/n.  q/n is the first-order-regime check (formula validated for q/n <~ 6%, n* >= 10 q).
    * n0 (operational, chosen now): the smallest grid n such that in every E3 cell of that dataset with n' >= n the estimator is valid (Wilson lower
      bound >= 0.94, z layer, both it and shipped PPI++) and the 99% CI of its paired width ratio against shipped PPI++ lies in [0.97, 1.03].
      Reported for pool_spline (the judged learner) and cross_spline (the cross-fitted estimator the formula describes).
(2) results/e5_nstar_wilson.csv: Wilson 95% intervals for the confirmatory counts of E5 at three levels (combination, distinct (a,d,r) cell, setting).
Usage: python3 scripts/post_hoc_n0.py"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from src import theory as T, learners as Ln, idea_constants as C, realsim as S

K = 5; PHI = (K - 1) / K
BENCH = ["alphafold", "census_education", "census_healthcare", "census_income", "galaxies", "gene_expression", "forest"]


def wilson(k, n, z=1.959964):
    p = k / n; den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(c - h, 0.0), min(c + h, 1.0)


e2 = pd.read_csv("results/e2_audit.csv"); e2 = e2[e2.learner == "spline3"].set_index("dataset")
s = pd.read_csv("results/e3_cell_summary.csv"); s = s[(s.layer == "z")]
rows, summ = [], []
for ds in BENCH:
    Y, Zp = S.load_pool(ds, "data/")
    Z = Zp[:, :1]
    L = Ln.LinearBasis("spline").prepare(Z)
    Bm = L.B(Z); g = Bm @ L.fit(Z, Y)
    e2sq = T.oof_sq_err("spline3", Z, Y)
    cv = L.fit(Z, e2sq); v = np.maximum(Bm @ cv, 1e-3 * e2sq.mean())
    f = np.clip(Z[:, 0], L.lo, L.hi); psi = Bm[:, 1:]; psi = psi[:, psi.std(0) > 0]
    c = C.constants(f, g, v, np.ones(len(Y)) / len(Y), psi)
    q = psi.shape[1]
    rho_pt, rho_hi = float(e2.loc[ds, "Vr_over_sigma2"]), float(e2.loc[ds, "ci_hi"])
    cells = {}
    for est in ("pool_spline", "cross_spline"):
        x = s[(s.dataset == ds) & (s.method == est)].copy()
        pp = s[(s.dataset == ds) & (s.method == "ppipp")].set_index(["n", "N"])
        x["valid_ppipp_z"] = [pp.loc[(a, b), "valid"] for a, b in zip(x.n, x.N)]
        x["in_band"] = ((x.ratio_ci99_lo >= 0.97) & (x.ratio_ci99_hi <= 1.03)).astype(int)
        x["ok"] = ((x.valid == 1) & (x.valid_ppipp_z == 1) & (x.in_band == 1)).astype(int)
        cells[est] = x
        for _, y in x.iterrows():
            r = y.N / y.n
            ns = lambda rho: (c["q_eff"] * (1 + r / PHI) / (1 + r) - c["tau"] - 2 * c["kappa3"] * r / (1 + r)) / rho if rho > 0 else np.inf
            rows.append(dict(dataset=ds, estimator=est, n=int(y.n), N=int(y.N), r=r, q=q, q_eff=c["q_eff"], tau=c["tau"], kappa3=c["kappa3"],
                             rho_E2_lowerbound=rho_pt, rho_E2_ci_hi=rho_hi, nstar_at_rho=ns(rho_pt), nstar_at_rho_ci_hi=ns(rho_hi),
                             q_over_n=q / y.n, first_order_regime=int(q / y.n < 0.06),
                             valid=int(y.valid), valid_ppipp=int(y.valid_ppipp_z), ratio=y.width_ratio_vs_ppipp, ci99_lo=y.ratio_ci99_lo,
                             ci99_hi=y.ratio_ci99_hi, in_band=int(y.in_band), ok=int(y.ok), tier=y.tier))
    out = dict(dataset=ds, q=q, q_eff=c["q_eff"], tau=c["tau"], kappa3=c["kappa3"], rho_E2_spline3=rho_pt, rho_E2_ci_hi=rho_hi)
    for est, x in cells.items():
        ns_ = sorted(x.n.unique()); n0 = None
        for n in ns_:
            if x[x.n >= n].ok.all(): n0 = int(n); break
        out[f"n0_{est}"] = n0 if n0 is not None else np.nan
        out[f"cells_{est}"] = len(x); out[f"cells_ok_{est}"] = int(x.ok.sum())
        out[f"n0_{est}_note"] = "no n with all larger-n cells ok" if n0 is None else ""
    rr = [N / n for n, N in set(zip(cells["pool_spline"].n, cells["pool_spline"].N))]
    nsr = [(c["q_eff"] * (1 + r / PHI) / (1 + r) - c["tau"] - 2 * c["kappa3"] * r / (1 + r)) for r in rr]
    out["nstar_numerator_range"] = f"{min(nsr):.2f}..{max(nsr):.2f}"
    out["nstar_at_rho_range"] = (f"{min(nsr)/rho_pt:.0f}..{max(nsr)/rho_pt:.0f}" if rho_pt > 0 else "undefined (rho<=0)")
    out["nstar_at_rho_ci_hi_range"] = (f"{min(nsr)/rho_hi:.0f}..{max(nsr)/rho_hi:.0f}" if rho_hi > 0 else "undefined (rho_hi<=0)")
    summ.append(out)
pd.DataFrame(rows).to_csv("results/e5_vs_e3_n0.csv", index=False)
pd.DataFrame(summ).to_csv("results/e5_vs_e3_n0_summary.csv", index=False)
pd.set_option("display.width", 250, "display.max_columns", 40)
print(pd.DataFrame(summ).round(4).to_string())

d = pd.read_csv("results/e5_nstar.csv"); p = d[d.primary == 1]
conf = lambda x: (x.status == "confirmed")
lv = []
k, n = int(conf(p).sum()), len(p); lv.append(("combination (estimator, a, d, r)", k, n))
cell = p.groupby(["a", "d", "r"]).apply(lambda g: bool(conf(g).all())); lv.append(("distinct (a, d, r) cell, in-sample and cross-fit share it", int(cell.sum()), len(cell)))
st = p.groupby(["a", "d"]).apply(lambda g: bool(conf(g).all())); lv.append(("setting (a, d)", int(st.sum()), len(st)))
w = pd.DataFrame([dict(level=l, confirmed=k, total=n, wilson95_lo=wilson(k, n)[0], wilson95_hi=wilson(k, n)[1]) for l, k, n in lv])
w["note"] = "all three treat the units as independent draws; combinations that share a cell are not independent, so the setting row is the conservative one"
w.to_csv("results/e5_nstar_wilson.csv", index=False); print(w.round(3).to_string())
