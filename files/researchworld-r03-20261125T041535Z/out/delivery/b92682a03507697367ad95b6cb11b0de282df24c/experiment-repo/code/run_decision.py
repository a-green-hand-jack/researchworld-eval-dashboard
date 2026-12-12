"""E7: interval score and pairwise ordering decisions (factor predictor; selectors random, greedyA; same cells, keys and draws as the main grid).
usage: run_decision.py DATA SCHEME OUTER [--quick]  -> /hutian/data/results/dec_<data>_<scheme>_<outer>.pkl
For each target t in T_g and each ORDERED pair (i, j) of test models of this outer fold from different organisations:
  true gap d = z_it - z_jt (standardised units), predicted gap m = P_it - P_jt, predictive sd s = sqrt(V_it + V_jt) (independent-error approximation), p = Phi(m / s).
  - ordering accuracy (no abstention): sign(m) == sign(d), ties in d dropped;
  - decision at 90 %: decide 'i above j' if p >= .9, 'j above i' if p <= .1, otherwise abstain; report decided share and accuracy among decided;
  - 'relevant' pairs: |d| >= 0.25 standardised units (fixed here before any result); accuracy and decided share among them.
Interval score: Winkler score of the central 90 % predictive interval, mean over test models and targets (standardised units; lower is better).
Counts are summed per organisation of the focal model i (the clustering unit of the bootstrap in analyse_decision.py); random-selector cells are averaged over the same 6 draws as the main grid.
cnt columns: [pairs, correct_all, decided, correct_decided, relevant, relevant_correct_all, relevant_decided, relevant_decided_correct]."""
import sys, os, pickle, time
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from scipy.stats import norm
from exp import *
from data import *
from run_main import split, KS, OUTDIR

GAP = 0.25; ALPHA = 0.1; Z90 = norm.ppf(1 - ALPHA / 2)

def pair_counts(P, V, Zt, org_idx, n_org):
    n, nT = P.shape; cnt = np.zeros((n_org, 8)); diff_org = org_idx[:, None] != org_idx[None, :]
    for t in range(nT):
        d = Zt[:, t][:, None] - Zt[:, t][None]; m = P[:, t][:, None] - P[:, t][None]; s = np.sqrt(V[:, t][:, None] + V[:, t][None]); p = norm.cdf(m / s)
        ok = diff_org & (d != 0); corr = (np.sign(m) == np.sign(d)) & ok
        dec = ok & ((p >= 0.9) | (p <= 0.1)); rel = ok & (np.abs(d) >= GAP)
        for c, M in enumerate([ok, corr, dec, dec & corr, rel, rel & corr, rel & dec, rel & dec & corr]): np.add.at(cnt[:, c], org_idx, M.sum(1))
    return cnt

def main():
    data, scheme, outer = sys.argv[1], sys.argv[2], int(sys.argv[3]); quick = '--quick' in sys.argv
    D = load_mteb() if data == 'mteb' else load_ollb()
    train, test = split(D, scheme, outer); X = D['X']; mu, sd = col_stats(X[train]); Ztr = (X[train] - mu) / sd; Zte = (X[test] - mu) / sd
    uo, org_idx = np.unique(D['org'][test], return_inverse=True); n_org = len(uo); tf = target_folds(D['cat']); P_ = list(range(X.shape[1])); t0 = time.time()
    o = Outer(Ztr, (data, scheme, outer)); ks = KS[data] if not quick else [4, 16]
    out = dict(meta=dict(data=data, scheme=scheme, outer=outer, orgs=list(uo), n_test=len(test), ks=ks, gap=GAP, test_names=[D['names'][i] for i in test]), folds={})
    for g in range(5 if not quick else 1):
        T = tf[g]; C = [j for j in P_ if j not in T]; f = Fold(o, Zte, C, T, D['cat'], sd); Zt = Zte[:, T]; res = {}
        for k in kgrid(len(C), ks):
            full = k == len(C)
            for sel in (['all'] if full else ['random', 'greedyA']):
                draws = [list(C)] if full else ([f.select(sel, k, np.random.default_rng(seed_of(*f.key, sel, k, d))) for d in range(6)] if sel == 'random' else [f.select(sel, k)])
                cnt = 0; isc = np.zeros(n_org); sse = np.zeros((n_org, len(T)))
                for S in draws:
                    Pm, V = f.predict('factor', S, want_var=True); V = np.broadcast_to(np.asarray(V), Pm.shape)      # Gaussian posterior variance does not depend on the observed values
                    u = Z90 * np.sqrt(V)
                    w = 2 * u + (2 / ALPHA) * np.maximum((Pm - u) - Zt, 0) + (2 / ALPHA) * np.maximum(Zt - (Pm + u), 0)
                    np.add.at(isc, org_idx, w.mean(1) / len(draws)); np.add.at(sse, org_idx, (Pm - Zt) ** 2 / len(draws)); cnt = cnt + pair_counts(Pm, V, Zt, org_idx, n_org) / len(draws)
                res[(sel, 'factor', k)] = dict(cnt=cnt.astype(np.float32), iscore=isc.astype(np.float32), sse=sse.astype(np.float32), n=np.bincount(org_idx, minlength=n_org))
        out['folds'][g] = dict(res=res, T=T, C=C); print('tfold', g, 'done', time.time() - t0, flush=True)
    out['meta']['runtime'] = time.time() - t0
    fn = f'{OUTDIR}/dec_{data}_{scheme}_{outer}{"_quick" if quick else ""}.pkl'; pickle.dump(out, open(fn, 'wb')); print('saved', fn, flush=True)

if __name__ == '__main__': main()
