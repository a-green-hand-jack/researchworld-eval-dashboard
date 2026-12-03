# Idea-role pilot, not a result. Paths: needs the matrix built by paper-repo code/build_mteb_matrix.py (pinned MTEB commit) at /hutian/pilot/work/mteb_wide.parquet; run from the repo root.
import numpy as np, pandas as pd
d = pd.read_csv('/hutian/pp/paper-repo/results/e1_grid.csv')
d = d[d.selector.isin(['aopt','pivqr'])].copy()
d['y'] = d.basis_measured/d.basis_closed
def fit(tr, feats):
    X = np.column_stack([np.ones(len(tr))]+[f(tr) for f in feats])
    b, *_ = np.linalg.lstsq(X, tr.y.values-1+0*tr.y.values, rcond=None) if False else np.linalg.lstsq(X[:,1:], tr.y.values-1, rcond=None)
    return b
def pred(df, b, feats):
    X = np.column_stack([f(df) for f in feats])
    return df.formula + df.basis_closed*(1 + X@b)
def share(df, p): return (np.abs(p/df.simulated-1) <= .10).mean()
F = {'1/k': lambda t: 1/t.k, '1/M': lambda t: 1/t.M, 'r/k?': lambda t: 1/np.sqrt(t.k), 'const': lambda t: np.ones(len(t))}
for names in [['const'], ['1/k'], ['const','1/k'], ['const','1/k','1/M']]:
    feats = [F[n] for n in names]
    out = []
    for trN, teN in [(80,188),(188,80)]:
        tr, te = d[d.N==trN], d[d.N==teN]
        b = fit(tr, feats)
        out.append((trN, teN, b.round(3).tolist(), round(share(te, pred(te,b,feats)),3)))
    b = fit(d, feats)
    print(names, out, 'in-sample all:', round(share(d, pred(d,b,feats)),3), 'uncalibrated', round(share(d, d.formula+d.basis_closed),3))
print()
for key in ['spectrum','coherent','sigma','M','selector']:
    r = {}
    for v, g in d.groupby(key):
        r[v] = round(float(fit(g,[F['1/k']])[0]),2)
    print(key, r)
# pre-declared test of the one-parameter form: fit c on all aopt+pivqr, by-cell share on random too
b = fit(d,[F['1/k']]); print('c',b)
a = pd.read_csv('/hutian/pp/paper-repo/results/e1_grid.csv'); r = a[a.selector=='random']
print('random share', share(r, pred(r,b,[F['1/k']])), 'closed', share(r, r.formula+r.basis_closed))
