"""Aggregator ablation: k* for the top-1 identity (F1, min over the top-5 challengers) under other score functions.

* 'BT'        Bradley-Terry, ties as half wins (the main analysis)       -> search.greedy (exact refit)
* 'BT-noties' Bradley-Terry on the battles with ties removed             -> search.greedy
* 'winrate'   mean score per item = (wins + 0.5 ties) / battles, all opponents pooled -> unit-step greedy on the exact score
All k* are upper bounds (greedy).  The noise scale is aggregator-free: z_boot = Delta/SD(Delta) over vote-bootstrap resamples.
B = k*/sqrt(I) is NOT comparable across aggregators (Delta has the aggregator's own unit), so the dimensionless comparisons are k*/n,
z_boot and k*/k_pred (k_pred = first-order prediction Delta / best single-vote gain).
"""
import numpy as np
from . import bt, search

ARMS = ("RM", "FL")


def _pairs_of_cells(d):
    X = d.X[:, :d.m]
    return np.argmax(X, 1), np.argmin(X, 1)


def winrate(ds, cnt):
    a, b = _pairs_of_cells(ds.design)
    m = ds.design.m
    s = cnt @ bt.YV
    n = cnt.sum(1)
    S = np.bincount(a, weights=s, minlength=m) + np.bincount(b, weights=n - s, minlength=m)
    N = np.bincount(a, weights=n, minlength=m) + np.bincount(b, weights=n, minlength=m)
    return S / np.maximum(N, 1), S, N


def winrate_k(ds, cnt0, t, c, arm, max_steps=200000):
    """Smallest found number of votes whose removal (RM) / outcome change (FL) makes score(c) > score(t) + EPS.
    Unit-step greedy on the exact post-step score difference, restricted to cells involving t or c (others do not move either score)."""
    d = ds.design
    a, b = _pairs_of_cells(d)
    cells = np.where((a == t) | (b == t) | (a == c) | (b == c))[0]
    cnt = cnt0.astype(float).copy()
    r, S, N = winrate(ds, cnt)
    St, Nt, Sc, Nc = S[t], N[t], S[c], N[c]
    if St / Nt - Sc / Nc <= 0:
        return 0, 0.0
    ops = []
    for cell in cells:
        for k in range(3):
            if arm == "RM":
                ops.append((cell, k, -1))
            else:
                for k2 in range(3):
                    if k2 != k:
                        ops.append((cell, k, k2))
    oc = np.array([o[0] for o in ops]); ok_ = np.array([o[1] for o in ops]); ok2 = np.array([o[2] for o in ops])
    y_from = bt.YV[ok_]
    y_to = np.where(ok2 >= 0, bt.YV[np.maximum(ok2, 0)], 0.0)
    dn = np.where(ok2 >= 0, 0.0, -1.0)           # battles removed from both items (RM)
    ds_a = np.where(ok2 >= 0, y_to - y_from, -y_from)   # change of the score total of item a of the cell
    ds_b = np.where(ok2 >= 0, -(y_to - y_from), -(1 - y_from) * 1.0)
    # for RM: item b loses (1-y) from its total, item a loses y
    ia, ib = a[oc], b[oc]
    dSt = np.where(ia == t, ds_a, 0.0) + np.where(ib == t, ds_b, 0.0)
    dNt = np.where((ia == t) | (ib == t), dn, 0.0)
    dSc = np.where(ia == c, ds_a, 0.0) + np.where(ib == c, ds_b, 0.0)
    dNc = np.where((ia == c) | (ib == c), dn, 0.0)
    k_pred = None
    for k in range(1, max_steps + 1):
        cap = cnt[oc, ok_]
        new = (St + dSt) / np.maximum(Nt + dNt, 1) - (Sc + dSc) / np.maximum(Nc + dNc, 1)
        new = np.where(cap > 0, new, np.inf)
        o = int(np.argmin(new))
        if not np.isfinite(new[o]) or Nt + dNt[o] < 1 or Nc + dNc[o] < 1:
            return None, np.nan
        if k_pred is None:   # first-order prediction: gap / best single-vote gain at the unperturbed board
            gap = St / Nt - Sc / Nc
            k_pred = gap / (gap - new[o]) if gap > new[o] else np.inf
        St += dSt[o]; Nt += dNt[o]; Sc += dSc[o]; Nc += dNc[o]
        cnt[oc[o], ok_[o]] -= 1
        if ok2[o] >= 0:
            cnt[oc[o], ok2[o]] += 1
        if St / Nt - Sc / Nc < -search.EPS:
            return k, k_pred
    return None, k_pred


def boot_scores(ds, kind, B, rng, beta0=None):
    """Bootstrap draws of the item score vector for aggregator kind (BT on the same votes' resamples)."""
    out = np.empty((B, ds.design.m))
    for i in range(B):
        w = rng.multinomial(ds.n, np.full(ds.n, 1.0 / ds.n)).astype(float)
        cnt = ds.counts(w)
        out[i] = winrate(ds, cnt)[0] if kind == "winrate" else bt.fit(ds.design, cnt, beta0)[0][:ds.design.m]
    return out


def drop_ties(ds):
    return ds.subset(np.where(ds.y != 1)[0], ds.name + "-noties")


def f1_rows(ds, kind, B=100, ranks=6, seed=0, arms=ARMS):
    """F1 (min over challengers ranked 2..ranks) per arm for aggregator `kind` on dataset ds."""
    rng = np.random.default_rng(seed)
    if kind == "BT-noties":
        ds = drop_ties(ds)
        if ds.n_components != 1:
            return []
    cnt = ds.counts()
    d = ds.design
    if kind == "winrate":
        score = winrate(ds, cnt)[0]
        beta = None
    else:
        beta, Hs = bt.fit(d, cnt)
        score = beta[:d.m]
    order = np.argsort(-score)
    t = order[0]
    bs = boot_scores(ds, kind, B, rng, beta)
    rows = []
    for arm in arms:
        res = []
        for c in order[1:ranks]:
            if kind == "winrate":
                k, kp = winrate_k(ds, cnt, t, c, arm)
            else:
                g = search.greedy(d, cnt, t, c, arm, beta0=beta)
                k = g.k if g else None
                kp = search.predicted_k(d, cnt, t, c, arm, beta, Hs)
            delta = score[t] - score[c]
            var = float(np.var(bs[:, t] - bs[:, c], ddof=1))
            res.append((np.inf if k is None else k, c, delta, var, kp))
        k, c, delta, var, kp = min(res)
        if not np.isfinite(k):
            continue
        I = 1.0 / var
        rows.append(dict(aggregator=kind, arm=arm, n=ds.n, m=d.m, top=ds.items[t], challenger=ds.items[c], k_greedy=int(k), delta=delta,
                         var_boot=var, I_boot=I, z_boot=delta / np.sqrt(var), c_agg=k / (delta / np.sqrt(var) * np.sqrt(I)), B_agg=k / np.sqrt(I),
                         k_over_n=k / ds.n, k_pred_firstorder=kp, k_over_pred=k / kp if kp else np.nan))
    return rows
