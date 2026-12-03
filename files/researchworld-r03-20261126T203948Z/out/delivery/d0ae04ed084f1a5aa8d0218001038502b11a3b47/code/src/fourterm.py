"""Post hoc (labelled in results/README.md): four-term gap attribution, history-size learning curve and F_cv (request idea-repo -> experiment-repo#5).
Family-held-out protocol as src/protocol.py (test models = complete rows of one family, history = rows of all other families; same fixed target sets rand<s>),
but ONE inference arm: PPCA at a FIXED rank (no per-k rank tuning, no ridge/softimp arms), refitted on a random subset of the history rows (nested, fraction frac).
For matrices with known generating parameters (sim*:...) the truth is the generating (W, psi) re-expressed in the fold's standardisation, which gives
  E_oracle  exact error of the posterior mean under the true W, psi          (law term = E_oracle - sigma2),
  E_exp     exact expected error of the FITTED predictor under the true model (noise-free; estimation = E_exp - E_oracle),
  E_meas    the measured error on the complete test rows                      (also carries the column-mean estimation error),
  sigma2 = mean true psi over T, F_hist = mean fitted psi over T  (floor bias = sigma2 - F_hist).
F_cv: held-out-row error of the fitted model with S = observed cells of the row in C\\T, predicting its observed cells in T, family-grouped 5-fold CV inside the history.
usage: python -m src.fourterm --matrix NAME --rank R --out DIR [--fracs 0.25,0.5,1] [--reps 5] [--shard i/n] [--tcat]"""
import re, os, time, zlib, argparse, pickle
import numpy as np, pandas as pd
from . import data, fa, design
from .protocol import load_matrix, make_T_reps, groups_of, KS


def sim_truth(name):
    """(mu0, sd0, W0, psi0) of the generating model of a 'sim<r>[s<seed>]:<base>' matrix: W0, psi0 in z units of the base matrix (sd0), same fit as protocol.load_matrix."""
    m = re.match(r'sim(\d+)(s\d+)?:(.*)$', name)
    if not m: return None
    X, _ = load_matrix(m.group(3)); Z, mk, mu, sd = fa.standardise(X.values)
    W, psi = fa.fit_fa(Z, mk, int(m.group(1)), n_iter=200)
    return mu, sd, W, psi


def exp_err(Wm, pm, Wt, pt, S, T):
    """Exact expected squared error on T (per-benchmark mean, aggregate = mean over T) of the posterior-mean predictor built with (Wm, pm) from S,
    for a new row drawn from the model (Wt, pt). With (Wm, pm) = (Wt, pt) it is the oracle / the law."""
    r = Wm.shape[1]
    A = np.linalg.inv(np.eye(r) + (Wm[S] / pm[S, None]).T @ Wm[S])
    G = Wm[T] @ A @ (Wm[S] / pm[S, None]).T                       # |T| x k
    CSS = Wt[S] @ Wt[S].T + np.diag(pt[S]); CTS = Wt[T] @ Wt[S].T; CTT = Wt[T] @ Wt[T].T + np.diag(pt[T])
    pb = (np.diag(CTT) - 2 * (G * CTS).sum(1) + ((G @ CSS) * G).sum(1)).mean()
    a = np.ones(len(T)) / len(T); g = G.T @ a
    agg = a @ CTT @ a - 2 * g @ CTS.T @ a + g @ CSS @ g
    return float(pb), float(agg)


def pred_err(W, psi, S, T, zS, zT):
    mean, _ = fa.posterior_new(W, psi, S, zS)
    e = mean @ W[T].T - zT
    return float((e ** 2).mean()), float((e.mean(1) ** 2).mean())


def fcv_fold(Xh, hist_groups, Treps, R, seed):
    """Held-out-row error inside the history (family-grouped 5-fold CV, test family excluded). For every row and target set: S = observed cells of the row in C\\T, error on its observed cells in T.
    Returns {rep: dict} with the pooled version (every row, |S| varies with the row's missingness; n cells, mean |S|, aggregate over rows with all T observed) and the complete-S version
    (only rows with all of C\\T and all of T observed, i.e. exactly k = |C\\T|; the literal F_cv of the request)."""
    N = Xh.shape[1]; folds = fa.group_folds(np.asarray(hist_groups), 5, seed)
    acc = {n: dict(e2=0.0, n=0, ag=0.0, nr=0, sS=0, nS=0, ce2=0.0, cn=0, cag=0.0, cnr=0) for n, _ in Treps}
    for f in range(5):
        te = np.where(folds == f)[0]; tr = np.where(folds != f)[0]
        if len(te) == 0: continue
        Z, mask, mu, sd = fa.standardise(Xh[tr]); W, psi = fa.fit_fa(Z, mask, R, n_iter=200)
        Zt = (Xh[te] - mu) / sd
        for name, T in Treps:
            inT = np.zeros(N, bool); inT[T] = True; a = acc[name]
            for i in range(len(te)):
                o = ~np.isnan(Zt[i]); S = np.where(o & ~inT)[0]; Ti = np.where(o & inT)[0]
                if len(S) == 0 or len(Ti) == 0: continue
                mean, _ = fa.posterior_new(W, psi, S, Zt[i, S][None])
                e = (mean @ W[Ti].T)[0] - Zt[i, Ti]
                a['e2'] += float((e ** 2).sum()); a['n'] += len(Ti); a['sS'] += len(S); a['nS'] += 1
                full = len(Ti) == len(T)
                if full: a['ag'] += float(e.mean() ** 2); a['nr'] += 1
                if full and len(S) == N - len(T):
                    a['ce2'] += float((e ** 2).sum()); a['cn'] += len(Ti); a['cag'] += float(e.mean() ** 2); a['cnr'] += 1
    nan = lambda x, d: x / d if d else np.nan
    return {n: dict(F_cv_pb=nan(v['e2'], v['n']), n_cells=v['n'], F_cv_agg=nan(v['ag'], v['nr']), n_rows_agg=v['nr'], mean_S=nan(v['sS'], v['nS']), n_rows=v['nS'],
                    F_cvc_pb=nan(v['ce2'], v['cn']), n_cells_c=v['cn'], F_cvc_agg=nan(v['cag'], v['cnr']), n_rows_c=v['cnr']) for n, v in acc.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--matrix', required=True); ap.add_argument('--rank', type=int, required=True); ap.add_argument('--split', default='family')
    ap.add_argument('--out', required=True); ap.add_argument('--fracs', default='0.25,0.5,1'); ap.add_argument('--reps', type=int, default=5)
    ap.add_argument('--subseeds', type=int, default=2); ap.add_argument('--shard', default='0/1'); ap.add_argument('--tcat', action='store_true')
    ap.add_argument('--max-folds', type=int, default=0); ap.add_argument('--fcv-only', action='store_true')
    a = ap.parse_args()
    X, meta = load_matrix(a.matrix); Xv = X.values; cols = list(X.columns); N = Xv.shape[1]
    truth = sim_truth(a.matrix)
    if a.matrix.endswith('helm_mmlu'): types = data.helm_subject_types(cols)
    else:
        TT = data.mteb_task_types(); types = [data.task_type(TT, c) for c in cols]
    Tall = make_T_reps(cols, a.reps, a.tcat, types)
    Tr = [(n, T) for n, T in Tall if n.startswith('rand')]; Tc = [(n, T) for n, T in Tall if not n.startswith('rand')]
    g = groups_of(meta, a.split); complete = ~np.isnan(Xv).any(1)
    folds = [(grp, np.where(complete & (g == grp))[0], np.where(g != grp)[0]) for grp in sorted(set(g[complete]))]
    si, sn = map(int, a.shard.split('/')); os.makedirs(a.out, exist_ok=True)
    fracs = [float(x) for x in a.fracs.split(',')]; R = a.rank
    for gi, (grp, test_idx, hist_idx) in enumerate(folds):
        if gi % sn != si: continue
        if a.max_folds and gi >= a.max_folds: break
        fn = os.path.join(a.out, f'{"fcv" if a.fcv_only else "fold"}_{gi:04d}.pkl')
        if os.path.exists(fn): continue
        t0 = time.time(); recs, fcv = [], []
        for frac in ([] if a.fcv_only else fracs):
            for sub in (range(a.subseeds) if frac < 1 else [0]):
                rng0 = np.random.default_rng(1000 + gi * 10 + sub)
                perm = rng0.permutation(hist_idx); h = np.sort(perm[:int(np.ceil(frac * len(hist_idx)))])
                Xh = Xv[h]; Z, mask, mu, sd = fa.standardise(Xh)
                if truth is not None:   # simulated matrices: scale by the generating model's own sd (fixed units = z of the REAL matrix), so sigma2, F_hist and every error are in the units of the real-matrix analysis; the mean is still estimated
                    sd = truth[1]; Z = np.where(mask > 0, (Xh - mu) / sd, 0.0)
                W, psi = fa.fit_fa(Z, mask, R, n_iter=200)
                ncol = mask.sum(0); Mt = float(N / (1.0 / np.maximum(ncol, 1)).sum())
                Zt = (Xv[test_idx] - mu) / sd
                if truth is not None:
                    mu0, sd0, W0, p0 = truth; Wt = sd0[:, None] * W0 / sd[:, None]; pt = sd0 ** 2 * p0 / sd ** 2
                for name, T in Tr:
                    rng = np.random.default_rng(gi * 7919 + zlib.crc32(name.encode()) % 100000 + sub)
                    Cp = np.array([j for j in range(N) if j not in set(T)]); ks = [k for k in KS if k <= len(Cp)]
                    og = design.order_greedy_A(W, psi, Cp, T)
                    draws = [rng.permutation(Cp) for _ in range(10)]
                    base = dict(group=grp, frac=frac, sub=sub, M=len(h), Mtilde=Mt, rank=R, rep=name, n_test=len(test_idx), F_hist_pb=float(psi[T].mean()), F_hist_agg=float(psi[T].sum() / len(T) ** 2))
                    if truth is not None: base.update(sigma2_pb=float(pt[T].mean()), sigma2_agg=float(pt[T].sum() / len(T) ** 2))
                    for k in ks:
                        for sel, orders in (('random', draws), ('greedyA', [np.array(og)])):
                            v = []
                            for o in orders:
                                S = np.array(o[:k]); m = pred_err(W, psi, S, T, Zt[:, S], Zt[:, T]); law = exp_err(W, psi, W, psi, S, T)
                                row = [m[0], m[1], law[0], law[1]]
                                if truth is not None: row += list(exp_err(W, psi, Wt, pt, S, T)) + list(exp_err(Wt, pt, Wt, pt, S, T))
                                v.append(row)
                            v = np.mean(v, 0); d = dict(base, sel=sel, k=k, E_meas_pb=v[0], E_meas_agg=v[1], E_law_fit_pb=v[2], E_law_fit_agg=v[3])
                            if truth is not None: d.update(E_exp_pb=v[4], E_exp_agg=v[5], E_orc_pb=v[6], E_orc_agg=v[7])
                            recs.append(d)
        for name, d in ([] if truth is not None else fcv_fold(Xv[hist_idx], g[hist_idx], Tr + Tc, R, gi).items()):
            fcv.append(dict(group=grp, rep=name, n_test=len(test_idx), **d))
        res = dict(recs=recs, fcv=fcv, group=grp, test_models=list(X.index[test_idx]))
        pickle.dump(res, open(fn + '.tmp', 'wb')); os.replace(fn + '.tmp', fn)
        print(f'fold {gi} {grp} n_test={len(test_idx)} hist={len(hist_idx)} recs={len(recs)} total={time.time()-t0:.1f}s', flush=True)


if __name__ == '__main__':
    main()
