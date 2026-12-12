"""E5 pre-registered predictions (DESIGN v2.1-B): closed forms of idea-repo Brief rev 8 with constants from
src/idea_constants.py (vendored copy of idea-repo theory/constants.py, commit f8fa945efc5f) evaluated by Gauss-Legendre
quadrature of the E5 DGP ('unif').  No simulated result enters.  Writes
  results/e5_predictions.csv  one row per (a, d, r): constants, n*_insample, n*_crossfit, primary flags
  results/e5_pred_curves.csv  one row per (a, d, r, n, estimator): first-order predicted relative variance and ratio to PPI++
Relative variance units sigma^2/n.  PPI++ (estimated lambda): 1 + rho + B/(1+r) + (tau r/(1+r) + 2 kappa3 r^2/(1+r)^2)/n.
Sieve: 1 + (rho+B)/(1+r) + cost/n, cost = q_eff kappa, kappa = r(1+r/phi)/(1+r)^2 (cross-fit) or q_eff r/(1+r) (in-sample)."""
import sys, csv
import numpy as np
sys.path.insert(0, ".")
from src import idea_constants as C

A = [0.03, 0.05, 0.1, 0.3, 1.0]
DEGS = [2, 3, 5, 8]
RS = [1, 3, 10, 30]
NS = [10, 15, 20, 30, 50, 75, 100, 150, 200, 300, 500, 700, 1000, 1500]
K = 5
PHI = (K - 1) / K
NMAX = 1500
x, wt = np.polynomial.legendre.leggauss(200)
w, f = wt / 2, np.sqrt(3) * x


def ppi_rel(c, r, n):
    return 1 + c["rho"] + c["B"] / (1 + r) + (c["tau"] * r / (1 + r) + 2 * c["kappa3"] * r**2 / (1 + r) ** 2) / n


def sieve_rel(c, r, n, cross):
    kap = r * (1 + r / PHI) / (1 + r) ** 2 if cross else r / (1 + r)
    return 1 + (c["rho"] + c["B"]) / (1 + r) + c["q_eff"] * kap / n


rows, curves = [], []
for a in A:
    g = 0.5 + f + np.sqrt(a) * (f**2 - 1) / np.sqrt(0.8)
    for d in DEGS:
        c = C.constants(f, g, np.ones_like(f), w, np.stack([f**j for j in range(1, d + 1)], 1))
        for r in RS:
            ns_in, ns_cf = C.n_star_insample(c, r), C.n_star_crossfit(c, r, K)
            row = dict(a=a, d=d, q=d, r=r, K=K, rho=c["rho"], B=c["B"], tau=c["tau"], kappa3=c["kappa3"], q_eff=c["q_eff"],
                       nstar_insample=ns_in, nstar_crossfit=ns_cf)
            for est, ns in (("insample", ns_in), ("crossfit", ns_cf)):
                # confirmatory iff the first-order regime holds (n* >= 10 q, Brief rev 8) and n* lies inside the grid (<= NMAX/3)
                row[f"primary_{est}"] = int(10 * d <= ns <= NMAX / 3)
            rows.append(row)
            for n in NS:
                for est, cross in (("insample", False), ("crossfit", True)):
                    curves.append(dict(a=a, d=d, r=r, n=n, estimator=est, rel_var_ppipp=ppi_rel(c, r, n),
                                       rel_var_sieve=sieve_rel(c, r, n, cross),
                                       ratio_mse_pred=sieve_rel(c, r, n, cross) / ppi_rel(c, r, n)))
for fn, rr in (("results/e5_predictions.csv", rows), ("results/e5_pred_curves.csv", curves)):
    with open(fn, "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rr[0])); wr.writeheader(); wr.writerows(rr)
print(len(rows), "combos;", sum(r["primary_insample"] for r in rows), "primary in-sample,", sum(r["primary_crossfit"] for r in rows), "primary cross-fit")
