"""results/claims.csv: each headline claim with its scope, the share of grid cells where it holds, the failing cells, the uncertainty, and a
leave-one-family-out check. Contrast convention: diff = A - B on z-MSE (positive: A has higher error).
usage: python -m src.claims OUT.csv matrix|split|AGG_DIR|SUM_DIR [...]"""
import sys, os
import numpy as np, pandas as pd

CL = [('sel_greedyA', 'greedyA has lower error than random selection (PPCA inference)', 'random-vs-greedyA|ppca', +1),
      ('sel_wrapper', 'wrapper selection has lower error than random (PPCA inference)', 'random-vs-wrapper|ppca', +1),
      ('sel_qr', 'pivoted-QR selection has lower error than random (PPCA inference)', 'random-vs-qr|ppca', +1),
      ('sel_highvar', 'highest-variance selection has lower error than random (PPCA inference)', 'random-vs-highvar|ppca', +1),
      ('inf_ridge', 'ridge inference has lower error than PPCA (random selection)', 'ridge-vs-ppca|random', -1),
      ('inf_softimp', 'Soft-Impute has lower error than PPCA (random selection)', 'softimp-vs-ppca|random', -1),
      ('inf_offset', 'column mean + offset has lower error than PPCA (random selection)', 'offset-vs-ppca|random', -1),
      ('joint', 'greedyA + ridge has lower error than random + PPCA', 'greedyA+ridge-vs-random+ppca', -1)]
PAIR = {'random-vs-greedyA|ppca': (('random', 'ppca'), ('greedyA', 'ppca')), 'random-vs-wrapper|ppca': (('random', 'ppca'), ('wrapper', 'ppca')),
        'random-vs-qr|ppca': (('random', 'ppca'), ('qr', 'ppca')), 'random-vs-highvar|ppca': (('random', 'ppca'), ('highvar', 'ppca')),
        'ridge-vs-ppca|random': (('random', 'ridge'), ('random', 'ppca')), 'softimp-vs-ppca|random': (('random', 'softimp'), ('random', 'ppca')),
        'offset-vs-ppca|random': (('random', 'offset'), ('random', 'ppca')), 'greedyA+ridge-vs-random+ppca': (('greedyA', 'ridge'), ('random', 'ppca'))}
rows = []
for spec in sys.argv[2:]:
    matrix, split, agg, sm = spec.split('|')
    P = pd.read_csv(os.path.join(sm, 'paired.csv'))
    E = pd.read_parquet(os.path.join(agg, 'errors.parquet'), columns=['group', 'model', 'rep', 'sel', 'arm', 'k', 'mse_z'])
    E = E[E.rep.str.startswith('rand')]
    M = E.groupby(['group', 'model', 'sel', 'arm', 'k'], observed=True).mse_z.mean()
    for cid, text, pair, sign in CL:
        p = P[P.pair == pair].sort_values('k')
        if not len(p): continue
        # a selection contrast is void where S is the whole pool (k = |C \\ T|): identical sets, difference exactly 0
        degen = (p['diff'].abs() < 1e-6) & ((p.hi - p.lo) < 1e-5) if sign and cid.startswith('sel') else pd.Series(False, index=p.index)
        p = p[~degen]
        # holds: the CI excludes zero on the claimed side
        hold = (p.lo > 0) if sign > 0 else (p.hi < 0)
        wrong = (p.hi < 0) if sign > 0 else (p.lo > 0)
        (sa, aa), (sb, ab) = PAIR[pair]
        ma = M.xs((sa, aa), level=('sel', 'arm')); mb = M.xs((sb, ab), level=('sel', 'arm'))
        df = (ma - mb).rename('d').reset_index()
        # leave-one-family-out: at the cells where the claim holds, does the pooled paired difference keep its sign after dropping each family
        flips = {}; hk = set(p.k[hold])
        for k, g in df.groupby('k'):
            if k not in hk: continue
            tot = g.d.sum(); n = len(g); fam = g.groupby('group').d.agg(['sum', 'count'])
            loo = (tot - fam['sum']) / (n - fam['count'])
            ok = (loo * sign > 0).all()
            if not ok: flips[int(k)] = list(loo.index[(loo * sign <= 0)])[:3]
        rows.append(dict(matrix=matrix, split=split, claim_id=cid, claim=text,
                         scope='family-clustered 95% bootstrap CI excludes 0 on the claimed side; k grid up to kmax; random20 targets, nested-CV tuned arms',
                         n_cells=len(p), n_void_cells_excluded=int(degen.sum()), n_cells_hold=int(hold.sum()), hold_k=' '.join(str(int(x)) for x in p.k[hold]),
                         fail_k_inconclusive=' '.join(str(int(x)) for x in p.k[~hold & ~wrong]), fail_k_reversed=' '.join(str(int(x)) for x in p.k[wrong]),
                         diff_at_k3=float(p[p.k == 3].iloc[0]['diff']) if (p.k == 3).any() else np.nan,
                         diff_at_k10=float(p[p.k == 10].iloc[0]['diff']) if (p.k == 10).any() else np.nan,
                         diff_at_kmax=float(p.iloc[-1]['diff']), ci_at_kmax=f"[{p.iloc[-1].lo:.3f},{p.iloc[-1].hi:.3f}]",
                         loo_family_sign_flips_at_k=';'.join(f'{k}:{"+".join(v)}' for k, v in flips.items()) or 'none'))
pd.DataFrame(rows).to_csv(sys.argv[1], index=False); print(pd.DataFrame(rows).drop(columns=['scope', 'claim']).to_string())
