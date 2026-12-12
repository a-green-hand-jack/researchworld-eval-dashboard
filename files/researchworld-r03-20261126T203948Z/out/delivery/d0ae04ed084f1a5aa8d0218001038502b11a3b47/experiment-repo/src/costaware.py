"""Cost-aware selection at equal budget. Selectors: random (20 draws), greedyA (one-shot A-optimal, cost-blind, the main-run order), costA (A-optimal gain per unit cost).
For each budget B (multiples of the mean pool-column cost) a selector spends B on its order in two ways: fill=prefix, the longest prefix with cumulative cost <= B (at least one column);
fill=skip, walk down the order and take every column that still fits (an unaffordable column is skipped, not a stop);
the final prediction is the main PPCA arm (fold-chosen rank, as in src.adaptive). Same folds, T and test models as the main run.
usage: python -m src.costaware MATRIX SPLIT RUN_DIR OUT_PREFIX [--shard i/n]"""
import os, glob, pickle, argparse, re
import numpy as np, pandas as pd
from . import fa, design
from .protocol import load_matrix, groups_of
from .costs import column_cost

BUDGETS = (1, 2, 3, 4, 6, 8, 12, 16, 24)     # in units of the mean cost of a pool column
N_RAND = 20


def main():
    ap = argparse.ArgumentParser(); [ap.add_argument(x) for x in ('matrix', 'split', 'run', 'out')]; ap.add_argument('--shard', default='0/1')
    a = ap.parse_args(); si, sn = map(int, a.shard.split('/'))
    X, meta = load_matrix(a.matrix); Xv = X.values; g = groups_of(meta, a.split); cost = column_cost(a.matrix, list(X.columns))
    rows = []
    for fi, fn in enumerate(sorted(glob.glob(os.path.join(a.run, 'fold_*.pkl')))):
        if fi % sn != si: continue
        f = pickle.load(open(fn, 'rb')); grp = f['group']; gi = int(re.search(r'fold_(\d+)', fn).group(1))
        Xh = Xv[np.where(g != grp)[0]]; Z, mask, mu, sd = fa.standardise(Xh); assert np.allclose(mu, f['mu'])
        fits = {r: fa.fit_fa(Z, mask, r, n_iter=200) for r in set(f['rank_k'].values())}
        truth = f['truth']; N = truth.shape[1]; rng = np.random.default_rng(gi + 777)
        for rep in f['reps']:
            if not rep['name'].startswith('rand'): continue
            T = rep['T']; Cp = np.array([j for j in range(N) if j not in set(T)]); unit = cost[Cp].mean()
            orders = [('greedyA', 0, list(rep['orders']['greedyA'])), ('costA', 0, design.order_greedy_A(f['W'], f['psi'], Cp, T, cost=cost))]
            orders += [('random', d, list(rng.permutation(Cp))) for d in range(N_RAND)]
            for sel, d, o in orders:
                cum = np.cumsum(cost[o])
                for B, fill in [(B, fl) for B in BUDGETS for fl in ('prefix', 'skip')]:
                    if fill == 'prefix': Sk = np.array(o[:max(1, int((cum <= B * unit).sum()))])
                    else:
                        Sk, tot = [], 0.0
                        for j in o:
                            if tot + cost[j] <= B * unit: Sk.append(j); tot += cost[j]
                        Sk = np.array(Sk if Sk else [o[int(np.argmin(cost[o]))]])
                    k = len(Sk); spent = float(cost[Sk].sum()) / unit
                    r = min(f['rank_k'], key=lambda x: abs(np.log(x) - np.log(k))); W, psi = fits[f['rank_k'][r]]
                    P, _ = fa.predict_fa(W, psi, Sk, T, truth[:, Sk])
                    err = P - truth[:, T]; sdT = f['sd'][T]
                    for ti, mdl in enumerate(f['test_models']):
                        rows.append((grp, mdl, rep['name'], sel, d, fill, B, k, spent, float((err[ti] ** 2).mean()), float(((err[ti] * sdT) ** 2).mean())))
        print('fold', fi, grp, len(rows), flush=True)
    pd.DataFrame(rows, columns=['group', 'model', 'rep', 'sel', 'draw', 'fill', 'budget', 'k', 'cost_used', 'mse_z', 'mse_raw']).to_parquet(a.out + f'.shard{si}.parquet')


if __name__ == '__main__':
    main()
