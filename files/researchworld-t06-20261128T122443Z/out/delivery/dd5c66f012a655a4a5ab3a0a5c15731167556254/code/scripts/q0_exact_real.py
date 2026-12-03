"""Q0 on REAL small instances: random vote subsamples of (a) the 6 most frequent Arena-55k models, (b) MT-Bench human votes
(6 models); exact minimum by enumeration vs the searchers.  usage: q0_exact_real.py {arena|mtbench} seed n"""
import sys, json
sys.path.insert(0, "code")
import numpy as np, pandas as pd
import bt, flip, data

which, seed, nb = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
rng = np.random.default_rng(seed)
if which == "arena":
    df, names, ix, y = data.arena55k()
    cnt = pd.concat([df.model_a, df.model_b]).value_counts()
    top = sorted(cnt.index[:6]); jx = {m: i for i, m in enumerate(top)}
    keep = np.where(df.model_a.isin(top) & df.model_b.isin(top))[0]
    A = df.model_a.iloc[keep].map(jx).values; Bm = df.model_b.iloc[keep].map(jx).values; Y = y[keep]
    names6 = top
else:
    h = data.mtbench("human"); names6 = sorted(set(h.model_a) | set(h.model_b)); jx = {m: i for i, m in enumerate(names6)}
    A = h.model_a.map(jx).values; Bm = h.model_b.map(jx).values; Y = h.y.values
rows = []
for t in range(nb):
    N = int(rng.integers(100, 251))
    idx = rng.choice(len(A), N, replace=False)
    bd = data.build_board(A[idx], Bm[idx], Y[idx], names=names6, label=f"{which}_sub")
    th = bt.fit(bd); o = np.argsort(-th)
    r = int(rng.integers(0, 5)); a, b = int(o[r]), int(o[r + 1])
    mode = "remove" if t % 2 else "flip"
    g = flip.greedy(bd, th, a, b, mode)
    if not g["ok"]:
        continue
    k2 = g["k"]
    cv = bt.contrast(bd, a, b); rr, rf, _ = bt.influences(bd, bd.n, th, cv)
    k1 = bt.first_order_k(rr if mode == "remove" else rf, bd.n, cv @ th)[0]
    k3, _ = flip.strong(bd, th, a, b, mode, k2, rng); k3 = min(k3, k2)
    ex = flip.exact_min(bd, a, b, mode, int(k2)) if k2 <= 6 else None
    rows.append(dict(src=which, N=N, mode=mode, rank=r, k1=k1, k2=k2, k3=k3, exact=ex, witness_valid=flip.witness_ok(bd, g["x"], a, b, mode)))
    print(rows[-1], flush=True)
json.dump(rows, open(f"results/q0_exact_{which}_{seed}.json", "w"), default=float)
