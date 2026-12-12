"""H3: does adaptive selection beat static? (appendix run, after the main grid.)
Why a non-trivial adaptive rule: under the Gaussian factor model the posterior covariance does not depend on the observed values, so greedy A-optimal selection is *exactly*
adaptive-invariant (tested in `check_identity`); adaptivity can only help through value-dependent (local) covariance.
Adaptive rule (per test model, target fold g, total budget k): first k0 = 4 benchmarks = static greedyA; then K = 40 nearest complete history rows in Mahalanobis distance
(metric Sigma_S0S0^-1) on those k0 values give the local residual covariance R_loc of the history residuals after the global conditional mean given S0; the remaining k - k0 benchmarks are
chosen by greedy A-optimal selection on R = 0.5 R_glob + 0.5 R_loc (R_glob = global residual covariance given S0). Prediction: global FA at the rank chosen for static greedyA at the same k.
Static comparator: greedyA through the same pipeline (same Outer key as the main lofo grid, so its error must equal the main-grid value; asserted in analyse_cond).
usage: run_adaptive.py DATA OUTER [--quick]; output /hutian/data/results/ad_<data>_lofo_<outer>.pkl (main-pickle layout, selectors 'greedyA', 'adaptive', predictor 'factor')."""
import sys, os, pickle, time
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from scipy import linalg
from exp import *
from data import *
from lib import greedy_select, gauss_cond
from run_main import split, OUTDIR, KS as KS_MAIN

K0 = 4; KNN = 40; KS = [8, 16]; BLEND = float(os.environ.get("AD_BLEND", 0.5))   # AD_BLEND=1 -> identity check (adaptive == static)

def local_cov_select(o, Zte_row_S0, S0, C, T, k_extra, cc_rows, Sig):
    Sss = Sig[np.ix_(S0, S0)]; Sinv = linalg.inv(Sss + 1e-8 * np.eye(len(S0)))
    G = Sig[:, S0] @ Sinv                                              # p x |S0|
    Rg = Sig - G @ Sig[S0, :]
    d = Zte_row_S0 - cc_rows[:, S0]; dist = np.einsum('na,ab,nb->n', d, Sinv, d)
    nn = np.argsort(dist)[:min(KNN, len(cc_rows))]; Z = cc_rows[nn]
    E = (Z - o.mu_fa) - (Z[:, S0] - o.mu_fa[S0]) @ G.T; E = E - E.mean(0)
    Rl = E.T @ E / len(E)
    R = BLEND * Rg + (1 - BLEND) * Rl; R = (R + R.T) / 2
    return greedy_select(R, [c for c in C if c not in S0], T, k_extra, 'A')

def main():
    data, outer = sys.argv[1], int(sys.argv[2]); quick = '--quick' in sys.argv
    D = load_mteb() if data == 'mteb' else load_ollb()
    train, test = split(D, 'lofo', outer); X = D['X']
    mu, sd = col_stats(X[train]); Ztr = (X[train] - mu) / sd; Zte = (X[test] - mu) / sd
    uo, org_idx = np.unique(D['org'][test], return_inverse=True); n_org = len(uo)
    tf = target_folds(D['cat']); P = list(range(X.shape[1])); t0 = time.time()
    o = Outer(Ztr, (data, 'lofo', outer)); o.mu_fa = o.fa_full[o.r_ll].mu
    cc_rows = Ztr[~np.isnan(Ztr).any(1)]
    out = dict(meta=dict(data=data, scheme='lofo', outer=outer, n_train=len(train), n_test=len(test), orgs=list(uo), test_names=[D['names'][i] for i in test], tfolds=tf, ks=KS, k0=K0, knn=KNN, blend=BLEND), folds={})
    n = len(test)
    for g in range(5 if not quick else 1):
        T = tf[g]; C = [j for j in P if j not in T]; f = Fold(o, Zte, C, T, D['cat'], sd); Zt = Zte[:, T]; res = {}
        S0 = f.select('greedyA', K0); Sig = o.Sig_design
        for k in KS:
            S_static = f.select('greedyA', k)
            Pst, _ = f.predict('factor', S_static); r = f.last_r; m = f.o.fa_full[r]; SigR = m.cov()
            Pad = np.zeros_like(Pst); n_diff = 0; overlap = []
            for i in range(n):
                ex = local_cov_select(o, Zte[i, S0], S0, C, T, k - K0, cc_rows, Sig); S_i = S0 + ex
                Pad[i] = gauss_cond(SigR, m.mu, Zte[i:i + 1, S_i], S_i, T)[0]; overlap.append(len(set(S_i) & set(S_static)) / k)
            for name, Pm in [('greedyA', Pst), ('adaptive', Pad)]:
                E = (Pm - Zt) ** 2; sse = np.zeros((n_org, len(T))); np.add.at(sse, org_idx, E)
                res[(name, 'factor', k)] = dict(sse=sse.astype(np.float32), cov=None, draw_rmse=np.array([np.mean(np.sqrt(sse.sum(0) / n))], dtype=np.float32), n=np.bincount(org_idx, minlength=n_org), overlap=float(np.mean(overlap)))
        out['folds'][g] = dict(res=res, T=T, C=C); print('tfold', g, 'done', time.time() - t0, flush=True)
    out['meta']['runtime'] = time.time() - t0
    fn = f'{OUTDIR}/ad_{data}_lofo_{outer}{"_quick" if quick else ""}.pkl'; pickle.dump(out, open(fn, 'wb')); print('saved', fn, flush=True)

if __name__ == '__main__': main()
