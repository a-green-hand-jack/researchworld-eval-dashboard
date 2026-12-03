"""Synthetic check of the drift floor (Brief rev. 4, R5): x = (Lambda + Delta) z + eps with rows of Delta ~ N(0, tau^2 I_r), z ~ N(0, I_r).
The factor model uses the *pre-drift* Lambda (true, or fitted on M history rows), revealing k benchmarks chosen by the A-out design.
Prediction: E[SSE over the unrevealed targets] = sum_j (psi_j + l_j' P^-1 l_j) + tau^2 r sum_j (1 + ||K' l_j||^2),  K = P^-1 L_S' Psi_S^-1, P = I + L_S' Psi_S^-1 L_S.
Two drift modes: 'row' (an independent Delta per test row: the setting of the formula) and 'shared' (one Delta per replicate, as in a temporal shift of the loadings).
Output results/theory/P6_drift_synthetic.csv (per tau, k, mode, model: formula vs simulation, rho = SSE / model variance).   python3 src/synth_drift.py [reps]   (seed 21)
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bsp import FA, greedy_Aout

reps = int(sys.argv[1]) if len(sys.argv) > 1 else 20
rng = np.random.default_rng(21)
N, r, M = 30, 3, 250
KS = [1, 2, 3, 4, 6, 10, 15, 20]
TAUS = [0.0, 0.1, 0.2, 0.3, 0.5]


def terms(fa, S):
    rest = [j for j in range(N) if j not in S]
    LS = fa.L[S]
    Pinv = np.linalg.inv(np.eye(fa.r) + (LS / fa.psi[S, None]).T @ LS)
    K = Pinv @ (LS / fa.psi[S, None]).T                              # r x |S|
    C = K.T @ fa.L[rest].T                                           # |S| x |rest|: c_j = K' l_j
    model = (np.einsum("ja,ab,jb->j", fa.L[rest], Pinv, fa.L[rest]) + fa.psi[rest]).sum()
    D = fa.r * (1 + (C ** 2).sum(0)).sum()
    return rest, Pinv, K, model, D


rows = []
for rep in range(reps):
    L0 = rng.normal(size=(N, r))
    L0 *= np.sqrt(0.8) / np.linalg.norm(L0, axis=1, keepdims=True)
    psi0 = np.full(N, 0.2)
    truth = FA(r); truth.mu = np.zeros(N); truth.L = L0; truth.psi = psi0
    z = rng.normal(size=(M, r))
    Xh = z @ L0.T + rng.normal(size=(M, N)) * np.sqrt(psi0)
    fit = FA(r, kappa=1.0, iters=150).fit((Xh - Xh.mean(0)))
    for mname, fa in (("true", truth), ("fitted", fit)):
        order = greedy_Aout(fa, list(range(N)), max(KS))
        for tau in TAUS:
            for mode in ("row", "shared"):
                nte = 3000
                zt = rng.normal(size=(nte, r))
                eps = rng.normal(size=(nte, N)) * np.sqrt(psi0)
                if mode == "row":
                    Dl = rng.normal(size=(nte, N, r)) * tau
                    X = np.einsum("ija,ia->ij", L0[None] + Dl, zt) + eps
                else:
                    Dl = rng.normal(size=(N, r)) * tau
                    X = zt @ (L0 + Dl).T + eps
                for k in KS:
                    S = order[:k]
                    rest, Pinv, K, model, D = terms(fa, S)
                    pred = (X[:, S] / fa.psi[S]) @ fa.L[S] @ Pinv @ fa.L.T      # mu = 0 for both models (fitted model: data centred, mean ~ 0)
                    sse = ((pred - X)[:, rest] ** 2).sum(1).mean()
                    rows.append(dict(rep=rep, model=mname, tau=tau, mode=mode, k=k, sse=sse, model_var=model, drift_term=D, formula=model + tau ** 2 * D))
d = pd.DataFrame(rows)
g = d.groupby(["model", "mode", "tau", "k"]).agg(sim=("sse", "mean"), sim_sd=("sse", "std"), model_var=("model_var", "mean"), drift_unit=("drift_term", "mean"),
                                                 formula=("formula", "mean"), n=("rep", "count")).reset_index()
g["sim_se"] = g.sim_sd / np.sqrt(g.n)
g["rho_sim"] = g.sim / g.model_var
g["rho_formula"] = g.formula / g.model_var
os.makedirs("results/theory", exist_ok=True)
g.to_csv("results/theory/P6_drift_synthetic.csv", index=False)
pd.set_option("display.width", 200)
print(g[(g.k == 6) & (g.tau > 0)].round(3).to_string())
print(g[(g.mode == "row") & (g.model == "true") & (g.tau == 0.3)][["k", "sim", "formula", "rho_sim", "rho_formula"]].round(3).to_string())
