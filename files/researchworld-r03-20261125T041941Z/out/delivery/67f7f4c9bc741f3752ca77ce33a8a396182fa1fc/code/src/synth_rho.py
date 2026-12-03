"""Synthetic check of the rho mechanism (Brief theory 7, H5 i): matrices with a decaying spectrum, factor model fitted at rank r (truncation) on M history rows,
rho_k = realised / predicted z-error of the factor model on fresh rows after revealing k benchmarks chosen by the A-out design.
Two competing effects: omitted weak factors (rho falls as r grows) and estimated loadings (rho rises as r grows, ~ r/M).
x = L z + noise, spectrum s_i = i^-a (i = 1..N), columns standardised; test rows from the same distribution ('iid', the LOFO analogue) or with the loadings
drifted by delta (relative Frobenius perturbation; the temporal analogue).   python3 src/synth_rho.py [reps]      (seed 11)
Output results/theory/P5_rho_synthetic.csv
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bsp import FA, greedy_Aout

reps = int(sys.argv[1]) if len(sys.argv) > 1 else 6
rng = np.random.default_rng(11)
N, M, nte = 40, 250, 1500
KS = [3, 5, 10, 20, 30]
RANKS = [1, 2, 3, 4, 6, 8, 12, 16, 24, 32]
rows = []
for a in [0.5, 1.0, 1.5, 2.5]:
    for rep in range(reps):
        s = np.arange(1, N + 1) ** (-a)
        Q, _ = np.linalg.qr(rng.normal(size=(N, N)))
        L0 = Q * s[None, :]                                # N x N: loading energy decays as i^-2a
        L0 /= np.sqrt((L0 ** 2).sum(1, keepdims=True)) / np.sqrt(0.8)   # 80% of every benchmark's variance is factor, 20% idiosyncratic
        psi0 = np.full(N, 0.2)
        z = rng.normal(size=(M, N))
        X = z @ L0.T + rng.normal(size=(M, N)) * np.sqrt(psi0)
        mu, sd = X.mean(0), X.std(0)
        Zh = (X - mu) / sd
        E = rng.normal(size=(N, N))
        for delta in [0.0, 0.3, 0.6]:
            L1 = L0 + delta * E * np.linalg.norm(L0) / np.linalg.norm(E)
            zt = rng.normal(size=(nte, N))
            Xt = zt @ L1.T + rng.normal(size=(nte, N)) * np.sqrt(psi0)
            Zt = (Xt - mu) / sd
            for r in RANKS:
                fa = FA(r, kappa=1.0, iters=150).fit(Zh)
                order = greedy_Aout(fa, list(range(N)), max(KS))
                for k in KS:
                    S = order[:k]
                    rest = [j for j in range(N) if j not in S]
                    pred, var = fa.predict_static(S, Zt[:, S])
                    sse = ((pred - Zt) ** 2)[:, rest].sum(1).mean()
                    rows.append(dict(a=a, rep=rep, delta=delta, r_fit=r, k=k, rho=sse / var[rest].sum(), rmse_z=np.sqrt(sse / len(rest)),
                                     pred_rmse_z=np.sqrt(var[rest].sum() / len(rest))))
    print("a", a, "done", flush=True)
d = pd.DataFrame(rows)
g = d.groupby(["a", "delta", "r_fit", "k"]).agg(rho=("rho", "mean"), rho_sd=("rho", "std"), rmse_z=("rmse_z", "mean"), pred_rmse_z=("pred_rmse_z", "mean"), n=("rep", "count")).reset_index()
os.makedirs("results/theory", exist_ok=True)
g.to_csv("results/theory/P5_rho_synthetic.csv", index=False)
print(g[(g.k == 10) & (g.delta == 0)].pivot(index="r_fit", columns="a", values="rho").round(2))
