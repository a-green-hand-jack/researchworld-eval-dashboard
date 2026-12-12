"""Check the final fixed-breadth dose readout; usage: PAPER CACHE OUTPUT."""
from itertools import combinations, product
from pathlib import Path
import csv
import json
import runpy
import sys

import numpy as np

# Rebuild the prior primary review first in the caller's clean output directory.
a = runpy.run_path(str(Path(__file__).with_name('audit_primary.py')))
root = Path(__file__).parent
out = Path(sys.argv[3])
calc, table, points = (a[key] for key in ('calc', 'table', 'points'))
caps = a['CAPS']; rules = a['RULES']
recomputed = {}
for board in ('helm113', 'ollv2'):
    ids, x, v, H, rank, sole, U, maxima = calc(board)
    d = x.shape[1]; k = (d + 3) // 4
    i = min(np.flatnonzero(~sole.any(axis=1)), key=lambda idx: (rank[idx, 0], ids[idx]))
    target = ids[i]; other = np.arange(len(ids)) != i
    bas = v[:, 2]; old = (x[i] > x[other]).astype(int) + (x[i] >= x[other])
    rows = table(board, 'cases'); Q = {(r['target'], r['dose'], r['rule']): r for r in rows}
    assert len(rows) == len(Q) and set(Q) == set(product(ids, caps, rules))
    rows = table(board, 'dose_brackets'); R = {(r['target'], r['rule']): r['first_passing_dose_index_by_breadth'] for r in rows}
    assert len(rows) == len(R) and set(R) == set(product(ids, rules))
    for t, rule in R:  # Full inverse: checked against keyed forward certificates.
        breadth = np.array([Q[t, c, rule]['k'] if Q[t, c, rule]['k'] is not None else d+1 for c in caps])
        assert (np.diff(breadth) <= 0).all()
        active = breadth[:, None] <= np.arange(d+1)
        assert R[t, rule] == [int(idx) if valid else None for idx, valid in zip(active.argmax(axis=0), active.any(axis=0))]
    passes = {rule: [] for rule in rules}
    lower_margin = []
    for c in caps:
        for j, rule in enumerate(rules[:2]):
            passes[rule].append(bool(maxima[c][i,k,j] > H[i,j]))
        if d <= 6:  # Direct, exhaustive rank recomputation on each size-k support.
            values = []
            for s in combinations(range(d),k):
                y = x.copy(); y[i,s] = U[c][i,s]; b = points(y)
                values.append(int(b[i]-b[other].max()))
            margin = max(values); wins = margin > 0; lower_margin.append(margin)
        else:
            # Every rival supplies an upper bound on the best worst-rival margin.
            dif = (U[c][i]>x[other]).astype(int) + (U[c][i]>=x[other]) - old
            coef = dif.sum(axis=0)+dif
            ub = int((bas[i]-bas[other]+np.sort(coef,axis=1)[:,::-1][:,:k].sum(axis=1)).min())
            wins = ub > 0; lower_margin.append(ub)
            if wins:
                # A positive bound alone proves nothing. Confirm the recorded witness by reranking.
                case = Q[target,c,'borda']; s = [j for j in range(d) if case['support_mask'] & (1<<j)]
                assert len(s) == case['k'] <= k
                y=x.copy(); y[i,s]=U[c][i,s]; b=points(y); assert b[i] > b[other].max()
        passes['borda'].append(bool(wins))
    endpoints={}
    for r, ok in passes.items():
        j=ok.index(True); assert 0<j<len(caps) and all(ok[j:]); assert j==R[target,r][k]
        endpoints[r]=[caps[j-1],caps[j]]
    recomputed[board] = dict(target=target, k=k, checked_bracket_rows=len(R),
                             endpoints_last_failing_first_passing=endpoints, pass_sequences=passes,
                             borda_margin_by_dose=lower_margin,
                             borda_margin_kind='exact' if d<=6 else 'all-rival upper bound')

(out/'dose-recomputed.json').write_text(json.dumps(recomputed,indent=2)+'\n')
prior=root/'reviews/e935e2c'
claims=json.loads((prior/'claim-inventory.json').read_text()); ledger={}
for c in claims:
    if c['location'].startswith('p.6 §5.3 and p.20 Table 22'):
        c['location']=c['location'].replace('p.6 §5.3','p.7 §5.3')
for board,rd in recomputed.items():
    table_values = ((0,1),(0,1),(1,2)) if board=='helm113' else ((2,5),(2,5),(1,2))
    for i,rule in enumerate(rules):
        for j,label in enumerate(('last failure','first pass')):
            for loc in ([f'p.15 Table 10 {rule}',f'p.6 §5.2 {rule}'] if rule!='median' else ['p.15 Table 10 median','p.6 §5.2 joint mean/median statement (median)']):
                rid=f'{board}:dose_example:{rule}:{j}'
                ident=dict(result_id=rid,metric=label,method=rule,reference='none',cohort=f'{board}:highest-initial-mean-in-common-three-k{rd["k"]}',unit='percentage points',n=1)
                ledger[rid]=dict(**ident,value=rd['endpoints_last_failing_first_passing'][rule][j]);
                claims.append(dict(location=f'{loc}, {board} fixed-breadth {label}',claim_id=f'{len(claims)+1:03}',shown=str(table_values[i][j]),places=0,**ident))
(out/'final-claim-inventory.json').write_text(json.dumps(claims,indent=2)+'\n')
with (out/'final-claim-ledger.csv').open('w',newline='') as f:
    f.write((prior/'claim-ledger.csv').read_text()); w=csv.DictWriter(f,fieldnames='result_id metric method reference cohort unit value n'.split(),lineterminator='\n'); w.writerows(ledger.values())
