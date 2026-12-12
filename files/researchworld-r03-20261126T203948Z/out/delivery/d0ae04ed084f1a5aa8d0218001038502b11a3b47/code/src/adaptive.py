"""Empirical adaptivity test (Brief second tier). After the first two A-optimal benchmarks, each new model chooses its next benchmark from the pool
by uncertainty in W: B bootstrap fits of the history (families resampled, rank = the fold's design rank) each predict the model's score on every
unobserved pool column given the scores seen so far; the column with the largest disagreement across the B fits (query-by-committee) is run next.
This uses the model's own observed scores, unlike every one-shot rule. Final prediction: the main PPCA arm (fold-chosen rank per k), same
protocol, same T, same test models, so it pairs with the greedyA/random PPCA rows of the main run.
usage: python -m src.adaptive MATRIX SPLIT RUN_DIR OUT.parquet [--shard i/n] [--B 10]"""
import os, glob, pickle, argparse, re
import numpy as np, pandas as pd
from . import fa
from .protocol import load_matrix, groups_of

KSA = (3, 4, 5, 6, 8, 10, 12, 16, 20, 24)
K0 = 2


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('matrix'); ap.add_argument('split'); ap.add_argument('run'); ap.add_argument('out')
    ap.add_argument('--shard', default='0/1'); ap.add_argument('--B', type=int, default=10)
    a = ap.parse_args(); si, sn = map(int, a.shard.split('/'))
    X, meta = load_matrix(a.matrix); Xv = X.values; g = groups_of(meta, a.split)
    rows = []
    for fi, fn in enumerate(sorted(glob.glob(os.path.join(a.run, 'fold_*.pkl')))):
        if fi % sn != si: continue
        f = pickle.load(open(fn, 'rb')); grp = f['group']; gi = int(re.search(r'fold_(\d+)', fn).group(1))
        hist_idx = np.where(g != grp)[0]; Xh = Xv[hist_idx]; hg = np.asarray(g[hist_idx]).astype(str)
        Z, mask, mu, sd = fa.standardise(Xh); assert np.allclose(mu, f['mu'])
        rng = np.random.default_rng(gi + 12345); ug = np.unique(hg)
        ens = []
        for b in range(a.B):
            pick = rng.choice(ug, len(ug)); idx = np.concatenate([np.where(hg == u)[0] for u in pick])
            ens.append(fa.fit_fa(Z[idx], mask[idx], f['r_design'], n_iter=100))
        fits = {r: fa.fit_fa(Z, mask, r, n_iter=200) for r in set(f['rank_k'].values())}
        truth = f['truth']; N = truth.shape[1]
        for rep in f['reps']:
            if not rep['name'].startswith('rand'): continue
            T = rep['T']; Cp = np.array([j for j in range(N) if j not in set(T)])
            go = rep['orders']['greedyA']
            for ti, mdl in enumerate(f['test_models']):
                S = list(go[:K0]); path = {}
                while len(S) < max(KSA):
                    zS = truth[ti:ti + 1, S]
                    pred = []
                    for W, psi in ens:
                        m, _ = fa.posterior_new(W, psi, np.array(S), zS); pred.append((m @ W[Cp].T)[0])
                    dis = np.var(np.array(pred), 0); dis[np.isin(Cp, S)] = -1
                    S.append(int(Cp[int(np.argmax(dis))]))
                    if len(S) in KSA: path[len(S)] = list(S)
                    if len(S) == K0 + 1 and K0 + 1 in KSA: path[K0 + 1] = list(S)
                for k, Sk in path.items():
                    r = min(f['rank_k'], key=lambda x: abs(np.log(x) - np.log(k))); W, psi = fits[f['rank_k'][r]]
                    Sk = np.array(Sk); P, _ = fa.predict_fa(W, psi, Sk, T, truth[ti:ti + 1, Sk])
                    err = P - truth[ti:ti + 1, T]; sdT = f['sd'][T]
                    rows.append((grp, mdl, rep['name'], 'adaptive_qbc', 0, k, 'ppca', float((err ** 2).mean()), float(((err * sdT) ** 2).mean()), float(err.mean()), float((err * sdT).mean())))
        print('fold', fi, grp, len(rows), flush=True)
    pd.DataFrame(rows, columns=['group', 'model', 'rep', 'sel', 'draw', 'k', 'arm', 'mse_z', 'mse_raw', 'agg_z', 'agg_raw']).to_parquet(a.out + f'.shard{si}.parquet')


if __name__ == '__main__':
    main()
