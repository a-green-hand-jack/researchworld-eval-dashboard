"""MT-Bench: best attack beyond greedy (cell-count relaxation + integer polish). usage: run_exact_mt.py KIND OUT.csv"""
import sys
import numpy as np, pandas as pd
from lbstab import bt, attacks as A, cellopt as C
import run_claims as rc
kind, out = sys.argv[1], sys.argv[2]
V = rc.load(kind); at = A.Attacker(V); b = at.beta_hat
rows = []
for ci, (i, j) in enumerate(rc.claim_list(V, b, "all")):
    st, a, psi = A.claim_stats(V, b, i, j)
    for fam in ("remove", "flip_swap"):
        kl, _ = at.linear(a, fam); ko = at.oneshot(a, fam, V.N // 3, kl); kg, _ = at.greedy(a, fam, V.N // 3)
        kb = min([k for k in (ko, kg) if k is not None], default=None)
        res = C.best_attack(V, a, fam, b, kb, seed=7 + ci) if kb else dict(k_relax=np.nan, k_int=np.nan, note="censored")
        rows.append(dict(dataset=kind, i=V.names[i], j=V.names[j], family=fam, z_vote=st["z_vote"], k_lin=kl, k_oneshot=ko, k_greedy=kg, **res))
        print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(out, index=False)
