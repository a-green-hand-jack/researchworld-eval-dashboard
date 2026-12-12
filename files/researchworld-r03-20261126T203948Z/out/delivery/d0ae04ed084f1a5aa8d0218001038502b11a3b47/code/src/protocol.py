"""Held-out-group protocol: fixed target set T, S chosen from C\\T by each selection rule, every inference arm applied,
test models = models observed on the whole pool, history = all other-group rows (sparse rows kept).
usage: python -m src.protocol --matrix block60 --split family --reps 10 --out DIR [--shard i/n] [--tcat]"""
import re
import argparse, os, pickle, time, zlib
import numpy as np, pandas as pd
from . import data, fa, design, infer

KS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, 40, 48, 64]
RANKS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 24]
LAMS = [float(x) for x in np.geomspace(0.2, 30, 10)]
SELECTORS = ['random', 'greedyA', 'highvar', 'qr', 'wrapper']
N_DRAWS = 10


def load_matrix(name):
    """'helm_mmlu' | MTEB spec | 'perm:<base>' (each column's observed entries shuffled independently across the
    rows that observed them: structure removed, mask/families kept) | 'rank1:<base>' (synthetic rank-1 + noise with
    signal share 0.7 per benchmark on the base matrix's mask and families) | 'sim<r>[s<seed>]:<base>' (rank-r PPCA fitted to the base matrix, rows simulated
    from the fit on the base mask: a correctly specified Gaussian low-rank matrix with the real size, mask and spectrum)."""
    if name.startswith('perm:') or name.startswith('rank1:') or re.match(r'sim\d+(s\d+)?:', name):
        kind, base = name.split(':', 1)
        X, meta = load_matrix(base)
        V = X.values.copy(); rng = np.random.default_rng(int(re.match(r'sim\d+s(\d+)$', kind).group(1)) if re.match(r'sim\d+s\d+$', kind) else 0)
        if kind.startswith('sim'):   # parametric bootstrap of the PPCA fit of rank r on the base matrix: same mask, rows i.i.d. from the fitted model
            Z, mk, mu, sd = fa.standardise(V); W, psi = fa.fit_fa(Z, mk, int(re.match(r'sim(\d+)', kind).group(1)), n_iter=200)
            Zs = rng.standard_normal((V.shape[0], W.shape[1])) @ W.T + np.sqrt(psi) * rng.standard_normal(V.shape)
            V = np.where(np.isnan(V), np.nan, mu + sd * Zs)
        elif kind == 'perm':
            for j in range(V.shape[1]):
                o = np.where(~np.isnan(V[:, j]))[0]
                V[o, j] = V[rng.permutation(o), j]
        else:
            mu = np.nanmean(V, 0); sd = np.nanstd(V, 0)
            lam = rng.standard_normal(V.shape[0])
            Zs = np.sqrt(0.7) * lam[:, None] + np.sqrt(0.3) * rng.standard_normal(V.shape)
            V = np.where(np.isnan(V), np.nan, mu + sd * Zs)
        return pd.DataFrame(V, index=X.index, columns=X.columns), meta
    if name == 'helm_mmlu':
        return data.load_helm_mmlu()
    if name == 'lite28':
        return data.load_helm_lite()
    if name.startswith('olb'):
        return data.load_olb(name)
    return data.load_mteb(name)


def groups_of(meta, split):
    if split == 'family':
        return meta['family'].values
    if split == 'org':
        return meta['org'].values
    if split == 'model':
        return np.array(meta.index)
    raise ValueError(split)


def pack_groups(g, pack):
    """Groups with fewer than `pack` rows are packed (in a fixed hashed order) into shared groups 'pack<i>' of at least `pack` rows; larger groups stay alone.
    A packed group is held out together (history and test never share a family) and is one bootstrap cluster."""
    g = np.asarray(g, dtype=object); cnt = pd.Series(g).value_counts()
    small = sorted([x for x, c in cnt.items() if c < pack], key=lambda x: zlib.crc32(str(x).encode()))
    mapping, cur, size, i = {}, [], 0, 0
    for x in small:
        cur.append(x); size += cnt[x]
        if size >= pack:
            for y in cur: mapping[y] = f'pack{i:03d}'
            cur, size, i = [], 0, i + 1
    for y in cur: mapping[y] = f'pack{max(i - 1, 0):03d}' if i else 'pack000'   # the remainder joins the last pack
    return np.array([mapping.get(x, x) for x in g], dtype=object)


def make_T_reps(cols, n_reps, tcat, types=None, frac=0.2, base_seed=1000):
    N = len(cols)
    nT = max(2, int(round(frac * N)))
    reps = []
    for s in range(n_reps):
        rng = np.random.default_rng(base_seed + s)
        reps.append((f'rand{s}', np.sort(rng.choice(N, nT, replace=False))))
    if tcat and types is not None:
        ty = np.array(types)
        for t in sorted(set(ty)):
            idx = np.where(ty == t)[0]
            if len(idx) >= 3 and N - len(idx) >= 12:
                reps.append((f'cat:{t}', idx))
    return reps


def law_pred(W, psi, T, Cp, ks, orders_greedy, rng, n_draw=30):
    """Exact predicted error of the FA model (history only) for random S and for the greedy-A S, per k:
    per-benchmark mean (1/|T|) sum_j [psi_j + w_j' P_S w_j] and aggregate var of the mean over T."""
    r = W.shape[1]
    WT = W[T]; wbar = WT.mean(0)
    F = psi[T].mean(); Fagg = psi[T].sum() / len(T) ** 2

    def ev(S):
        A = np.eye(r) + (W[S] / psi[S, None]).T @ W[S]
        P = np.linalg.inv(A)
        return (np.einsum('jr,rs,js->j', WT, P, WT).mean(), wbar @ P @ wbar)
    out = {'F': F, 'Fagg': Fagg, 'k': [], 'rand': [], 'randagg': [], 'greedy': [], 'greedyagg': []}
    perms = [rng.permutation(Cp) for _ in range(n_draw)]
    for k in ks:
        e = np.array([ev(p[:k]) for p in perms])
        g = ev(np.array(orders_greedy[:k]))
        out['k'].append(k); out['rand'].append(e[:, 0].mean()); out['randagg'].append(e[:, 1].mean())
        out['greedy'].append(g[0]); out['greedyagg'].append(g[1])
    return out


def mask_history(Xh, groups, frac, mode, seed):
    """Extra missingness on the history only (test models stay complete): 'random' drops each observed cell with probability frac;
    'score' drops low scores more often (p = 2 frac (1 - within-column quantile), mean frac). Rows left with < 5 cells leave the history."""
    rng = np.random.default_rng(seed + 17)
    Xh = Xh.copy(); obs = ~np.isnan(Xh)
    if mode == 'random':
        p = np.full(Xh.shape, frac)
    else:
        q = np.zeros(Xh.shape)
        for j in range(Xh.shape[1]):
            o = np.where(obs[:, j])[0]
            q[o, j] = (np.argsort(np.argsort(Xh[o, j])) + 0.5) / len(o)
        p = np.clip(2 * frac * (1 - q), 0, 0.95)
    drop = obs & (rng.random(Xh.shape) < p)
    Xh[drop] = np.nan
    keep = (~np.isnan(Xh)).sum(1) >= 5
    return Xh[keep], groups[keep]


def run_fold(X, hist_groups, hist_idx, test_idx, Treps, rng_seed, cfg):
    Xh = X[hist_idx]
    if cfg and cfg.get('frac', 0) > 0:
        Xh, hist_groups = mask_history(Xh, np.asarray(hist_groups), cfg['frac'], cfg['mode'], rng_seed)
    Z, mask, mu, sd = fa.standardise(Xh)
    t0 = time.time()
    Nn0 = X.shape[1]
    fold = infer.Fold(Z, mask, RANKS, LAMS, [k for k in KS if k < Nn0 - 6], hist_groups, seed=rng_seed)
    tune_t = time.time() - t0
    Zt = (X[test_idx] - mu) / sd                      # n_test x N standardised, complete
    Nn = X.shape[1]
    cmask = mask.sum(1) == Nn
    reps = []
    for name, T in Treps:
        rng = np.random.default_rng(rng_seed * 7919 + zlib.crc32(name.encode()) % 100000)
        Cp = np.array([j for j in range(Nn) if j not in set(T)])
        ks = sorted(set([k for k in KS if k <= len(Cp)] + [len(Cp)]))   # the last k is the whole pool C\\T
        orders = {}
        orders['greedyA'] = design.order_greedy_A(fold.W, fold.psi, Cp, T)
        orders['highvar'] = design.order_highvar(fold.W, fold.psi, Cp)
        orders['qr'] = design.order_qr(fold.Zc, Cp)
        Zr = Z[cmask] if cmask.sum() >= 40 else fold.Zc
        orders['wrapper'] = design.order_wrapper(Zr, Cp, T, fold.folds[cmask] if cmask.sum() >= 40 else fold.folds)
        sets = []
        for sel in SELECTORS:
            if sel == 'random':
                for d in range(N_DRAWS):
                    o = design.order_random(Cp, rng)
                    for k in ks: sets.append(('random', d, k, np.array(o[:k])))
            else:
                for k in ks: sets.append((sel, 0, k, np.array(orders[sel][:k])))
        pred = np.zeros((len(sets), len(infer.ARMS), len(test_idx), len(T)), np.float32)
        psd = np.zeros((len(sets), len(T)), np.float32)
        for si, (sel, d, k, S) in enumerate(sets):
            out, sdp = fold.predict(S, T, Zt[:, S])
            for ai, a in enumerate(infer.ARMS): pred[si, ai] = out[a]
            psd[si] = sdp
        law = law_pred(fold.W, fold.psi, T, Cp, ks, orders['greedyA'], rng)
        reps.append(dict(name=name, T=T, sets=[(s[0], s[1], s[2]) for s in sets], pred=pred, psd=psd, law=law,
                         orders={k: list(map(int, v)) for k, v in orders.items()}))
    return dict(rank_k=fold.rank_k, lam_k=fold.lam_k, r_design=fold.r_design, lam_design=fold.lam_design, cv_fa=fold.cv_fa, cv_si=fold.cv_si, cv_n=fold.cv_n, W=fold.W, psi=fold.psi, mu=mu, sd=sd, truth=Zt[:, :].astype(np.float32),
                reps=reps, tune_time=tune_t, n_hist=Xh.shape[0], hist_density=float((~np.isnan(Xh)).mean()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--matrix', required=True); ap.add_argument('--split', default='family')
    ap.add_argument('--reps', type=int, default=10); ap.add_argument('--tcat', action='store_true')
    ap.add_argument('--out', required=True); ap.add_argument('--shard', default='0/1')
    ap.add_argument('--max-folds', type=int, default=0)
    ap.add_argument('--pack', type=int, default=0, help='pack groups with fewer than PACK models (history rows) into shared folds of >= PACK models; the packed fold is the cluster')
    ap.add_argument('--max-hist', type=int, default=0, help='history rows of a fold: seeded random subset of at most MAX_HIST rows (tuning cost grows with the history)')
    ap.add_argument('--max-test', type=int, default=0, help='at most MAX_TEST complete test models per fold (seeded random subset)')
    ap.add_argument('--mask-frac', type=float, default=0.0); ap.add_argument('--mask-mode', default='random', choices=['random', 'score'])
    a = ap.parse_args()
    X, meta = load_matrix(a.matrix)
    cols = list(X.columns)
    base = a.matrix.split(':')[-1]
    if base == 'helm_mmlu':
        types = data.helm_subject_types(cols)
    elif base == 'lite28' or base.startswith('olb'):
        types = data.llm_column_types(base, cols)
    else:
        TT = data.mteb_task_types(); types = [data.task_type(TT, c) for c in cols]
    Xv = X.values
    complete = ~np.isnan(Xv).any(1)
    Treps = make_T_reps(cols, a.reps, a.tcat, types)
    fam = meta['family'].values
    if a.split == 'temporal':
        # time-forward folds: test models (complete, dated) in 5 date quantile blocks; fold b>=1 trains on every model dated before block b
        dt = pd.to_datetime(meta['date']).values
        ok = complete & ~pd.isnull(dt)
        order = np.where(ok)[0][np.argsort(dt[ok])]
        blocks = np.array_split(order, 5)
        folds = []
        for b in range(1, 5):
            t0 = dt[blocks[b]].min()
            hist = np.where(~pd.isnull(dt) & (dt < t0))[0]
            folds.append((f'T{b}', blocks[b], hist))
        g = fam
    else:
        g = groups_of(meta, a.split)
        if a.pack:
            g = pack_groups(g, a.pack)
        folds = [(grp, np.where(complete & (g == grp))[0], np.where(g != grp)[0]) for grp in sorted(set(g[complete]))]
    if a.max_test:
        folds = [(grp, t if len(t) <= a.max_test else np.sort(np.random.default_rng(zlib.crc32(str(grp).encode())).choice(t, a.max_test, replace=False)), h)
                 for grp, t, h in folds]
    si, sn = map(int, a.shard.split('/'))
    os.makedirs(a.out, exist_ok=True)
    for gi, (grp, test_idx, hist_idx) in enumerate(folds):
        if gi % sn != si: continue
        if a.max_folds and gi >= a.max_folds: break
        fn = os.path.join(a.out, f'fold_{gi:04d}.pkl')
        if os.path.exists(fn): continue
        t = time.time()
        if a.max_hist and len(hist_idx) > a.max_hist:
            hist_idx = np.sort(np.random.default_rng(zlib.crc32(('hist' + str(grp)).encode())).choice(hist_idx, a.max_hist, replace=False))
        res = run_fold(Xv, g[hist_idx], hist_idx, test_idx, Treps, gi, dict(frac=a.mask_frac, mode=a.mask_mode))
        res.update(group=grp, test_models=list(X.index[test_idx]), test_family=list(fam[test_idx]), cols=cols, T_names=[n for n, _ in Treps])
        pickle.dump(res, open(fn + '.tmp', 'wb')); os.replace(fn + '.tmp', fn)
        print(f'fold {gi} {grp} n_test={len(test_idx)} hist={len(hist_idx)} r_design={res["r_design"]} lam_design={res["lam_design"]:.2f} rank_k={list(res["rank_k"].values())} '
              f'tune={res["tune_time"]:.1f}s total={time.time()-t:.1f}s', flush=True)


if __name__ == '__main__':
    main()
