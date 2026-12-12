"""Inference of the target scores of a new model from its scores on S. All work on the standardised scale and use
the history only. Arms: colmean, offset (mean + offset), ridge (ridge on S from the Soft-Impute-completed history,
alpha chosen by family-grouped K-fold CV over history rows), softimp (Soft-Impute for a new row = ridge on the nuclear-norm factors), ppca (FA posterior mean),
olsfac (least squares on rank-r PCA factors, OBOE-style, no prior)."""
import numpy as np
from . import fa

ARMS = ['colmean', 'offset', 'ridge', 'softimp', 'ppca', 'olsfac', 'olsfac_free']
ALPHA_GRID = 10.0 ** np.arange(-3, 3.01, 0.5)   # alpha/n from 1e-3 to 1e3: the top end reaches the shrink-to-zero limit


def ridge_fit(Xh, Yh, folds):
    """Ridge with one alpha (grid scaled by n) chosen by group-K-fold CV over history rows (rows of one family
    stay together). Returns coefficient matrix k x |T| fitted on all rows."""
    n, k = Xh.shape
    G = Xh.T @ Xh; XY = Xh.T @ Yh
    errs = np.zeros(len(ALPHA_GRID))
    I = np.eye(k)
    for f in np.unique(folds):
        te = folds == f
        Xt, Yt = Xh[te], Yh[te]
        Gt = G - Xt.T @ Xt; XYt = XY - Xt.T @ Yt
        for ai, a in enumerate(ALPHA_GRID * n):
            B = np.linalg.solve(Gt + a * I, XYt)
            errs[ai] += ((Yt - Xt @ B) ** 2).sum()
    a = ALPHA_GRID[int(np.argmin(errs))] * n
    return np.linalg.solve(G + a * I, XY)


class Fold:
    """History-side objects for one fold: FA fits at every rank, Soft-Impute factors at every lambda, and the
    per-k hyperparameters chosen by nested new-row CV on the history (same budget for every arm)."""
    def __init__(self, Z, mask, ranks, lams, ks, groups, seed=0, fa_iter=200):
        self.Z, self.mask, self.ranks, self.lams, self.ks = Z, mask, list(ranks), list(lams), list(ks)
        self.folds = fa.group_folds(groups, 5, seed)
        self.cv_fa, self.cv_si, self.cv_n = fa.cv_new_row(Z, mask, ranks, lams, ks, groups=groups, seed=seed)
        self.fits = {r: fa.fit_fa(Z, mask, r, n_iter=fa_iter) for r in ranks}
        self.pcab = {}
        self.Bsi, self.Zci = {}, {}
        Zh = None
        for lam in list(lams)[::-1]:
            Zh, (U, d, Vt) = fa.soft_impute(Z, mask, lam, init=Zh)
            q = d > 1e-8
            self.Bsi[lam] = Vt.T[:, q] * np.sqrt(d[q]); self.Zci[lam] = Zh
        # per-k choices (index into ks); default for design = best on the k-average
        # rule: smallest rank (largest lambda) whose CV error is within 1% of the best, to avoid chasing CV noise
        pick_r = lambda row: ranks[int(np.argmax(row <= row.min() * 1.01))]
        pick_l = lambda row: lams[len(lams) - 1 - int(np.argmax(row[::-1] <= row.min() * 1.01))]
        self.rank_k = {k: pick_r(self.cv_fa[i]) for i, k in enumerate(ks)}
        self.lam_k = {k: pick_l(self.cv_si[i]) for i, k in enumerate(ks)}
        self.r_design = pick_r(self.cv_fa.mean(0))
        self.lam_design = pick_l(self.cv_si.mean(0))
        self.W, self.psi = self.fits[self.r_design]
        # observed cells stay as observed; only missing cells take the Soft-Impute value (a denoised X would mismatch noisy new rows)
        self.Zc = np.where(mask, Z, self.Zci[self.lam_design])

    def _near(self, table, k):
        return table[min(table, key=lambda x: abs(np.log(x) - np.log(k)))]

    def pca_basis(self, r):
        if r not in self.pcab:
            _, s, Vt = np.linalg.svd(self.Zc, full_matrices=False)
            self.pcab[r] = Vt[:r].T * (s[:r] / np.sqrt(self.Z.shape[0]))
        return self.pcab[r]

    def predict(self, S, T, zS):
        """zS: B x k standardised scores on S. Returns dict arm -> B x |T| and the FA predictive sd on T."""
        S = np.asarray(S); T = np.asarray(T); k = len(S)
        B = zS.shape[0]
        r = self._near(self.rank_k, k); lam = self._near(self.lam_k, k)
        out = {}
        out['colmean'] = np.zeros((B, len(T)))
        out['offset'] = np.repeat(zS.mean(1, keepdims=True), len(T), 1)
        Coef = ridge_fit(self.Zc[:, S], self.Zc[:, T], self.folds)
        out['ridge'] = zS @ Coef
        Bm = self.Bsi[lam]; Bs = Bm[S]
        a = np.linalg.solve(Bs.T @ Bs + lam * np.eye(Bs.shape[1]), Bs.T @ zS.T)
        out['softimp'] = (Bm[T] @ a).T
        W, psi = self.fits[r]
        mu, sdp = fa.predict_fa(W, psi, S, T, zS)
        out['ppca'] = mu
        # OBOE-like OLS on PCA factors: 'olsfac' caps the rank at k-1 (needs more observations than factors), 'olsfac_free' does not
        for name, rr in (('olsfac', max(1, min(r, k - 1))), ('olsfac_free', r)):
            V = self.pca_basis(rr)
            out[name] = (V[T] @ (np.linalg.pinv(V[S]) @ zS.T)).T
        return out, sdp
