"""Known-truth check: simulate from the fitted K=8 model (same stream lengths), rerun grid+rule."""
import os, sys
import numpy as np, pandas as pd
import analysis as an
from scipy.optimize import linear_sum_assignment
d, ids, seqs, M, labels = an.load()
A = pd.read_csv('results/matrix_a.csv').value.values.reshape(8, 8)
B = pd.read_csv('results/matrix_b.csv').value.values.reshape(8, M)
pi = pd.read_csv('results/vector_a.csv').value.values
out = []
for seed in range(2):
    rng = np.random.default_rng(900 + seed)
    sim = []
    for s in seqs:
        z = rng.choice(8, p=pi); x = []
        for _ in range(len(s)):
            x.append(rng.choice(M, p=B[z])); z = rng.choice(8, p=A[z])
        sim.append(np.array(x))
    ks = list(range(4, 11))
    res = an.run_grid(sim, M, ks, 5, 3, 16)
    df, best = an.evaluate_candidates(res, sim, M, ks)
    df['gain_nll'] = -df.nll.diff(); df['gain_cv'] = -df.cv.diff()
    Kc = an.select_k(df)
    bK = best[8]['B']
    C = np.abs(B[:, None] - bK[None]).sum(2) / 2
    r, c = linear_sum_assignment(C)
    bic_k = int(df.K[df.bic.idxmin()])
    print(df[['K','nll','bic','cv','gain_nll','gain_cv','min_usage','min_js_b']].round(4).to_string())
    print(f'seed {seed}: rule picks K={Kc}, BIC picks K={bic_k}, mean TV(B true, B fitted K=8)={C[r,c].mean():.3f}', flush=True)
    out.append(dict(seed=seed, rule_K=Kc, bic_K=bic_k, true_K=8, mean_tv_B_at_true_K=C[r, c].mean()))
pd.DataFrame(out).to_csv('results/simulation_check.csv', index=False)
