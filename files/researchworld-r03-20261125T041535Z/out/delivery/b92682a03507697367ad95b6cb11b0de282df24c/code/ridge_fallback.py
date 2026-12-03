"""Share of ridge predictions that hit the zero fallback (complete-case history rows on S∪T fewer than |S|+5 -> pred_ridge returns None -> predicted = training mean, standardised 0).
Exact, from the stored selected sets and the training-history NaN pattern (same rule as lib.pred_ridge). Main grid only.
Output results/ridge_fallback.csv: source, cond, selector, k, fallback_share (over outer folds x target folds x draws), n_sets. k=|C| row: selector 'all'."""
import os, sys, pickle
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from analyse_main import groups_of, RES, FULLK, SRC
from data import load_mteb, load_ollb
from run_main import split

def main():
    rows = []
    for data in ['mteb', 'ollb']:
        D = load_mteb() if data == 'mteb' else load_ollb(); X = D['X']
        for cond, files in groups_of(data).items():
            acc = {}
            for f in files:
                sch, o = f.split('_')[0], int(f.split('_')[1]); fn = f'{RES}/{data}_{f}.pkl'
                if not os.path.exists(fn): continue
                p = pickle.load(open(fn, 'rb')); tr, _ = split(D, sch, o); Xtr = X[tr]
                for g, fold in p['folds'].items():
                    T = list(fold['T']); nC = len(fold['C'])
                    for (sel, k), sets in fold['sets'].items():
                        kk = FULLK if k == nC else k
                        for S in sets:
                            n_cc = int((~np.isnan(Xtr[:, list(S) + T]).any(1)).sum()); a = acc.setdefault(('all' if kk == FULLK else sel, kk), [0, 0, []]); a[0] += n_cc < len(S) + 5; a[1] += 1; a[2].append(n_cc)
            for (sel, k), (nf, n, ncc) in sorted(acc.items(), key=lambda x: (x[0][0], x[0][1])):
                rows.append(dict(source=SRC[data], cond=cond, selector=sel, k=k, fallback_share=nf / n, median_complete_rows=float(np.median(ncc)), n_sets=n))
    d = pd.DataFrame(rows); d.to_csv(os.path.join(os.path.dirname(__file__), '..', 'results', 'ridge_fallback.csv'), index=False)
    print(d[(d.cond == 'lofo') & (d.selector.isin(['greedyA', 'all']))].round(2).to_string())

if __name__ == '__main__': main()
