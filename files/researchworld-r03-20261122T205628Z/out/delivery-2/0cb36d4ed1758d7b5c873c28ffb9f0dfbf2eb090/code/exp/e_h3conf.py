"""H3'' (idea-repo#7): hybrid = FA-selected set (greedyAcomp on the proper-train FA fit), inference by FA / ExtraTrees / kernel ridge, split-conformal 90% intervals.
Same splits (rng stream), proper-train / calibration partition and shift-matched calibration blocks as exp/e6b_shiftconf.py (dense matrices A1, A2), for the three splits:
  random 5-fold; temporal forward chaining (test block i, history = earlier blocks); family 5-fold (leave families out).
Calibration rules per method: `old` = random 25% of the history scored by the proper-train fit; `matched` = forward chaining inside the history (temporal) /
leave-family-out inside the history (family) / `old` itself for the random split.  Sub-fits use the selection order and, for kernel ridge, (gamma, alpha) of the final proper-train fit.
Records per (split, fold, k, method): test RMSE (standardised by the proper-train sd), pooled-|e| conformal quantile (half-width) and coverage per rule, Gaussian FA coverage/width, FA plug-in and fpe forecasts.
usage: python exp/e_h3conf.py SETTING OUT [--rep R] -> OUT/h3conf_SETTING_repR.parquet"""
import sys, os, argparse, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from settings import mteb_setting
from infer import Ctx
import fa as FA, bselect as SEL
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.kernel_ridge import KernelRidge
from mteb_matrix import load_long

ap = argparse.ArgumentParser()
ap.add_argument('setting'); ap.add_argument('out'); ap.add_argument('--rep', type=int, default=0)
ap.add_argument('--kgrid', default='1,2,3,5,8,12,20,30'); ap.add_argument('--alpha', type=float, default=0.1)
a = ap.parse_args()
s = mteb_setting(a.setting)
X, obs = s['X'], s['obs']; M, N = X.shape; assert obs.all()
meta = pd.read_parquet('data/mteb_models.parquet'); prim = load_long()[['model', 'revision']].drop_duplicates()
meta = prim.merge(meta, on=['model', 'revision'], how='left').set_index('model').loc[s['models']]
date = pd.to_datetime(meta.release_date, errors='coerce').values.astype('datetime64[D]').astype(float)
fam = np.array([m.split('__')[0] for m in s['models']])
rng = np.random.default_rng([a.rep, 77])
kgrid = [int(x) for x in a.kgrid.split(',')]
RANKS = (0, 1, 2, 3, 4, 6, 8, 12)
METHODS = ('fa', 'extratrees', 'kernelridge')


def splits():
    perm = rng.permutation(M)
    for i, te in enumerate(np.array_split(perm, 5)):
        yield 'random', i, te
    ok = np.where(~np.isnan(date))[0]; o = ok[np.argsort(date[ok], kind='stable')]
    blocks = np.array_split(o, 5)
    for i in range(1, 5):
        yield 'temporal', i, blocks[i], np.concatenate(blocks[:i])
    fams = rng.permutation(np.unique(fam)); fold_of = {f: i % 5 for i, f in enumerate(fams)}
    fo = np.array([fold_of[f] for f in fam])
    for i in range(5):
        yield 'family', i, np.where(fo == i)[0]


def qconf(scores, level=1 - a.alpha):
    """split-conformal quantile of the pooled absolute errors: ceil((n+1)(1-alpha))-th smallest."""
    sc = np.sort(scores); n = len(sc); i = int(np.ceil((n + 1) * level)) - 1
    return float(sc[i]) if i < n else float(np.inf)


class Fit:
    """FA (rank by held-out likelihood) + ExtraTrees + kernel ridge on the rows `train`, all from the (completed = dense) history."""
    def __init__(self, train, seed, order=None, krr=None):
        self.ctx = Ctx(X[train], obs[train], rank_nfold=3, seed=seed, ranks=RANKS)
        self.Z = self.ctx.Xs
        self.order = SEL.greedy_design(self.ctx.par, np.arange(N), max(kgrid), 'A_comp') if order is None else order
        if krr is None:
            h = np.random.default_rng([a.rep, seed, 5]).permutation(len(train)); nv = max(len(train) // 5, 8); va, pt = h[:nv], h[nv:]
            S8 = self.order[:8]; best = None
            for g in (0.01, 0.03, 0.1, 0.3):
                for al in (0.03, 0.1, 0.3, 1.0):
                    e = ((KernelRidge(alpha=al, kernel='rbf', gamma=g).fit(self.Z[pt][:, S8], self.Z[pt]).predict(self.Z[va][:, S8]) - self.Z[va]) ** 2).mean()
                    if best is None or e < best[0]: best = (e, g, al)
            krr = best[1:]
        self.krr = krr; self.cache = {}

    def predict(self, k, rows, method):
        """raw-unit predictions (len(rows), N) from the first k benchmarks of the selection order."""
        S = self.order[:k]; Zr = (X[np.ix_(rows, np.arange(N))] - self.ctx.m) / self.ctx.sd
        if method == 'fa': Y = FA.predict_fa(self.ctx.par, S, Zr[:, S])
        else:
            key = (k, method)
            if key not in self.cache:
                self.cache[key] = (ExtraTreesRegressor(100, min_samples_leaf=2, n_jobs=1, random_state=0, max_features=0.7) if method == 'extratrees'
                                   else KernelRidge(alpha=self.krr[1], kernel='rbf', gamma=self.krr[0])).fit(self.Z[:, S], self.Z)
            Y = self.cache[key].predict(Zr[:, S])
        return Y * self.ctx.sd + self.ctx.m


def resid(fit, rows, k, method, sd_final):
    """|e| per (row, unobserved benchmark), pooled, divided by the sd of the final proper-train fit."""
    S = fit.order[:k]; T = np.setdiff1d(np.arange(N), S)
    Y = fit.predict(k, rows, method)
    return np.abs(Y[:, T] - X[np.ix_(rows, T)]) / sd_final[T]


recs = []
z = 1.6449
for sp in splits():
    typ, fi, te = sp[:3]; t0 = time.time()
    hist = sp[3] if len(sp) > 3 else np.setdiff1d(np.arange(M), te)
    if typ == 'family': hist = np.setdiff1d(np.arange(M), te)
    if len(te) < 5 or len(hist) < 25: continue
    h = rng.permutation(hist); ncal = max(len(h) // 4, 8); cal, pt = h[:ncal], h[ncal:]
    F = Fit(pt, fi)
    sd = F.ctx.sd
    if typ == 'temporal':
        n = len(hist); blocks = [(hist[:n // 2], hist[n // 2:3 * n // 4]), (hist[:3 * n // 4], hist[3 * n // 4:])]
    elif typ == 'family':
        fr = np.random.default_rng([a.rep, fi, 99]); fh = fr.permutation(np.unique(fam[hist]))
        fid = {f: i % 4 for i, f in enumerate(fh)}; ff = np.array([fid[f] for f in fam[hist]])
        blocks = [(hist[ff != j], hist[ff == j]) for j in range(4) if (ff == j).sum() >= 3 and (ff != j).sum() >= 25]
    else:
        blocks = []
    SUB = [Fit(tr, fi * 10 + b, order=F.order, krr=F.krr) for b, (tr, hd) in enumerate(blocks)]
    Mfit, p = len(pt), F.ctx.r + 1
    for k in kgrid:
        S = F.order[:k]; T = np.setdiff1d(np.arange(N), S)
        v = FA.predicted_mse(F.ctx.par, S, np.arange(N))
        for me in METHODS:
            et_ = resid(F, te, k, me, sd); ec_ = resid(F, cal, k, me, sd)
            row = dict(setting=a.setting, split=typ, fold=fi, rep=a.rep, k=k, method=me, n_test=len(te), n_cal_old=ec_.size, r=F.ctx.r, M_fit=Mfit,
                       rmse=float(np.sqrt((et_ ** 2).mean())), rmse_cal_old=float(np.sqrt((ec_ ** 2).mean())))
            qo = qconf(ec_.ravel()); row.update(q_old=qo, cov_old=float((et_ <= qo).mean()))
            if blocks:
                em = np.concatenate([resid(SUB[b], hd, k, me, sd).ravel() for b, (tr, hd) in enumerate(blocks)])
                qm = qconf(em); row.update(q_matched=qm, cov_matched=float((et_ <= qm).mean()), n_cal_matched=em.size, rmse_cal_matched=float(np.sqrt((em ** 2).mean())))
            else:
                row.update(q_matched=qo, cov_matched=row['cov_old'], n_cal_matched=ec_.size, rmse_cal_matched=row['rmse_cal_old'])
            if me == 'fa':
                sdv = np.sqrt(v[T])[None, :]      # posterior sd, standardised units of the proper-train fit
                row.update(cov_gauss=float((et_ <= z * sdv).mean()), width_gauss=float((z * sdv).mean()),
                           plugin_rmse=float(np.sqrt(v[T].mean())), fpe_rmse=float(np.sqrt(v[T].mean() * (Mfit + p) / (Mfit - p))) if Mfit > p else np.nan)
            recs.append(row)
    print(a.setting, typ, fi, 'r=', F.ctx.r, 'secs', round(time.time() - t0), flush=True)
os.makedirs(a.out, exist_ok=True)
pd.DataFrame(recs).to_parquet(f"{a.out}/h3conf_{a.setting}_rep{a.rep}.parquet")
