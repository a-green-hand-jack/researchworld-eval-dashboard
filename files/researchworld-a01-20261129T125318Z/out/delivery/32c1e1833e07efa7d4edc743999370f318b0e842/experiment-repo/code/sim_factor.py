"""Controlled one-factor simulation: how the price of first place depends on inter-task correlation.
   python code/sim_factor.py <reps> <out.csv>
z_ij = sqrt(rho) a_i + sqrt(1-rho) e_ij,  x_ij = Phi(z_ij); n models, m tasks. Also prints the
mean pairwise Spearman correlation of the real datasets to place them on the rho axis."""
import sys, time
import numpy as np, pandas as pd
from scipy.stats import norm
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, datasets

def main(reps, out, n=100, m=40):
    reps = int(reps); rng = np.random.default_rng(2024); rows = []
    rules = {"min": ("pmean", -np.inf), "geo": ("pmean", 0), "mean": ("pmean", 1), "max": ("pmean", np.inf),
             "median": ("kth", (m + 1) // 2), "borda": "borda", "plurality": "plurality", "condorcet": "condorcet", "copeland": "copeland"}
    for rho in (0.05, 0.2, 0.4, 0.6, 0.8, 0.9, 0.95):
        t0 = time.time()
        for rep in range(reps):
            a = rng.standard_normal((n, 1)); e = rng.standard_normal((n, m))
            X = norm.cdf(np.sqrt(rho) * a + np.sqrt(1 - rho) * e)
            X = X[np.argsort(-X.mean(1))]
            for cap in (("top", 1), ("abs",)):
                for rname, rule in rules.items():
                    for r in (2, 5, 10):
                        k = I.breadth(X, r - 1, rule, cap)
                        rows.append(dict(rho=rho, rep=rep, cap=str(cap), rule=rname, rank=r, k=np.nan if np.isinf(k) else k, m=m))
        print("rho", rho, round(time.time() - t0), "s", flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)
    for ds in ("helm57", "oll6raw", "ollbbh24", "ollfine"):
        X = datasets.load(ds, 100).values
        C = pd.DataFrame(X).corr(method="spearman").values; iu = np.triu_indices_from(C, 1)
        print("mean pairwise Spearman", ds, round(C[iu].mean(), 3))

if __name__ == "__main__":
    main(*sys.argv[1:3])
