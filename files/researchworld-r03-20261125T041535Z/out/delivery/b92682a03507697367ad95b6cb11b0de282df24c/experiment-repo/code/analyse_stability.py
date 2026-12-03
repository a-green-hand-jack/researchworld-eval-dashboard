"""T6 / E9 aggregation -> results/stability.csv: selection stability (pairwise Jaccard of S_b over bootstrap histories, overlap with the full-history set S*) and generalisation
(error of greedyA / random / S* evaluated with each bootstrap FA, delta_sel = random - greedyA), by history size and k. Intervals: bootstrap over test organisations (pooled over the 5 lofo outer folds,
B=1000, weights shared by all arms so differences are paired); stability numbers are means over target folds, bootstrap histories and outer folds; their interval is a bootstrap over the 25 (outer fold x target fold) units (the B=20 bootstrap histories are averaged inside a unit); `sd_over_b_and_folds` is the SD of the underlying pairs/draws (spread, not an interval)."""
import sys, os, pickle, itertools, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from analyse_main import boot_weights, ci, RES, OUT, SRC

RNG = np.random.default_rng(5)
def ub(u):
    """95 % interval of the mean over the 25 units (outer fold x target fold): bootstrap over units. Stability is a property of the history draw, not of test organisations."""
    u = np.asarray(u); m = [u[RNG.integers(0, len(u), len(u))].mean() for _ in range(2000)]; return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))

def main():
    rows = []
    for data in ['mteb', 'ollb']:
        fs = [f'{RES}/st_{data}_{o}.pkl' for o in range(5)]
        if not all(os.path.exists(f) for f in fs): continue
        pk = [pickle.load(open(f, 'rb')) for f in fs]; m = pk[0]['meta']; sizes, ks, B = m['sizes'], m['ks'], m['B']
        orgs = sorted(set(o for p in pk for o in p['meta']['orgs'])); oi = {o: i for i, o in enumerate(orgs)}
        W = boot_weights(len(orgs), seed=int.from_bytes((data + 'stab').encode(), 'little') % (2 ** 31))
        for f in sizes:
            for k in ks:
                num = {a: 0 for a in ['greedyA', 'random', 'star']}; jac, ovl = [], []; spread = {a: [] for a in num}
                ngs = 0; N = np.zeros(len(orgs)); Sg = {a: [] for a in num}
                Spool = {a: [None] * 5 for a in num}; Npool = np.zeros(len(orgs)); unit_j, unit_o = [], []     # pooled over outer folds by organisation (same rule as analyse_main.pooled)
                for p in pk:
                    idx = [oi[o] for o in p['meta']['orgs']]; n = np.zeros(len(orgs)); np.add.at(n, idx, p['meta']['n']); Npool += n
                    for g in range(5):
                        acc = {a: 0 for a in num}
                        for b in range(B):
                            for a in ['greedyA', 'star']: acc[a] = acc[a] + p['cells'][(f, g, k, b, a)]['sse'] / B
                            acc['random'] = acc['random'] + sum(p['cells'][(f, g, k, b, f'random{d}')]['sse'] for d in range(6)) / (6 * B)
                            for a in ['greedyA', 'star']: spread[a].append(p['cells'][(f, g, k, b, a)]['rmse'])
                            spread['random'].append(np.mean([p['cells'][(f, g, k, b, f'random{d}')]['rmse'] for d in range(6)]))
                        full = np.zeros((len(orgs), acc['greedyA'].shape[1]))
                        for a in num:
                            S_ = np.zeros_like(full); np.add.at(S_, idx, acc[a]); Spool[a][g] = S_ if Spool[a][g] is None else Spool[a][g] + S_
                        sets = [set(p['cells'][(f, g, k, b, 'greedyA')]['S']) for b in range(B)]; star = set(p['cells'][(f, g, k, 0, 'star')]['S'])
                        j_ = [len(x & y) / len(x | y) for x, y in itertools.combinations(sets, 2)]; o_ = [len(x & star) / k for x in sets]
                        jac += j_; ovl += o_; unit_j.append(np.mean(j_)); unit_o.append(np.mean(o_))
                E = {}
                for a in num:
                    tot = 0
                    for g in range(5): tot = tot + np.sqrt((W @ Spool[a][g]) / (W @ Npool)[:, None]).mean(1)
                    E[a] = tot / 5
                for a in num:
                    e, lo, hi = ci(E[a]); rows.append(dict(source=SRC[data], size=f, k=k, quantity=f'E_{a}', value=e, lo=lo, hi=hi, sd_over_b_and_folds=float(np.std(spread[a]))))
                for nm, v in [('delta_sel = E_random - E_greedyA', E['random'] - E['greedyA']), ('E_greedyA - E_star (cost of a noisy S)', E['greedyA'] - E['star'])]:
                    e, lo, hi = ci(v); rows.append(dict(source=SRC[data], size=f, k=k, quantity=nm, value=e, lo=lo, hi=hi, sd_over_b_and_folds=np.nan))
                rows.append(dict(source=SRC[data], size=f, k=k, quantity='mean pairwise Jaccard of S_b', value=float(np.mean(jac)), lo=ub(unit_j)[0], hi=ub(unit_j)[1], sd_over_b_and_folds=float(np.std(jac))))
                rows.append(dict(source=SRC[data], size=f, k=k, quantity='overlap |S_b ∩ S*|/k', value=float(np.mean(ovl)), lo=ub(unit_o)[0], hi=ub(unit_o)[1], sd_over_b_and_folds=float(np.std(ovl))))
    pd.DataFrame(rows).to_csv(f'{OUT}/stability.csv', index=False); print(len(rows))

if __name__ == '__main__': main()
