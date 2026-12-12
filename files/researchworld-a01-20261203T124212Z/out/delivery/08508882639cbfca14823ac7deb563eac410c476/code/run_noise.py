"""E6: measurement noise.  Parametric bootstrap of the HELM-MMLU score matrix: every subject score of model i is
redrawn as Binomial(n_eval, p_hat)/n_eval (n_eval = number of test questions of the subject, from the HELM table).
For each draw: winner of each rule, and cost-to-first for the models that are at positions 2..5 of the OBSERVED
ranking under that rule (fixed targets).  Usage: python run_noise.py OUTDIR [NPROC] [DRAWS]"""
import sys, os
import numpy as np, pandas as pd
from multiprocessing import Pool
from exp_common import *
from data import load

out = sys.argv[1]; nproc = int(sys.argv[2]) if len(sys.argv) > 2 else 4
B = int(sys.argv[3]) if len(sys.argv) > 3 else 100
D = load("helm"); S0, neval = D["S"], D["neval"]
rules0 = rule_set(S0, neval, with_weighted=True)
OBS = {}
for lab, (r, w) in rules0.items():
    OBS[lab] = np.argsort(-ranking_scores(S0, r, w), kind="stable")

def work(b):
    rng = np.random.default_rng(5000 + b)
    P = S0 / 100.0
    S = rng.binomial(neval[None, :].astype(int), P) / neval[None, :] * 100.0
    rows = []
    PF = borda_points(S)
    for lab, (rule, w) in rules0.items():
        sc = ranking_scores(S, rule, w)
        win = int(np.argmax(sc))
        rows.append(dict(draw=b, rule=lab, kind="winner", target=win, cost=np.nan, observed_winner=int(OBS[lab][0])))
        for pos in range(1, 5):
            t = int(OBS[lab][pos])
            kw = {"time_limit": 30} if rule in ("borda", "wins", "condorcet") else {}
            p = solve(S, t, rule, cap=100.0, w=w, **kw)
            if p.feasible: assert verify(S, t, p, rule, w, 100.0, PF)
            rows.append(dict(draw=b, rule=lab, kind="cost", pos=pos, target=t, cost=p.cost, feasible=p.feasible,
                             unsolved=("UNSOLVED" in p.note)))
    return rows

if __name__ == "__main__":
    with Pool(nproc) as p: res = p.map(work, range(B), chunksize=1)
    os.makedirs(out, exist_ok=True)
    pd.DataFrame([r for rs in res for r in rs]).to_csv(os.path.join(out, "noise_helm.csv"), index=False)
