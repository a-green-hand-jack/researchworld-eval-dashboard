"""D9: accuracy and k*(delta) by target category (descriptive; main lofo grid, factor predictor, selectors random/greedyA; no new runs).
E_cat(k) = mean over target folds of the mean over the category's targets of RMSE_t (standardised); one category contributes only the target folds that contain its targets.
CI: bootstrap over test organisations (shared weights with the main grid, 'lofo' seed), training history fixed. k* uses the same rule as the main table: first grid k with E_cat(k) <= (1+delta) E_cat(|C|).
Family: all (data, category, selector, k, delta) rows; categories with fewer than MINT targets are skipped (declared)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from analyse_main import *
MINT = 8; OUT = os.path.join(os.path.dirname(__file__), '..', 'results')

def cat_metric(P, W, key, cols, catv, c):
    tot, n = 0, 0
    for g, d in P.items():
        T = np.array(d['T']); sel = np.where(catv[T] == c)[0]
        if len(sel) == 0: continue
        S, N, _, _ = d['cfg'][key]; rm = np.sqrt((W @ S[:, sel]) / (W @ N)[:, None]); tot = tot + rm.mean(1); n += 1
    return tot / n if n else None

def main():
    rows = []
    for data in ['mteb', 'ollb']:
        D = load_mteb() if data == 'mteb' else load_ollb(); catv = np.array(D['cat'])
        pk = load_cond(data, groups_of(data)['lofo'])
        if len(pk) != 5: print('skip', data, len(pk)); continue
        G = len(pk[0]['folds']); orgs, P = pooled(pk, G)
        for g in P: P[g]['T'] = pk[0]['folds'][g]['T']
        W = boot_weights(len(orgs), seed=int.from_bytes((data + 'lofo').encode(), 'little') % (2 ** 31))
        ks = sorted(set(k[2] for k in P[0]['cfg'] if k[1] == 'factor' and k[0] == 'greedyA'))
        for c in sorted(set(catv)):
            nT = int(sum((catv[np.array(P[g]['T'])] == c).sum() for g in P))
            if nT < MINT: continue
            for sel in ['random', 'greedyA']:
                curve = {k: cat_metric(P, W, (sel, 'factor', k), None, catv, c) for k in ks}; full = curve[ks[-1]]
                for k in ks:
                    e, lo, hi = ci(curve[k]); rows.append(dict(data=data, category=c, n_targets=nT, selector=sel, k=k, E=e, lo=lo, hi=hi, E_over_full=e / ci(full)[0]))
                for dl in (0.1, 0.25):
                    ks_ = kstar(curve, ks, full, dl); p, lo, hi = ci(ks_.astype(float))
                    rows.append(dict(data=data, category=c, n_targets=nT, selector=sel, k=-1, delta=dl, kstar=p, kstar_lo=lo, kstar_hi=hi))
    pd.DataFrame(rows).to_csv(f'{OUT}/category.csv', index=False); print(len(rows), 'rows')
    d = pd.DataFrame(rows); print(d[d.k == -1].round(2).to_string())
if __name__ == '__main__': main()
