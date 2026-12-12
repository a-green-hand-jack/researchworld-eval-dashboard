"""Setting B: the sparse MTEB matrix with the availability constraint.

History rows (training models) carry missing entries; a test model has its own observed task set O.  Everything the
study fits (standardisation, rank, factor model, completion for the baselines, costs, coverage) uses history rows only.
For each test model: the target set T_i is fixed before any selector runs and is never selectable (standard mode: a random
25% of O; group mode: the observed tasks of one task type); candidates are O \\ T_i (the selection is restricted to what the
model actually has); predictions and errors are only for T_i (observed entries only; no target imputation is scored).
"""
import numpy as np
from scipy.stats import rankdata
from fa import FA, greedy_fa
import methods as mt

KS_DEFAULT = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 25, 30, 40]
RANKS_B = [1, 2, 3, 4, 6, 8, 12]


def choose_rank_sparse(Xh, ranks, folds=3, seed=0, iters=100):
    """Held-out marginal log-likelihood of the observed entries of held-out history rows (K-fold over history models)."""
    M = Xh.shape[0]
    parts = np.array_split(np.random.default_rng(seed).permutation(M), folds)
    ll = {r: 0.0 for r in ranks}
    for f in range(folds):
        te = parts[f]; tr = np.concatenate([parts[g] for g in range(folds) if g != f])
        for r in ranks:
            fa = FA(r, iters=iters).fit(Xh[tr])
            ll[r] += fa.loglik(Xh[te]).sum() / len(te)
    ll = {r: v / folds for r, v in ll.items()}
    return max(ll, key=ll.get), ll


class MaskedSoft:
    """soft-impute with a missing-data mask (Mazumder-Hastie-Tibshirani 2010): iterated SVD soft-thresholding; lambda by a
    10% validation mask of observed history entries; new rows folded in by the row ridge subproblem."""
    def __init__(self, Xh, lams=(0.01, 0.02, 0.04, 0.08, 0.15, 0.3), iters=120, seed=0):
        obs = ~np.isnan(Xh)
        X0 = np.where(obs, Xh, 0.0)
        d0 = np.linalg.svd(X0, compute_uv=False)[0]
        rng = np.random.default_rng(seed)
        val = obs & (rng.random(obs.shape) < 0.1)
        best, bl = np.inf, lams[0]
        for l in lams:
            Z = self._fit(np.where(val, 0.0, X0), obs & ~val, l * d0, iters)[0]
            e = ((Z - X0)[val] ** 2).mean()
            if e < best: best, bl = e, l
        self.lam = bl * d0
        Z, U, d, Vt = self._fit(X0, obs, self.lam, iters)
        self.Zc = np.where(obs, X0, Z)                       # completed history
        self.B = Vt.T * np.sqrt(np.maximum(d, 0))           # (N, r') with d already thresholded
        keep = np.sqrt(np.maximum(d, 0)) > 1e-8
        self.B = self.B[:, keep]
        self.rank = int(keep.sum())

    @staticmethod
    def _fit(X0, obs, lam, iters):
        Z = np.zeros_like(X0)
        for _ in range(iters):
            U, d, Vt = np.linalg.svd(np.where(obs, X0, Z), full_matrices=False)
            d = np.maximum(d - lam, 0)
            Zn = (U * d) @ Vt
            done = np.linalg.norm(Zn - Z) < 1e-4 * max(np.linalg.norm(Z), 1.0)
            Z = Zn
            if done: break
        return Z, U, d, Vt

    def predict(self, xs, S, T):
        BS = self.B[S]
        a = np.linalg.solve(BS.T @ BS + self.lam * np.eye(BS.shape[1]), BS.T @ xs)
        return self.B[T] @ a


def ridge_predict(Zc, Xh, S, xs, T, alphas=(0.01, 0.1, 1, 3, 10, 30, 100, 300)):
    """Per-target ridge from the S features (history completed by soft-impute) to the target, trained on the history rows
    where the target is observed; alpha by the leave-one-out shortcut."""
    out = np.zeros(len(T))
    F_all = Zc[:, S]
    for ti, j in enumerate(T):
        rows = ~np.isnan(Xh[:, j])
        F, y = F_all[rows], Xh[rows, j]
        fm, ym = F.mean(0), y.mean()
        U, s, Vt = np.linalg.svd(F - fm, full_matrices=False)
        yc = y - ym
        Uy = U.T @ yc
        best, ba = np.inf, 1.0
        for a in alphas:
            dd = s ** 2 / (s ** 2 + a)
            h = ((U ** 2) * dd).sum(1) + 1.0 / len(y)
            r = (yc - U @ (dd * Uy)) / (1 - h)
            e = (r ** 2).mean()
            if e < best: best, ba = e, a
        b = Vt.T @ ((s / (s ** 2 + ba)) * Uy)
        out[ti] = ym + (xs - fm) @ b
    return out


def metrics_sparse(P, Y, Xh, T, sd, q75, fvar=None):
    E = P - Y
    out = dict(mse_std=float((E ** 2).mean()), mae_std=float(np.abs(E).mean()), mse_raw=float(((E * sd[T]) ** 2).mean()))
    if len(T) >= 3:
        rp, ry = rankdata(P), rankdata(Y)
        rp = rp - rp.mean(); ry = ry - ry.mean()
        out['spearman'] = float((rp * ry).sum() / (np.sqrt((rp ** 2).sum() * (ry ** 2).sum()) + 1e-12))
    else:
        out['spearman'] = np.nan
    H = Xh[:, T]
    valid = ~np.isnan(H)
    tb = Y[None] > H; pb = P[None] > H
    out['pair_acc'] = float(((tb == pb) & valid).sum() / max(valid.sum(), 1))
    ty, tp = Y > q75[T], P > q75[T]
    out['tq_tp'] = float((ty & tp).sum()); out['tq_fp'] = float((~ty & tp).sum()); out['tq_fn'] = float((ty & ~tp).sum())
    t10y = (H > Y[None]).sum(0) < 10; t10p = (H > P[None]).sum(0) < 10
    out['t10_tp'] = float((t10y & t10p).sum()); out['t10_fp'] = float((~t10y & t10p).sum()); out['t10_fn'] = float((t10y & ~t10p).sum())
    if fvar is not None:
        out['cover90'] = float((np.abs(E) / np.sqrt(fvar) <= 1.6449).mean())
        out['width90'] = float(2 * 1.6449 * np.sqrt(fvar).mean())
    return out


def run_split_sparse(X, cost, itr, ite, cover, types, rng, ks=None, D_random=3, mode='standard', group_list=None,
                     min_obs=40, min_hist=15, split_id='', sel_list=None, fa_ranks=RANKS_B, rank=None, max_test=None):
    N = X.shape[1]
    Xh_raw, Xt_raw = X[itr], X[ite]
    mu, sd = np.nanmean(Xh_raw, 0), np.nanstd(Xh_raw, 0) + 1e-9
    nh = (~np.isnan(Xh_raw)).sum(0)
    col_ok = nh >= min_hist
    Xh, Xt = (Xh_raw - mu) / sd, (Xt_raw - mu) / sd
    q75 = np.nanquantile(Xh, 0.75, axis=0)
    if rank is None:
        r, ll = choose_rank_sparse(Xh, fa_ranks, seed=int(rng.integers(1 << 30)))
    else:
        r, ll = rank, {}
    fa = FA(r, iters=150).fit(Xh)
    ms = MaskedSoft(Xh, seed=int(rng.integers(1 << 30)))
    Zc = ms.Zc
    ev = np.clip(np.linalg.eigvalsh(np.corrcoef(Zc, rowvar=False)), 0, None)
    pr = float(ev.sum() ** 2 / (ev ** 2).sum())
    hc = cost[itr]
    tcost = np.nanmedian(hc, axis=0)
    tcost = np.where(np.isfinite(tcost), tcost, np.nanmedian(tcost))
    varh = np.nanvar(Xh_raw, 0)
    kall = KS_DEFAULT if ks is None else ks
    want = (lambda s: True) if sel_list is None else (lambda s: s in sel_list)
    rows = []
    nte = 0
    order_models = list(range(len(ite)))
    if max_test and len(order_models) > max_test:
        order_models = sorted(rng.choice(order_models, max_test, replace=False).tolist())
    groups = [None] if mode == 'standard' else (group_list or sorted(set(types)))
    for ii in order_models:
        xo = Xt[ii]
        O = np.where(~np.isnan(xo) & col_ok)[0]
        if len(O) < min_obs: continue
        nte += 1
        for g in groups:
            if g is None:
                T = np.sort(rng.choice(O, int(round(0.25 * len(O))), replace=False))
                cand = np.setdiff1d(O, T)
                Wt = None
            else:
                T = O[types[O] == g]; cand = O[types[O] != g]
                if len(T) < 3 or len(cand) < min_obs // 2: continue
                Wt = fa.Lam[T].T @ fa.Lam[T]
            ks_i = [k for k in kall if k <= len(cand) // 2]
            kmax = max(ks_i)
            sets = {}
            def add(name, k, S): sets.setdefault(name, {}).setdefault(k, []).append([int(s) for s in S])
            if want('random'):
                for k in ks_i:
                    for _ in range(D_random): add('random', k, rng.choice(cand, k, replace=False))
            if want('covered'):
                o = cand[np.argsort(-cover[cand], kind='stable')]
                for k in ks_i: add('covered', k, o[:k])
            if want('maxvar'):
                o = cand[np.argsort(-varh[cand], kind='stable')]
                for k in ks_i: add('maxvar', k, o[:k])
            if want('greedyA'):
                o = greedy_fa(fa.Lam, fa.psi, kmax, cand, W=Wt, criterion='A')
                for k in ks_i: add('greedyA', k, o[:k])
            if g is not None and want('greedyA_blind'):
                o = greedy_fa(fa.Lam, fa.psi, kmax, cand, W=None, criterion='A')
                for k in ks_i: add('greedyA_blind', k, o[:k])
            if g is None and want('greedyA_cost'):
                o = greedy_fa(fa.Lam, fa.psi, min(30, len(cand) // 2), cand, W=Wt, cost=tcost, criterion='A')
                for k in range(1, len(o) + 1): add('greedyA_cost', k, o[:k])
            add('none', 0, []); add('all', len(cand), cand)
            for sname, byk in sets.items():
                if sname == 'none': infs = ['mean']
                elif sname == 'all': infs = ['fa', 'ridge', 'softimpute']
                elif sname in ('random', 'greedyA'): infs = ['fa', 'ridge', 'softimpute']
                else: infs = ['fa']
                for k, lst in byk.items():
                    for iname in infs:
                        if sname == 'greedyA_cost' and iname != 'fa': continue
                        acc = None
                        for S in lst:
                            if iname == 'mean':
                                P = np.zeros(len(T)); fv = None
                            elif iname == 'fa':
                                P, V = fa.predict(xo[S], S, T); P = P - 0.0; fv = V
                            elif iname == 'ridge':
                                P = ridge_predict(Zc, Xh, S, xo[S], T); fv = None
                            else:
                                P = ms.predict(xo[S], S, T); fv = None
                            m = metrics_sparse(P, xo[T], Xh, T, sd, q75, fv)
                            acc = m if acc is None else {a: acc[a] + m[a] for a in m}
                        nd = len(lst)
                        rec = {a: b / nd for a, b in acc.items()}
                        if iname == 'fa':
                            ev_ = np.sort(np.linalg.eigvalsh(fa.Lam[T].T @ fa.Lam[T]))[::-1]
                            rec['bound_mse'] = float((fa.psi[T].sum() + ev_[k:].sum()) / len(T))
                            rec['pred_mse_corr'] = float(fa.expected_sq_error(lst[0], T) / len(T) + fa.psi[T].mean() * r * (k + len(T) - r) / (len(itr) * len(T)))
                        rec.update(model=int(ite[ii]), selector=sname, inference=iname, k=k, n_draws=nd,
                                   cost_total=float(tcost[cand].sum()), cost=float(np.mean([tcost[S].sum() for S in lst])),
                                   pred_mse_fa=(fa.expected_sq_error(lst[0], T) / len(T) if iname == 'fa' else np.nan),
                                   split=split_id, rank=r, pr=pr, group='' if g is None else g, mode=mode,
                                   n_obs=len(O), n_targets=len(T), n_cand=len(cand))
                        rows.append(rec)
    import pandas as pd
    out = pd.DataFrame(rows)
    info = dict(split=split_id, rank=r, pr=pr, ll=ll, soft_lam=float(ms.lam), soft_rank=ms.rank,
                lam_eigs=np.sort(np.linalg.eigvalsh(fa.Lam @ fa.Lam.T))[::-1][:12].tolist(), psi_mean=float(fa.psi.mean()),
                M_hist=len(itr), n_test=nte, n_cols=int(col_ok.sum()))
    return out, info
