# Idea-role pilot, not a result. Paths: needs the matrix built by paper-repo code/build_mteb_matrix.py (pinned MTEB commit) at /hutian/pilot/work/mteb_wide.parquet; run from the repo root.
"""Idea-role pilot (not a result): does a noise- and prior-aware A-optimal selector behave differently from the
unregularised rank-5 leverage greedy that was run?  Dense MTEB block, outer 5-fold x reps, history-only fitting."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/hutian/pp/paper-repo/code')
import common
common.WIDE = '/hutian/pilot/work/mteb_wide.parquet'
common.FAMILY = '/hutian/pp/paper-repo/code/../none.csv'
B = common.complete_block(pd.read_parquet(common.WIDE))
Y = B.values.astype(float); print('block', Y.shape, flush=True)
N = Y.shape[1]
KS = [1, 2, 3, 4, 5, 6, 8, 12, 20, 30]
R = 4

def fa(Z, r=R):
    M = Z.shape[0]
    U, s, Vt = np.linalg.svd(Z, full_matrices=False)
    V = Vt[:r].T
    lam = s[:r] ** 2 / M
    resid = Z - (U[:, :r] * s[:r]) @ Vt[:r]
    psi = np.maximum((resid ** 2).sum(0) / max(M - r, 1), 0.05)
    s2 = psi.mean()
    L = V * np.sqrt(np.maximum(lam - s2, 1e-3))  # N x r, PPCA-like scaling
    return L, psi

def post(L, psi, S):
    LS = L[S]
    P = np.linalg.inv(np.eye(L.shape[1]) + (LS / psi[S][:, None]).T @ LS)
    return P

def fa_predict(L, psi, S, y):  # y: m x |S|
    P = post(L, psi, S)
    z = (y / psi[S]) @ L[S] @ P
    return z @ L.T

def order_fa_aopt(L, psi, K=max(KS)):
    W = L.T @ L
    P = np.eye(L.shape[1]); S = []
    for _ in range(K):
        best, bv = None, -1
        for j in range(L.shape[0]):
            if j in S: continue
            l = L[j]; Pl = P @ l
            g = (Pl @ W @ Pl) / (psi[j] + l @ Pl)
            if g > bv: best, bv = j, g
        S.append(best)
        P = post(L, psi, S)
    return np.array(S)

def order_hist_cv(Ztr, K=max(KS), folds=5, seed=0):
    rng = np.random.default_rng(seed)
    M = Ztr.shape[0]; idx = rng.permutation(M); parts = np.array_split(idx, folds)
    fits = []
    for p in parts:
        tr = np.setdiff1d(idx, p); Zt = Ztr[tr]
        mu = Zt.mean(0); sd = Zt.std(0, ddof=1); sd[sd == 0] = 1
        Zn = (Zt - mu) / sd; L, psi = fa(Zn)
        fits.append((L, psi, (Ztr[p] - mu) / sd))
    S = []
    for _ in range(K):
        best, bv = None, np.inf
        for j in range(N):
            if j in S: continue
            T = S + [j]; err = 0
            for L, psi, Zh in fits:
                pred = fa_predict(L, psi, T, Zh[:, T])
                mask = np.ones(N, bool); mask[T] = False
                err += ((pred - Zh)[:, mask] ** 2).mean()
            if err < bv: best, bv = j, err
        S.append(best)
    return np.array(S)

def order_hybrid(Ztr, L, psi):
    # facility-location coverage on |corr| of the FA-residual-whitened loadings? simple: facility ordering for first 4, then FA-A-opt on rest
    fac = common.order_facility(Ztr)
    return fac

rows = []
rng = np.random.default_rng(0)
REPS = 3
for rep in range(REPS):
    perm = rng.permutation(Y.shape[0]); folds = np.array_split(perm, 5)
    for f, te in enumerate(folds):
        tr = np.setdiff1d(perm, te)
        Ztr, Zte, mu, sd = common.standardise(Y[tr], Y[te])
        L, psi = fa(Ztr)
        orders = {
            'facility': common.order_facility(Ztr),
            'aopt_run(r5,noise-free)': common.order_aopt(Ztr, r=5),
            'fa_aopt(prior,psi)': order_fa_aopt(L, psi),
            'hist_cv': order_hist_cv(Ztr, seed=rep * 10 + f),
        }
        rnd = [rng.permutation(N) for _ in range(20)]
        for k in KS:
            sets = {n: o[:k] for n, o in orders.items()}
            union = set().union(*[set(s) for s in sets.values()])
            for r_ in rnd: union |= set(r_[:k])  # target excludes everything any arm revealed
            tgt = np.array(sorted(set(range(N)) - union))
            if len(tgt) < 20:  # too few common targets at large k: use per-arm complement of the pair instead
                tgt = None
            def score(S):
                S = np.array(S)
                out = {}
                pr = fa_predict(L, psi, S, Zte[:, S])
                out['fa'] = pr
                VS = L[S]
                return out
            for n, S in list(sets.items()) + [('random', None)]:
                if S is None:
                    errs = []
                    for r_ in rnd:
                        Sr = r_[:k]
                        pr = fa_predict(L, psi, Sr, Zte[:, Sr])
                        t = tgt if tgt is not None else np.setdiff1d(np.arange(N), Sr)
                        errs.append(np.sqrt(((pr - Zte)[:, t] ** 2).mean(1)))
                    e = np.mean(errs, axis=0)
                else:
                    pr = fa_predict(L, psi, S, Zte[:, S])
                    t = tgt if tgt is not None else np.setdiff1d(np.arange(N), S)
                    e = np.sqrt(((pr - Zte)[:, t] ** 2).mean(1))
                for i, v in enumerate(e): rows.append((rep, f, i, n, k, v, len(t)))
    print('rep', rep, flush=True)
D = pd.DataFrame(rows, columns=['rep', 'fold', 'i', 'sel', 'k', 'rmse', 'ntgt'])
D.to_csv('/hutian/pilot/pilot_out.csv', index=False)
m = D.groupby(['sel', 'k']).rmse.mean().unstack()
print(m.round(3).to_string())
print((m - m.loc['random']).round(3).to_string())
print(D.groupby('k').ntgt.mean().round(0).to_string())
