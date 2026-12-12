"""Check of Prop. 2 (adaptivity brings nothing in the linear-Gaussian factor model).

usage: synth_adaptive.py OUT_CSV [--seed 0]
N=20 benchmarks, r=2 factors, heterogeneous loadings. For k = 1, 2, 3: the best *fixed* set (exhaustive search over all
C(N,k) sets, exact Bayes MSE with the true parameters) is compared with data-dependent policies that choose the next
benchmark from the values observed so far, each evaluated by Monte Carlo on 4000 fresh models with the true-parameter
Bayes predictor:
  top   : the unobserved benchmark with the largest |posterior-mean score|;
  low   : the unobserved benchmark with the smallest |posterior-mean score|;
  rand  : a random benchmark (non-adaptive reference).
Prop. 2: for every policy, E[MSE] >= the best fixed set's exact MSE (equality iff the policy's choices are a.s. optimal).
"""
import argparse, itertools, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from lib import fa as FA, selectors as SEL

ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--seed", type=int, default=0); a = ap.parse_args()
rng = np.random.default_rng(a.seed)
N, r, NT = 20, 2, 4000
rows = []
for world in range(10):
    psi = rng.uniform(0.5, 1.5, N)
    W = rng.normal(size=(N, r)) * np.sqrt(psi)[:, None] * np.exp(0.7 * rng.normal(size=N))[:, None]
    fa = dict(W=W, psi=psi, mu=np.zeros(N))
    X = rng.normal(size=(NT, r)) @ W.T + rng.normal(size=(NT, N)) * np.sqrt(psi)
    for k in (1, 2, 3):
        def mse_fixed(S):
            S = list(S); T = np.setdiff1d(np.arange(N), S)
            return psi[T].mean() + SEL.design_value(fa, S, T)
        best = min(itertools.combinations(range(N), k), key=mse_fixed)
        out = dict(world=world, k=k, best_fixed=mse_fixed(best))
        for pol in ("top", "low", "rand"):
            e = []
            for i in range(NT):
                S = []
                for _ in range(k):
                    if pol == "rand":
                        c = [j for j in range(N) if j not in S]; S.append(int(rng.choice(c))); continue
                    if S:
                        m, _c = FA.posterior(fa, np.array(S), X[i:i + 1, S]); pred = np.abs((m @ W.T)[0])
                    else:
                        pred = np.abs(rng.normal(size=N))  # no information yet: arbitrary first choice
                    pred[S] = np.inf if pol == "low" else -1
                    S.append(int(np.argmax(pred) if pol == "top" else np.argmin(pred)))
                T = np.setdiff1d(np.arange(N), S)
                P = FA.predict(fa, np.array(S), X[i:i + 1, S])
                e.append(((P - X[i:i + 1])[:, T] ** 2).mean())
            out[pol] = float(np.mean(e)); out[pol + "_se"] = float(np.std(e) / np.sqrt(NT))
        rows.append(out)
    print(world, flush=True)
pd.DataFrame(rows).to_csv(a.out, index=False)
