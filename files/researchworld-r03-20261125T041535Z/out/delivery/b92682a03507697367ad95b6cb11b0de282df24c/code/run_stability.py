"""T6 / E9: stability and generalisation of the selected set S when the factor model is estimated from bootstrap histories, by history size.
usage: run_stability.py DATA OUTER [--quick]   (lofo outer folds, partition seed 7, same test models and target folds as the main grid)
For size f in {1.0, .5, .25} (row subsample of the lofo history, seeded) and b = 1..B (B=20 bootstrap histories = rows resampled with replacement from that subsample):
  standardise on the bootstrap history, fit FA at the FIXED rank r0 = rank chosen by the main grid for this outer fold (isolates parameter-estimation noise from rank selection),
  S_b = greedy A-optimal (W=I, standardised) for each target fold g and k in {4,8,16}; random S: the same 6 draws as the main grid; both evaluated with the plug-in predictor of the same FA_b on the test models.
Output: errors are in the MAIN grid's standardised units (training sd of the full lofo history) so that they are comparable with curves.csv.
Stored per (size, g, k): S_b for every b, per-b RMSE (mean over targets, pooled over test models) for greedyA and random, and the org-level sse averaged over b (bootstrap over test orgs in analyse_stability.py).
Fixed-S comparators: S* = greedy selection from the full unperturbed history FA (size 1.0 fit on all rows) evaluated with each FA_b (`star`), isolating the cost of a noisy S from the cost of noisy predictor parameters.
Output: /hutian/data/results/st_<data>_<outer>.pkl"""
import sys, os, pickle, time
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from exp import *
from data import *
from lib import FA, greedy_select, gauss_cond, col_stats
from run_main import split, OUTDIR, KS as KS_MAIN

SIZES = [1.0, 0.5, 0.25]; KS = [4, 8, 16]; B = 20

def main():
    data, outer = sys.argv[1], int(sys.argv[2]); quick = '--quick' in sys.argv
    D = load_mteb() if data == 'mteb' else load_ollb()
    train, test = split(D, 'lofo', outer); X = D['X']; Xtr = X[train]
    mu0, sd0 = col_stats(Xtr); meta0 = pickle.load(open(f'{OUTDIR}/{data}_lofo_{outer}.pkl', 'rb'))['meta']; r0 = meta0['r_ll']
    assert np.allclose(meta0['sd'], sd0)
    uo, org_idx = np.unique(D['org'][test], return_inverse=True); n_org = len(uo); tf = target_folds(D['cat']); P = list(range(X.shape[1])); t0 = time.time()
    Zte0 = (X[test] - mu0) / sd0
    fa_star = FA(r0, iters=150).fit((Xtr - mu0) / sd0); Sig_star = fa_star.cov()
    out = dict(meta=dict(data=data, outer=outer, r0=r0, sizes=SIZES, ks=KS, B=B, orgs=list(uo), n_test=len(test)), cells={})
    nb = B if not quick else 2
    for si, f in enumerate(SIZES):
        rng_s = np.random.default_rng(seed_of(data, 'stab', outer, f)); sub = np.sort(rng_s.choice(len(Xtr), int(round(f * len(Xtr))), replace=False))
        for b in range(nb):
            rng = np.random.default_rng(seed_of(data, 'stab', outer, f, b)); rows = sub[rng.integers(0, len(sub), len(sub))]
            Xb = Xtr[rows]; mub, sdb = col_stats(Xb); fa = FA(r0, iters=150).fit((Xb - mub) / sdb); Sig = fa.cov(); Zb_te = (X[test] - mub) / sdb
            for g in range(5 if not quick else 1):
                T = tf[g]; C = [j for j in P if j not in T]
                for k in KS:
                    Ss = {'greedyA': greedy_select(Sig, C, T, k, 'A'), 'star': greedy_select(Sig_star, C, T, k, 'A')}
                    for d in range(6): Ss[f'random{d}'] = list(np.random.default_rng(seed_of(data, 'lofo', outer, 'random', k, d)).choice(C, size=k, replace=False))
                    for nm, S in Ss.items():
                        Pz = gauss_cond(Sig, fa.mu, Zb_te[:, S], S, T)                                            # b-standardised
                        Pm = (mub[T] + sdb[T] * Pz - mu0[T]) / sd0[T]                                              # -> main-grid units
                        E = (Pm - Zte0[:, T]) ** 2; sse = np.zeros((n_org, len(T))); np.add.at(sse, org_idx, E)
                        out['cells'][(f, g, k, b, nm)] = dict(S=S, rmse=float(np.mean(np.sqrt(E.mean(0)))), sse=sse.astype(np.float32))
        print('size', f, 'done', time.time() - t0, flush=True)
    out['meta']['n'] = np.bincount(org_idx, minlength=n_org); out['meta']['runtime'] = time.time() - t0
    fn = f'{OUTDIR}/st_{data}_{outer}{"_quick" if quick else ""}.pkl'; pickle.dump(out, open(fn, 'wb')); print('saved', fn, flush=True)

if __name__ == '__main__': main()
