"""E6: generative-LLM matrices (Open LLM Leaderboard N=6, HELM Lite, LiveBench dense blocks).  Splits hold out whole families (groups) at random, 20% of the
groups; with N <= 10 every k-subset is enumerated: 'random' = exact expectation over all subsets, 'best_subset' = hindsight best subset (bound only).
usage: python3 experiments/e6_run.py <oll|helm|livebench> <first_split> <last_split> <out.parquet>"""
import sys, os, itertools
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
import llm_boards, bsel
from infer import Preproc, FAInfer
from protocol import make_methods

name, s0, s1, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
B = llm_boards.get(name); Braw = B["X"]; fam = pd.Series(B["family"]); M, N = Braw.shape
kgrid = [k for k in [1, 2, 3, 4, 5] if k <= N // 2]
methods = ["mean", "ridge", "knn", "fa", "trees"]; selectors = ["covered", "kmedoids", "pivqr", "greedy_ridge", "aopt", "aopt_comp"]
rows = []
for sid in range(s0, s1):
    rng = np.random.default_rng(3000 + sid)
    fams = rng.permutation(np.asarray(fam.unique(), dtype=object)); nt = max(1, int(round(0.2 * len(fams))))
    tf = set(fams[:nt]); mask = fam.isin(tf).values; te, hi = np.where(mask)[0], np.where(~mask)[0]
    if len(te) > 400: te = rng.choice(te, 400, replace=False)
    pre = Preproc("none").fit(Braw[hi]); Xh = pre.forward(Braw[hi]); Xt = pre.forward(Braw[te]); true = pre.std_raw(Braw[te])
    Mt = make_methods(methods, Xh, Xh, 3000 + sid); fa = Mt["fa"].fa
    ctx = dict(Xh=Xh, fa=fa, rng=rng, cover=np.ones(N), cost=np.ones(N), cand=None, targets=None, raw_var=np.var(Braw[hi], 0), Xtest=Xt)
    for k in kgrid:
        subs = list(itertools.combinations(range(N), k))
        E = {m: np.zeros((len(subs), len(te))) for m in methods}
        for si, S in enumerate(subs):
            T = np.setdiff1d(np.arange(N), S)
            for m in methods:
                P = pre.inverse(Mt[m].predict(Xt[:, list(S)], list(S)))
                E[m][si] = ((P[:, T] - true[:, T]) ** 2).mean(1)
        for m in methods:
            for ti, mi in enumerate(te): rows.append((name, sid, "random", m, k, int(mi), E[m][:, ti].mean()))
            b = int(np.argmin(E[m].mean(1)))
            for ti, mi in enumerate(te): rows.append((name, sid, "best_subset", m, k, int(mi), E[m][b, ti]))
        for sel in selectors:
            S = tuple(sorted(int(j) for j in bsel.SELECTORS[sel](ctx, k)))
            si = subs.index(S)
            for m in methods:
                for ti, mi in enumerate(te): rows.append((name, sid, sel, m, k, int(mi), E[m][si, ti]))
    print("split", sid, len(hi), len(te), flush=True)
    pd.DataFrame(rows, columns=["board", "split", "selector", "method", "k", "model", "mse"]).to_parquet(out)
print("done")
