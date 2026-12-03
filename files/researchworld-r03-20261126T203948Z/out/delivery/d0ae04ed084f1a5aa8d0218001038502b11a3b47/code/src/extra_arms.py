"""Two extra inference arms evaluated post hoc on the stored selections of a finished protocol run (same folds, target sets, S, test models):
  knn     k-nearest-neighbour regression over history rows: distance on S over co-observed cells, neighbours from other families only
          when choosing the neighbourhood size kk in {3,5,10,20,40} by leave-one-family-out CV on the history, mean of the neighbours' observed T cells.
  iterimp reduced IterativeImputer (chained equations, BayesianRidge per column fitted once on the Soft-Impute-completed history at the fold's
          chosen lambda; the new row's unobserved cells are initialised at 0 (column mean in z) and swept 10 times). Transductive refits of the
          history imputer per new row are NOT done (cost); this is what the arm can and cannot show.
Selectors random (all 10 draws) and greedyA only. Output: one parquet of per-model errors in the errors.parquet format.
usage: python -m src.extra_arms MATRIX SPLIT RUN_DIR OUT.parquet [--shard i/n] (rows are written per shard to OUT.shard<i>.parquet)"""
import sys, os, glob, pickle, argparse, re
import numpy as np, pandas as pd
from sklearn.linear_model import BayesianRidge
import zlib
from . import fa, data, design, infer
from .protocol import load_matrix, groups_of

KK = (3, 5, 10, 20, 40)


def knn_predict(Z, M, fam, S, T, zS, kk_grid=KK):
    n = Z.shape[0]; k = len(S)
    A = Z[:, S] * M[:, S]; Ms = M[:, S]
    need = max(1, int(np.ceil(k / 2)))
    # LOFO CV over history rows
    ov = Ms @ Ms.T
    sq = (A ** 2) @ Ms.T; D = sq + sq.T - 2 * (A @ A.T)
    D = np.where(ov >= need, D / np.maximum(ov, 1), np.inf)
    D[fam[:, None] == fam[None, :]] = np.inf
    order = np.argsort(D, axis=1)[:, :max(kk_grid)]
    ZT = np.where(M[:, T] > 0, Z[:, T], np.nan); obsT = M[:, T] > 0
    best, bk = np.inf, kk_grid[0]
    rows = np.where(np.isfinite(D[np.arange(n), order[:, 0]]))[0]
    if len(rows) > 150: rows = rows[::len(rows) // 150]
    for kk in kk_grid:
        nb = order[rows, :kk]; ok = np.isfinite(D[rows[:, None], nb])
        v = ZT[nb]                                   # rows x kk x T
        w = (ok[:, :, None] & ~np.isnan(v)).astype(float)
        p = (np.nan_to_num(v) * w).sum(1) / np.maximum(w.sum(1), 1)
        e = ((p - ZT[rows]) ** 2)[obsT[rows]].mean()
        if e < best: best, bk = e, kk
    # predict the new rows
    B = zS.shape[0]
    a2 = (zS ** 2) @ Ms.T; b2 = (Ms * (A ** 2)).sum(1)[None, :]
    Dn = (a2 + b2 - 2 * (zS @ A.T)) / np.maximum(Ms.sum(1)[None, :], 1)
    Dn = np.where(Ms.sum(1)[None, :] >= need, Dn, np.inf)
    nb = np.argsort(Dn, axis=1)[:, :bk]
    v = ZT[nb]; w = (np.isfinite(np.take_along_axis(Dn, nb, 1))[:, :, None] & ~np.isnan(v)).astype(float)
    return (np.nan_to_num(v) * w).sum(1) / np.maximum(w.sum(1), 1)


class IterImp:
    def __init__(self, Zc):
        N = Zc.shape[1]; self.N = N
        self.B = np.zeros((N, N)); self.b = np.zeros(N)
        for j in range(N):
            o = np.r_[0:j, j + 1:N]
            m = BayesianRidge().fit(Zc[:, o], Zc[:, j]); self.B[j, o] = m.coef_; self.b[j] = m.intercept_

    def predict(self, S, zS, sweeps=10):
        Bn = zS.shape[0]; x = np.zeros((Bn, self.N)); x[:, S] = zS
        free = [j for j in range(self.N) if j not in set(S)]
        for _ in range(sweeps):
            for j in free: x[:, j] = x @ self.B[j] + self.b[j]
        return x


class NScore:
    """PPCA on rank-gaussianised scores (misspecification-robust variant): each column is mapped through the history's empirical cdf to normal scores,
    FA is fitted there (rank per k as chosen by the fold's nested CV on the raw z scale), the new row's S scores are mapped with the same cdf,
    and the predictive N(m, s^2) of each target is mapped back through the history's empirical quantile function (9-point Gauss-Hermite mean)."""
    GH = np.polynomial.hermite_e.hermegauss(9)

    def __init__(self, Xh, ranks, iters=200):
        from scipy.stats import norm
        self.norm = norm; N = Xh.shape[1]; self.xs, self.qs = [], []
        Q = np.full(Xh.shape, np.nan)
        for j in range(N):
            o = ~np.isnan(Xh[:, j]); v = Xh[o, j]
            u = (pd.Series(v).rank().values - 0.5) / len(v); q = norm.ppf(u); Q[o, j] = q
            xu, inv = np.unique(v, return_inverse=True); qm = np.bincount(inv, q) / np.bincount(inv)
            self.xs.append(xu); self.qs.append(qm)
        self.Zq, self.mask, self.mq, self.sq = fa.standardise(Q)
        self.fits = {r: fa.fit_fa(self.Zq, self.mask, r, n_iter=iters) for r in set(ranks)}

    def predict(self, S, T, rawS, r):
        qS = np.stack([np.interp(rawS[:, i], self.xs[j], self.qs[j]) for i, j in enumerate(S)], 1)
        zq = (qS - self.mq[S]) / self.sq[S]
        W, psi = self.fits[r]
        mu, sdp = fa.predict_fa(W, psi, S, T, zq)
        x, w = self.GH; w = w / w.sum(); out = np.zeros_like(mu)
        for xi, wi in zip(x, w):
            qT = self.mq[T] + self.sq[T] * (mu + sdp * xi)
            out += wi * np.stack([np.interp(qT[:, c], self.qs[j], self.xs[j]) for c, j in enumerate(T)], 1)
        return out


class Logit:
    """PPCA on logit-transformed scores (bounded-score misspecification variant, used on HELM only: MTEB scores include negatives; scores clipped to [eps, 1-eps], eps = 0.005). Same recipe as NScore:
    FA on the standardised logits at the fold's chosen rank, the predictive N(m, s^2) of each target is mapped back with the inverse logit (9-point Gauss-Hermite mean)."""
    GH = np.polynomial.hermite_e.hermegauss(9); EPS = 0.005

    def __init__(self, Xh, ranks, iters=200):
        L = self.lg(Xh); self.Zq, self.mask, self.mq, self.sq = fa.standardise(L)
        self.fits = {r: fa.fit_fa(self.Zq, self.mask, r, n_iter=iters) for r in set(ranks)}

    @classmethod
    def lg(cls, x):
        x = np.clip(x / 100.0, cls.EPS, 1 - cls.EPS); return np.log(x / (1 - x))   # scores are in percent (0-100)

    def predict(self, S, T, rawS, r):
        zq = (self.lg(rawS) - self.mq[S]) / self.sq[S]
        W, psi = self.fits[r]
        mu, sdp = fa.predict_fa(W, psi, S, T, zq)
        x, w = self.GH; w = w / w.sum(); out = np.zeros_like(mu)
        for xi, wi in zip(x, w): out += 100.0 * wi / (1 + np.exp(-(self.mq[T] + self.sq[T] * (mu + sdp * xi))))
        return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('matrix'); ap.add_argument('split'); ap.add_argument('run'); ap.add_argument('out'); ap.add_argument('--shard', default='0/1'); ap.add_argument('--arms', default='knn,iterimp')
    a = ap.parse_args(); arms = a.arms.split(','); si, sn = map(int, a.shard.split('/'))
    X, meta = load_matrix(a.matrix); Xv = X.values; g = groups_of(meta, a.split) if a.split != 'temporal' else meta['family'].values
    assert a.split in ('family', 'model', 'org'), 'temporal folds are not rebuilt here'
    fam = meta['family'].values
    rows = []
    for fi, fn in enumerate(sorted(glob.glob(os.path.join(a.run, 'fold_*.pkl')))):
        if fi % sn != si: continue
        f = pickle.load(open(fn, 'rb')); grp = f['group']; gi = int(re.search(r'fold_(\d+)', fn).group(1))
        hist_idx = np.where(g != grp)[0]
        Xh = Xv[hist_idx]; hf = np.asarray(g[hist_idx]).astype(str)
        Z, mask, mu, sd = fa.standardise(Xh)
        assert np.allclose(mu, f['mu']) and f['n_hist'] == Xh.shape[0], 'fold mismatch'
        Zh, _ = fa.soft_impute(Z, mask, f['lam_design'])
        Zc = np.where(mask, Z, Zh)
        ii = IterImp(Zc) if 'iterimp' in arms else None; M = mask.astype(float)
        ns = NScore(Xh, f['rank_k'].values()) if 'nscore' in arms else None
        lgt = Logit(Xh, f['rank_k'].values()) if 'logit' in arms else None
        truth = f['truth']
        for rep in f['reps']:
            if not rep['name'].startswith('rand') and not rep['name'].startswith('cat:'): continue
            T = rep['T']
            Cp = np.array([j for j in range(Xv.shape[1]) if j not in set(T)])
            rng = np.random.default_rng(gi * 7919 + zlib.crc32(rep['name'].encode()) % 100000)   # same stream as protocol.run_fold
            rord = [design.order_random(Cp, rng) for _ in range(10)]
            for sidx, (sel, d, k) in enumerate(rep['sets']):
                if sel not in ('random', 'greedyA'): continue
                S = np.array(rord[d][:k]) if sel == 'random' else np.array(rep['orders'][sel][:k])
                # the regenerated set must be the stored one: the stored 'offset' arm is the mean of the observed S scores
                assert np.allclose(rep['pred'][sidx, infer.ARMS.index('offset'), :, 0], truth[:, S].mean(1), atol=1e-4), 'selection not reproduced'
                zS = truth[:, S]
                cand = []
                if 'knn' in arms: cand.append(('knn', knn_predict(Z, M, hf, S, T, zS)))
                if 'iterimp' in arms: cand.append(('iterimp', ii.predict(S, zS)[:, T]))
                if 'nscore' in arms:
                    r = min(f['rank_k'], key=lambda x: abs(np.log(x) - np.log(k))); r = f['rank_k'][r]
                    P = ns.predict(S, T, f['mu'][S] + f['sd'][S] * zS, r)
                    cand.append(('ppca_nscore', (P - f['mu'][T]) / f['sd'][T]))
                if 'logit' in arms:
                    r = min(f['rank_k'], key=lambda x: abs(np.log(x) - np.log(k))); r = f['rank_k'][r]
                    P = lgt.predict(S, T, f['mu'][S] + f['sd'][S] * zS, r)
                    cand.append(('ppca_logit', (P - f['mu'][T]) / f['sd'][T]))
                for arm, P in cand:
                    err = P - truth[:, T]; sdT = f['sd'][T]
                    mse = (err ** 2).mean(-1); mraw = ((err * sdT) ** 2).mean(-1); ag = err.mean(-1); agr = (err * sdT).mean(-1)
                    for ti, mdl in enumerate(f['test_models']):
                        rows.append((grp, mdl, rep['name'], sel, d, k, arm, mse[ti], mraw[ti], ag[ti], agr[ti]))
        print('fold', fi, grp, len(rows), flush=True)
    pd.DataFrame(rows, columns=['group', 'model', 'rep', 'sel', 'draw', 'k', 'arm', 'mse_z', 'mse_raw', 'agg_z', 'agg_raw']).to_parquet(a.out + f'.shard{si}.parquet')


if __name__ == '__main__':
    main()
