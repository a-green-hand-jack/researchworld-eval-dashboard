"""One train/test split of the cold-start experiment on a fully observed score matrix (setting A and the LLM matrix).

History = rows idx_tr (all fits, tuning, rank choice, selection, cost estimates use only these); test = rows idx_te.
For each selector and k, the selected set S is applied to every test model; the inference methods predict the targets
T (default: all benchmarks not in S) and are scored against the held-out scores.
"""
import numpy as np, pandas as pd
from scipy.stats import rankdata
import methods as mt
from fa import FA, greedy_fa

KS_DEFAULT = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 25, 30, 40]
ALL_INF = ['fa', 'ridge', 'avgz', 'knn', 'softimpute', 'svdimpute']
SEL_ALL_INF = {'random', 'greedyA', 'greedy_ridge'}        # selectors evaluated with every inference method
SEL_CHEAP_INF = ['fa', 'ridge']                            # other selectors: ours + ridge
RANKS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16]


def metrics_block(P, Y, Xh, Tm, sd, hist_q75, fvar=None):
    """P, Y: (n, N) standardised predictions / truth; Tm: target index array.  Returns dict of per-model arrays."""
    n = P.shape[0]
    E = P[:, Tm] - Y[:, Tm]
    out = dict(mse_std=(E ** 2).mean(1), mae_std=np.abs(E).mean(1), mse_raw=((E * sd[Tm]) ** 2).mean(1))
    # within-model ranking of the target benchmarks (standardised units)
    rp, ry = rankdata(P[:, Tm], axis=1), rankdata(Y[:, Tm], axis=1)
    rp -= rp.mean(1, keepdims=True); ry -= ry.mean(1, keepdims=True)
    out['spearman'] = (rp * ry).sum(1) / (np.sqrt((rp ** 2).sum(1) * (ry ** 2).sum(1)) + 1e-12)
    # which history models does the new model beat, per target
    H = Xh[:, Tm]                                           # (Mh, T)
    tb = Y[:, None, Tm] > H[None]                           # (n, Mh, T)
    pb = P[:, None, Tm] > H[None]
    out['pair_acc'] = (tb == pb).mean((1, 2))
    # top-quartile membership (above the history 75th percentile): TP, FP, FN counts
    ty, tp = Y[:, Tm] > hist_q75[Tm], P[:, Tm] > hist_q75[Tm]
    out['tq_tp'] = (ty & tp).sum(1); out['tq_fp'] = (~ty & tp).sum(1); out['tq_fn'] = (ty & ~tp).sum(1)
    # top-10 inclusion: among the history models, fewer than 10 score above the value (TP/FP/FN counts over targets)
    t10y = (H[None] > Y[:, None, Tm]).sum(1) < 10
    t10p = (H[None] > P[:, None, Tm]).sum(1) < 10
    out['t10_tp'] = (t10y & t10p).sum(1); out['t10_fp'] = (~t10y & t10p).sum(1); out['t10_fn'] = (t10y & ~t10p).sum(1)
    if fvar is not None:
        z = np.abs(E) / np.sqrt(fvar[:, Tm]) if fvar.ndim == 2 else np.abs(E) / np.sqrt(fvar[Tm])
        out['cover90'] = (z <= 1.6449).mean(1)
        out['width90'] = np.full(n, 2 * 1.6449 * np.sqrt(fvar[Tm]).mean() if fvar.ndim == 1 else 0.0)
    return out


def run_split(X, itr, ite, meta, cost, rng, ks=None, D_random=5, sel_list=None, inf_list=None, T_fixed=None, cand=None,
              rank=None, split_id='', do_oracle=False, W_target=False, fa_ranks=RANKS, want_ref=True, psi_floor=0.05):
    """X: raw (M, N) matrix; meta: dict with 'cover' (per-benchmark global coverage fraction) and 'names'."""
    M, N = X.shape
    Xh_raw, Xt_raw = X[itr], X[ite]
    mu, sd = Xh_raw.mean(0), Xh_raw.std(0) + 1e-9
    Xh, Xt = (Xh_raw - mu) / sd, (Xt_raw - mu) / sd
    q75 = np.quantile(Xh, 0.75, axis=0)
    cand = np.arange(N) if cand is None else np.asarray(cand)
    ks = [k for k in (KS_DEFAULT if ks is None else ks) if k <= len(cand) - (1 if T_fixed is None else 0)]
    if T_fixed is not None: cand = np.setdiff1d(cand, T_fixed)
    hist_cost = cost[itr] if cost.ndim == 2 else cost
    tcost = np.nanmedian(hist_cost, axis=0) if hist_cost.ndim == 2 else hist_cost
    tcost = np.where(np.isfinite(tcost), tcost, np.nanmedian(tcost))
    # ---- history-side model fit: rank by held-out likelihood on history rows only
    if rank is None:
        r, ll = mt.choose_rank_fa(Xh, [q for q in fa_ranks if q < min(Xh.shape) // 2], seed=int(rng.integers(1 << 30)), psi_floor=psi_floor)
    else:
        r, ll = rank, {}
    fa = FA(r, psi_floor=psi_floor).fit(Xh)
    pr = mt.participation_ratio(Xh)
    rk_eff, s2_mp, edge_mp = mt.mp_rank_eff(Xh)
    Wt = None
    if T_fixed is not None and W_target:
        Wt = fa.Lam[T_fixed].T @ fa.Lam[T_fixed]
    kmax = max(ks)
    # ---- selectors -> {name: {k: [sets]}}
    sets = {}
    def add(name, k, S): sets.setdefault(name, {}).setdefault(k, []).append(list(map(int, S)))
    want = (lambda s: True) if sel_list is None else (lambda s: s in sel_list)
    if want('random'):
        for k in ks:
            for _ in range(D_random):
                add('random', k, mt.sel_random(N, k, rng, cand))
    if want('covered'):
        o = mt.sel_by_score(meta['cover'], kmax, cand)
        for k in ks: add('covered', k, o[:k])
    if want('maxvar'):
        o = mt.sel_by_score(Xh_raw.var(0), kmax, cand)
        for k in ks: add('maxvar', k, o[:k])
    if want('central'):
        o = mt.sel_centrality_order(Xh, cand)
        for k in ks: add('central', k, o[:k])
    if want('kmedoids'):
        for k in ks: add('kmedoids', k, mt.sel_kmedoids(Xh, k, cand))
    if want('hier'):
        for k in ks: add('hier', k, mt.sel_hier(Xh, k, cand))
    if want('pivqr'):
        o = mt.sel_pivoted_qr(Xh, cand)
        for k in ks: add('pivqr', k, o[:k])
    if want('leverage'):
        o = mt.sel_leverage_order(Xh, r, cand)
        for k in ks: add('leverage', k, o[:k])
    if want('greedy_ridge'):
        o = mt.sel_greedy_ridge(Xh, kmax, cand)
        for k in ks: add('greedy_ridge', k, o[:k])
    if want('greedyA'):
        o = greedy_fa(fa.Lam, fa.psi, kmax, cand, W=Wt, criterion='A')
        for k in ks: add('greedyA', k, o[:k])
    if want('greedyA_blind'):
        o = greedy_fa(fa.Lam, fa.psi, kmax, cand, W=None, criterion='A')
        for k in ks: add('greedyA_blind', k, o[:k])
    if want('greedyD'):
        o = greedy_fa(fa.Lam, fa.psi, kmax, cand, criterion='D')
        for k in ks: add('greedyD', k, o[:k])
    if want('greedyExact') and T_fixed is None:
        o = greedy_fa(fa.Lam, fa.psi, kmax, cand, criterion='exact')
        for k in ks: add('greedyExact', k, o[:k])
    if want('greedyA_cost'):
        o = greedy_fa(fa.Lam, fa.psi, max(kmax, 30), cand, W=Wt, cost=tcost, criterion='A')
        for k in sorted(set(ks) | set(range(1, 31))): add('greedyA_cost', k, o[:k])
    if want('oracle'):
        # NOT a competitor: chosen with the test rows' scores (upper bound on what selection could give)
        S = []
        for _ in range(kmax):
            best, bj = np.inf, None
            for j in cand:
                if j in S: continue
                Sj = S + [j]
                Tm = [t for t in range(N) if t not in Sj]
                P = fa.predict_many(Xt[:, Sj], Sj)[0]
                e = ((P[:, Tm] - Xt[:, Tm]) ** 2).mean()
                if e < best: best, bj = e, j
            S.append(bj)
        for k in ks: add('oracle', k, S[:k])
    # reference rows: k=0 (history mean) and k=|cand| (all candidate benchmarks observed = empirical floor, three imputers)
    if want_ref:
        add('none', 0, []); add('all', len(cand), cand)
    # ---- cross-fitted history residuals for the greedy sets (split-conformal calibration, H4): 5-fold over history models,
    # factor model refit on the other folds at the selected rank (standardisation shared, documented)
    cf = {}
    if want('greedyA') and 'greedyA' in sets and T_fixed is not None:
        parts = np.array_split(np.random.default_rng(int(rng.integers(1 << 30))).permutation(len(itr)), 5)
        fits = [FA(r, psi_floor=psi_floor).fit(Xh[np.concatenate([parts[g] for g in range(5) if g != f])]) for f in range(5)]
        for k, lst in sets['greedyA'].items():
            S = lst[0]; pm_, ae = [], []
            for f in range(5):
                P_ = fits[f].predict_many(Xh[parts[f]][:, S], S)[0]
                E_ = P_[:, T_fixed] - Xh[parts[f]][:, T_fixed]
                pm_.append((E_ ** 2).mean(1)); ae.append(np.abs(E_).ravel())
            pm_ = np.concatenate(pm_); ae = np.concatenate(ae)
            cf[k] = dict(q90=float(np.quantile(ae, 0.9)), hist_mse=pm_.tolist())
    # ---- evaluate
    rows = []
    for sname, byk in sets.items():
        infs = (inf_list if inf_list is not None else (ALL_INF if sname in SEL_ALL_INF else SEL_CHEAP_INF))
        if sname == 'none': infs = ['mean']
        if sname == 'all': infs = ['fa', 'ridge', 'forest']
        for k, lst in byk.items():
            if sname not in ('greedyA_cost', 'none', 'all') and k not in ks:
                continue
            for iname in infs:
                if iname not in ('fa', 'ridge') and sname == 'greedyA_cost':
                    continue
                acc = None
                for S in lst:
                    Tm = np.array([t for t in range(N) if t not in S]) if T_fixed is None else np.asarray(T_fixed)
                    if iname == 'fa':
                        P, V = fa.predict_many(Xt[:, S], S)
                        fv = V
                    else:
                        P = mt.build_inferer(iname, Xh, S, fa).predict(Xt[:, S]); fv = None
                    m = metrics_block(P, Xt, Xh, Tm, sd, q75, fv)
                    if iname == 'fa' and sname == 'greedyA' and k in cf:
                        m['cover90_conf'] = (np.abs(P[:, Tm] - Xt[:, Tm]) <= cf[k]['q90']).mean(1)
                    m = {a: np.asarray(b, float) for a, b in m.items()}
                    acc = m if acc is None else {a: acc[a] + m[a] for a in m}
                nd = len(lst)
                S0 = lst[0]; Tm0 = np.array([t for t in range(N) if t not in S0]) if T_fixed is None else np.asarray(T_fixed)
                pred_mse = fa.expected_sq_error(S0, Tm0) / len(Tm0) if iname == 'fa' else np.nan
                if iname == 'fa':
                    ev_ = np.sort(np.linalg.eigvalsh(fa.Lam[Tm0].T @ fa.Lam[Tm0]))[::-1]
                    bound_mse = (fa.psi[Tm0].sum() + ev_[len(S0):].sum()) / len(Tm0)
                    pred_corr = pred_mse + fa.psi[Tm0].mean() * r * (len(S0) + len(Tm0) - r) / (len(itr) * len(Tm0))
                else:
                    bound_mse = pred_corr = np.nan
                df = pd.DataFrame({a: b / nd for a, b in acc.items()})
                df['model'] = np.asarray(ite); df['selector'] = sname; df['inference'] = iname; df['k'] = k
                df['n_draws'] = nd; df['cost_total'] = float(tcost[cand].sum()); df['cost'] = float(np.mean([tcost[S].sum() for S in lst])); df['pred_mse_fa'] = pred_mse; df['bound_mse'] = bound_mse; df['pred_mse_corr'] = pred_corr
                df['split'] = split_id; df['rank'] = r; df['pr'] = pr
                rows.append(df)
    out = pd.concat(rows, ignore_index=True)
    info = dict(split=split_id, rank=r, pr=pr, ll=ll, lam_eigs=np.sort(np.linalg.eigvalsh(fa.Lam @ fa.Lam.T))[::-1][:12].tolist(),
                psi_mean=float(fa.psi.mean()), M_hist=len(itr), cf=cf, n_test=len(ite), rank_eff_mp=rk_eff, sigma2_mp=s2_mp, edge_mp=edge_mp)
    return out, info


def floor_split(X, itr, ite, seed=0):
    """Model-agnostic empirical floor: each benchmark predicted from ALL other N-1 (best of ridge / forest by history CV),
    plus the k=0 reference (history mean).  Returns per-model mean squared error over benchmarks (standardised)."""
    Xh_raw, Xt_raw = X[itr], X[ite]
    mu, sd = Xh_raw.mean(0), Xh_raw.std(0) + 1e-9
    Xh, Xt = (Xh_raw - mu) / sd, (Xt_raw - mu) / sd
    N = X.shape[1]
    E_ridge = np.zeros((len(ite), N)); E_mean = (Xt ** 2)
    alphas = np.array([0.1, 1, 3, 10, 30, 100, 300])
    for j in range(N):
        o = [t for t in range(N) if t != j]
        Xc, y = Xh[:, o], Xh[:, j]
        U, s, Vt = np.linalg.svd(Xc, full_matrices=False)
        best, ba = np.inf, 1
        for a in alphas:
            d = s ** 2 / (s ** 2 + a); H = (U * d) @ U.T
            e = (((y - H @ y) / (1 - np.diag(H))) ** 2).mean()
            if e < best: best, ba = e, a
        b = Vt.T @ ((s / (s ** 2 + ba)) * (U.T @ y))
        E_ridge[:, j] = (Xt[:, o] @ b - Xt[:, j]) ** 2
    return pd.DataFrame({'model': np.asarray(ite), 'floor_ridge_mse': E_ridge.mean(1), 'mean_mse': E_mean.mean(1)})
