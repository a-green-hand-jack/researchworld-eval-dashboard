"""usage: run_codesign.py DATA OUTER [--quick]
Co-design check (review finding F1): forward selection whose criterion is the validation error of the predictor that will score the set.
DATA in {mteb, ollb}; scheme lofo only; one job = one outer fold, all 5 target folds; same outer fold, inner validation rows, fitted models and target folds as run_main.py
(the Outer object is rebuilt from the same key, so it is identical). Selectors: cowrap_<pred> for pred in {ridge, knn, factor}; the set for k in K_CD is the prefix of one forward path.
Each set is scored with the predictor that drove it, on the test rows, exactly as run_main scores it (fold.predict), and stored in the run_fold format
(sse by test organisation) under the key (cowrap_<pred>, pred, k). Random and greedy A with the same predictor are read from the main pickles when analysing.
Selection uses only the history (fit rows `itr`, validation rows `val`); the test rows are never seen. Output: /hutian/data/results/cd_<data>_lofo_<outer>.pkl"""
import sys, os, pickle, time
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from exp import *
from data import *
from run_main import split, KS, OUTDIR
import lib

K_CD = [2, 4, 8, 16]; CD_PREDS = ['ridge', 'knn', 'factor']; KNN_MAX_REF = 4000

class ValErr:
    """validation MSE (history inner split: fit on rows `itr`, evaluate on complete validation rows `val`) of one predictor for a candidate set S, targets T."""
    def __init__(self, fold, pred):
        self.f, self.pred = fold, pred; o = fold.o
        self.Zfit = o.Ztr[o.itr]; self.Zv = o.Zval
        if pred == 'knn': self.ref_idx_all = None
    def __call__(self, S):
        T, Zv = self.f.T, self.Zv; Y = Zv[:, T]
        if self.pred == 'ridge':
            P = lib.pred_ridge(self.Zfit, S, T, Zv[:, S])
            return np.mean(Y ** 2) if P is None else np.mean((P - Y) ** 2)          # None (too few complete rows): predicts the column mean, error = mean of Y^2 (columns are standardised on the history)
        if self.pred == 'factor':
            return np.mean((self.f.fa_in[self.f.r_ll].predict(Zv[:, S], S, T) - Y) ** 2)
        if self.pred == 'knn':
            cc = ~np.isnan(self.Zfit[:, S]).any(1); idx = np.where(cc)[0]
            if len(idx) < 8: return np.mean((lib.pred_meanshift(self.Zfit, S, T, Zv[:, S]) - Y) ** 2)
            if len(idx) > KNN_MAX_REF: idx = np.random.default_rng(0).choice(idx, KNN_MAX_REF, replace=False)
            Xs, Yt = self.Zfit[idx][:, S], self.Zfit[idx][:, T]; A = Zv[:, S]
            D = (A ** 2).sum(1)[:, None] + (Xs ** 2).sum(1)[None] - 2 * A @ Xs.T
            Kmax = min(max(lib.KNN_K), len(idx) - 1)
            nn = np.argpartition(D, Kmax - 1, axis=1)[:, :Kmax]
            order = np.argsort(np.take_along_axis(D, nn, 1), axis=1); nn = np.take_along_axis(nn, order, 1)       # nearest first
            Yn = Yt[nn]; w = ~np.isnan(Yn); cs = np.cumsum(np.where(w, Yn, 0.0), 1); cw = np.cumsum(w, 1)
            best = np.inf
            for K in lib.KNN_K:
                if K > Kmax: continue
                P = np.where(cw[:, K - 1] > 0, cs[:, K - 1] / np.maximum(cw[:, K - 1], 1), 0.0)
                best = min(best, np.mean((P - Y) ** 2))                         # K chosen by the same validation rows (as the factor rank is)
            return best
        raise ValueError(self.pred)

def forward_path(fold, pred, kmax):
    ve = ValErr(fold, pred); S = []; C = list(fold.C); path = []
    for _ in range(min(kmax, len(C))):
        errs = [ve(S + [j]) for j in C]; j = C[int(np.argmin(errs))]          # ties: first candidate (lowest index)
        S.append(j); C.remove(j); path.append(list(S))
    return path

def main():
    data, outer = sys.argv[1], int(sys.argv[2]); quick = '--quick' in sys.argv
    D = load_mteb() if data == 'mteb' else load_ollb()
    train, test = split(D, 'lofo', outer)
    X = D['X']; Xtr = X[train]; mu, sd = col_stats(Xtr)
    Ztr = (Xtr - mu) / sd; Zte = (X[test] - mu) / sd
    org_t = D['org'][test]; uo, org_idx = np.unique(org_t, return_inverse=True)
    tf = target_folds(D['cat']); P = list(range(X.shape[1]))
    main_pk = pickle.load(open(f'{OUTDIR}/{data}_lofo_{outer}.pkl', 'rb'))
    assert list(main_pk['meta']['orgs']) == list(uo) and main_pk['meta']['tfolds'] == tf       # same test organisations and target folds as the main run
    t0 = time.time(); outer_o = Outer(Ztr, (data, 'lofo', outer)); assert outer_o.r_ll == main_pk['meta']['r_ll'] and all(abs(outer_o.ll[r] - main_pk['meta']['ll'][r]) < 1e-6 for r in outer_o.ll)      # same inner validation rows and fits as the main run
    out = dict(meta=dict(data=data, scheme='lofo', outer=outer, orgs=list(uo), ks=K_CD, preds=CD_PREDS, r_ll=outer_o.r_ll), folds={})
    for g in range(TFOLDS if not quick else 1):
        T = tf[g]; C = [j for j in P if j not in T]; f = Fold(outer_o, Zte, C, T, D['cat'], sd)
        Zt = f.Zte[:, T]; nT = len(T); res, sets, tpath = {}, {}, {}
        for pr in CD_PREDS:
            t1 = time.time(); path = forward_path(f, pr, max(K_CD)); tpath[pr] = time.time() - t1
            for k in K_CD:
                S = path[k - 1]; Pm, _ = f.predict(pr, S); E = (Pm - Zt) ** 2
                sse = np.zeros((len(uo), nT)); np.add.at(sse, org_idx, E)
                res[(f'cowrap_{pr}', pr, k)] = dict(sse=sse.astype(np.float32), n=np.bincount(org_idx, minlength=len(uo))); sets[(f'cowrap_{pr}', k)] = S
        out['folds'][g] = dict(res=res, sets=sets, T=T, C=C, path_seconds=tpath); print('tfold', g, time.time() - t0, tpath, flush=True)
    out['meta']['runtime'] = time.time() - t0
    fn = f'{OUTDIR}/cd_{data}_lofo_{outer}{"_quick" if quick else ""}.pkl'; pickle.dump(out, open(fn, 'wb')); print('saved', fn, out['meta']['runtime'], flush=True)

if __name__ == '__main__': main()
