"""Experiment engine: one outer fold = (train history, test models, T fold) -> sufficient statistics for all (selector, predictor, k)."""
import numpy as np, time, hashlib
from lib import *

SELECTORS = ['random', 'stratified', 'maxvar', 'qr', 'greedyA', 'greedyMI', 'wrapper']
PREDICTORS = ['meanshift', 'meanreg', 'ridge', 'knn', 'softimpute', 'factor']
LEVELS = [0.5, 0.8, 0.9, 0.95]
from scipy.stats import norm
QZ = norm.ppf(0.5 + np.array(LEVELS) / 2)

def seed_of(*key):
    return int(hashlib.sha256('|'.join(map(str, key)).encode()).hexdigest()[:8], 16)

class Outer:
    """T-independent part of an outer fold: history Ztr (NaN allowed, standardised on itself), inner split, fitted FA / Soft-Impute models."""
    def __init__(self, Ztr, key, ranks=(1, 2, 3, 4, 6, 8, 12, 16, 24, 32), si_lams=(0.3, 1.0, 3.0), n_val_frac=0.25, fa_iters=150, max_rank=32, Zclean=None, cap_rank_by_n=False):
        """Zclean (second grid only): unperturbed version of the history rows (same standardisation); the inner validation rows are chosen among ITS complete rows and used
        (clean) for tuning only, while every model is fitted on the perturbed Ztr. Default None = main grid (validation rows are rows of Ztr)."""
        self.Ztr, self.key = Ztr, key; Zval_src = Ztr if Zclean is None else Zclean
        rng = np.random.default_rng(seed_of(*key, 'val'))
        n, p = Ztr.shape; cc = np.where(~np.isnan(Zval_src).any(1))[0]
        nv = max(10, int(n_val_frac * len(cc))); self.val = rng.choice(cc, min(nv, len(cc) // 2), replace=False)
        self.itr = np.setdiff1d(np.arange(n), self.val); self.Zval = Zval_src[self.val]; assert len(self.val) >= 5
        self.ranks = [r for r in ranks if r <= max_rank and r < p // 2 and (not cap_rank_by_n or r <= len(self.itr) // 2)]
        t0 = time.time()
        self.fa_in = {r: FA(r, iters=fa_iters).fit(Ztr[self.itr]) for r in self.ranks}
        self.fa_full = {r: FA(r, iters=fa_iters).fit(Ztr) for r in self.ranks}
        self.ll = {r: float(self.fa_in[r].loglik(self.Zval).mean()) for r in self.ranks}
        self.r_ll = max(self.ll, key=self.ll.get)
        self.si_in = {l: soft_impute_fit(Ztr[self.itr], l * np.sqrt(len(self.itr))) for l in si_lams}
        self.si_full = {l: soft_impute_fit(Ztr, l * np.sqrt(len(Ztr))) for l in si_lams}
        self.Sig_design = self.fa_full[self.r_ll].cov()
        Sp, self.mu_emp = pairwise_cov(Ztr[self.itr]); self.Semp = psd_project(Sp)
        self.fit_time = time.time() - t0

class Fold:
    """Outer fold + a fixed target set T (candidates C = P \\ T); Zte = complete test rows over all P columns."""
    def __init__(self, outer, Zte, C, T, groups, raw_sd):
        self.o = outer; self.Ztr = outer.Ztr; self.Zte, self.C, self.T, self.groups, self.raw_sd = Zte, list(C), list(T), groups, raw_sd
        self.val, self.ranks, self.fa_in, self.fa_full = outer.val, outer.ranks, outer.fa_in, outer.fa_full
        self.si_in, self.si_full, self.r_ll, self.Sig_design = outer.si_in, outer.si_full, outer.r_ll, outer.Sig_design
        self.Semp, self.mu_emp, self.key = outer.Semp, outer.mu_emp, outer.key

    # ---- selection
    def select(self, name, k, rng=None):
        C, T = self.C, self.T
        if name == 'random': return select_random(rng, C, k)
        if name == 'stratified': return select_stratified(rng, C, k, self.groups)
        if name == 'maxvar': return select_maxvar(self.raw_sd, C, k)
        if name == 'qr':
            Zi = self.fa_full[self.r_ll]; X = np.where(np.isnan(self.Ztr), Zi.mu, self.Ztr)  # mean-imputed (fa mu)
            return select_qr(X - X.mean(0), C, k)
        if name == 'greedyA': return greedy_select(self.Sig_design, C, T, k, 'A')
        if name == 'greedyMI': return greedy_select(self.Sig_design, C, T, k, 'MI')
        if name == 'wrapper': return select_wrapper(self.Semp, self.mu_emp, self.o.Zval, C, T, k)
        raise ValueError(name)

    # ---- prediction (returns pred (n_test x |T|), optional var)
    def predict(self, name, S, want_var=False):
        T = self.T; Zs = self.Zte[:, S]
        if name == 'meanshift': return pred_meanshift(self.Ztr, S, T, Zs), None
        if name == 'meanreg': return pred_meanreg(self.Ztr, S, T, Zs), None
        if name == 'ridge':
            P = pred_ridge(self.Ztr, S, T, Zs); return (P if P is not None else np.zeros((len(Zs), len(T)))), None
        if name == 'knn': return pred_knn(self.Ztr, S, T, Zs), None
        Zv = self.o.Zval
        if name == 'factor':
            best = (np.inf, None)
            for r in self.ranks:
                P = self.fa_in[r].predict(Zv[:, S], S, T)
                e = np.mean((P - Zv[:, T]) ** 2)
                if e < best[0]: best = (e, r)
            self.last_r = best[1]
            m = self.fa_full[best[1]]
            return m.predict(Zs, S, T, want_var) if want_var else (m.predict(Zs, S, T), None)
        if name == 'softimpute':
            best = (np.inf, None)
            for l, mdl in self.si_in.items():
                for rg in (0.1, 1.0, 10.0):
                    P = softimpute_foldin(mdl, S, T, Zv[:, S], rg * len(S) / 10)
                    e = np.mean((P - Zv[:, T]) ** 2)
                    if e < best[0]: best = (e, (l, rg))
            l, rg = best[1]
            return softimpute_foldin(self.si_full[l], S, T, Zs, rg * len(S) / 10), None
        raise ValueError(name)

def kgrid(nC, ks):
    return sorted(set([k for k in ks if k < nC] + [nC]))

def run_fold(fold, ks, org_idx, n_org, selectors=SELECTORS, predictors=PREDICTORS, n_draws=6, tag=''):
    """Returns dict[(selector, predictor, k)] -> {'sse': (n_org, |T|) sums of squared standardised error by test-organisation,
    'cov': (n_org, len(LEVELS)+1) for factor predictor: hits per level & sum z^2}, plus selection sets."""
    out = {}; sel_sets = {}
    Zt = fold.Zte[:, fold.T]; nT = len(fold.T); ks = kgrid(len(fold.C), ks)
    def stats(P, V):
        E = (P - Zt) ** 2
        sse = np.zeros((n_org, nT)); np.add.at(sse, org_idx, E)
        cov = None
        if V is not None:
            z = np.abs(P - Zt) / np.sqrt(V)
            cov = np.zeros((n_org, len(LEVELS) + 1))
            for a, q in enumerate(QZ): np.add.at(cov[:, a], org_idx, (z <= q).mean(1))
            np.add.at(cov[:, -1], org_idx, (z ** 2).mean(1))
        return sse, cov
    for k in ks:
        full = (k == len(fold.C))
        for sel in (['all'] if full else selectors):
            if full: draws = [list(fold.C)]
            elif sel in ('random', 'stratified'):
                draws = [fold.select(sel, k, np.random.default_rng(seed_of(*fold.key, sel, k, d))) for d in range(n_draws)]
            else: draws = [fold.select(sel, k)]
            sel_sets[(sel, k)] = draws
            for pr in predictors:
                acc_sse, acc_cov, each = 0, 0, []
                for S in draws:
                    P, V = fold.predict(pr, S, want_var=(pr == 'factor'))
                    sse, cov = stats(P, V); acc_sse = acc_sse + sse / len(draws)
                    if cov is not None: acc_cov = acc_cov + cov / len(draws)
                    each.append(np.mean(np.sqrt(sse.sum(0) / len(Zt))))  # draw-level RMSE (for draw sd)
                out[(sel, pr, k)] = dict(sse=acc_sse.astype(np.float32), cov=(acc_cov.astype(np.float32) if pr == 'factor' else None),
                                         draw_rmse=np.array(each, dtype=np.float32), n=np.bincount(org_idx, minlength=n_org))
    return out, sel_sets
