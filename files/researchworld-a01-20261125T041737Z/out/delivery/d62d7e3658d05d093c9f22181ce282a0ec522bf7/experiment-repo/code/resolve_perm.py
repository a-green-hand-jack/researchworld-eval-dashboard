"""Re-solve column-permutation-null Borda ILPs that were unsolved (no incumbent within 60 s) in raw_oll_perm.csv with a longer limit.
Usage: resolve_perm.py PART NPARTS TIME_LIMIT OUT.csv   (instances i with i % NPARTS == PART). Regenerates the permuted matrix of each rep from the same seed as run_resample.py.
Writes rows rep, rank0, rule, cost, optimal, time_limit; make_results.py lets them replace the unsolved rows."""
import sys, os, time, numpy as np, pandas as pd
from run_grid import setup, targets_for
from cfp import borda_cfp
PART, NP, TL, OUT = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
SEEDBASE = 20261125
S0, names, _ = setup("oll", "all"); M0, n0 = S0.shape
raw = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "raw_oll_perm.csv"))
b = raw[raw.rule.isin(["borda", "borda_z"])]
todo = b[(b.optimal.astype(str) != "True") & ~np.isfinite(b.cost)][["rep", "rank0", "rule"]].drop_duplicates().reset_index(drop=True)
print(len(todo), "unsolved instances", flush=True)
cache = {}; rows = []
for i, r in todo.iterrows():
    if i % NP != PART: continue
    rep = int(r.rep)
    if rep not in cache:
        rng = np.random.default_rng(np.random.SeedSequence([SEEDBASE, 2, 4, rep])); S = S0.copy()
        for j in range(n0): S[:, j] = S[rng.permutation(M0), j]
        cache[rep] = (S, np.argsort(-S.mean(1), kind="stable"))
    S, rk = cache[rep]; t = int(rk[int(r.rank0) - 1]); h = 100 - S[t]
    c = np.ones(n0) if r.rule == "borda" else 1 / S.std(0)
    t0 = time.time(); cost, d, info = borda_cfp(S, t, c, h, time_limit=TL)
    print(rep, r.rank0, r.rule, cost, info.get("optimal"), "%.0fs" % (time.time() - t0), flush=True)
    rows.append(dict(rep=rep, rank0=int(r.rank0), rule=r.rule, cost=cost, optimal=info.get("optimal", False), time_limit=TL))
    pd.DataFrame(rows).to_csv(OUT, index=False)
