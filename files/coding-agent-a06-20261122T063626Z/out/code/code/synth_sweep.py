"""Synthetic sweep (H7): mean naive gap of RS(K) (best of K configs on n dev questions) vs Bernstein bound and Gaussian plug-in."""
import sys, time, itertools, numpy as np, pandas as pd
sys.path.insert(0, "/work/code")
from synth import *
ROOT = 20261122; N = 20000; REPS = 1000
import os
OUT = '/work/results/synth_sweep.csv'
rows = pd.read_csv(OUT).to_dict('records') if os.path.exists(OUT) else []
done = {(r['K'], r['tau'], r['a'], r['rho']) for r in rows}; t0 = time.time()
for K, tau, a, rho in itertools.product([2, 4, 16, 64, 256, 1024], [0.0, 0.05, 0.15], [0.0, 1.0, 3.0], [0.0, 0.5]):
    if (K, tau, a, rho) in done: continue
    if K == 1024 and not (a == 1.0 and rho == 0.0 and tau in (0.0, 0.05)): continue   # K=1024 only for 2 populations (compute)
    seed = int(np.random.SeedSequence([ROOT, K, int(tau * 100), int(a * 10), int(rho * 10)]).generate_state(1)[0])
    X = gen_pop(K, N, tau=tau, a=a, rho=rho, seed=seed); tot = X.sum(1); th_all = X.mean(1)
    s2max, s2mean = sigma_eps2(X)
    for n in [25, 50, 100, 200, 400, 800]:
        gaps = np.empty(REPS)
        for r in range(REPS):
            rng = np.random.default_rng(np.random.SeedSequence([ROOT, 7, K, n, r]))
            D = rng.choice(N, n, replace=False); acc = X[:, D].mean(1)
            m = acc.max(); idx = np.flatnonzero(acc >= m - 1e-12); c = idx[0] if len(idx) == 1 else rng.choice(idx)
            gaps[r] = acc[c] - (tot[c] - X[c, D].sum()) / (N - n)
        rng = np.random.default_rng(np.random.SeedSequence([ROOT, 8, K, n]))
        pl = gaussian_plugin_gap(X, K, n, rng, draws=200) if K > 1 else 0.0
        rows.append(dict(K=K, tau=tau, a=a, rho=rho, n=n, gap=gaps.mean(), gap_se=gaps.std(ddof=1) / np.sqrt(REPS), bound=bernstein_bound(s2max, K, n),
                         plugin=pl, s2max=s2max, s2mean=s2mean, pbar=float(th_all.mean()), thspread=float(th_all.std()), thbest_minus_mean=float(th_all.max() - th_all.mean()),
                         naive_bound=float(np.sqrt(np.log(max(K, 1)) / (2 * n)))))
    print(K, tau, a, rho, f"{time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(OUT, index=False)
