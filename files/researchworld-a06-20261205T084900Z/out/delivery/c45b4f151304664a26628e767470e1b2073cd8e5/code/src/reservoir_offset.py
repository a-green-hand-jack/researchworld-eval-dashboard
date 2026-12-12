"""Residual of the D generator's Delta at K=1: the demo reservoir R (12 questions) is ALWAYS inside the search set S of a D config (core.draw_split) and never in the truth block,
so reported - fresh contains a fixed offset (|R|/n) * (a_R - a_T) that is not selection and not the measured leakage (leak_of counts only the 3 demo questions of the selected config against Z0).
a_R = accuracy of the D configs on their own NON-demo reservoir questions (a demo question is leakage), a_T = their accuracy on the non-reservoir questions.
The offset is a property of this pool's 12 reservoir questions (sampling noise of 12 questions: binomial SE of a_R about 0.14), not a population effect.
Output: gen, n, offset = (12/n)*(a_R - a_T), and the K=1 rs Delta, leakage, and K=1 'selection' residual of decompose.py for the same n (from real_decompose.csv, MC interval of the residual).
Usage: reservoir_offset.py POOL_MATRIX.npz real_decompose.csv OUT.csv"""
import sys, numpy as np, pandas as pd
z = np.load(sys.argv[1], allow_pickle=True); X = z["X"].astype(float); R = z["R"]; gen = z["gen"].astype(str); dm = z["demos"]
D = np.flatnonzero(gen == "D"); nonR = np.setdiff1d(np.arange(X.shape[0]), R)
aR = np.mean([X[[q for q in R if q not in set(dm[c])], c].mean() for c in D]); aT = X[nonR][:, D].mean()
dec = pd.read_csv(sys.argv[2]); k1 = dec[(dec.gen == "D") & (dec.proc == "rs") & (dec.K == 1)]
rows = [dict(gen="D", n=int(r.n), a_R_nondemo=aR, a_T=aT, reservoir_offset=len(R) / r.n * (aR - aT), K1_total=r.total, K1_leakage=r.leakage, K1_residual=r.selection,
             K1_residual_mc_lo=r.selection_mc_lo, K1_residual_mc_hi=r.selection_mc_hi) for r in k1.itertuples()]
pd.DataFrame(rows).to_csv(sys.argv[3], index=False); print(pd.DataFrame(rows).round(4).to_string())
