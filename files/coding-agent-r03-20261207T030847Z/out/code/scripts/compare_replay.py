"""Compare a fresh full regeneration against the reference result set (ignore measured timing)."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

root=Path(sys.argv[1]); refs=Path('.')
paths=['results/'+n+'.csv' for n in ('curve','paired','thresholds','stress','influence','exact','complement','fit_summary')]
paths+=['runs/'+n for n in ['loss.csv.gz','eligible.csv.gz','atomic.csv.gz','complement.csv.gz','terminal.csv']]
for name in paths:
    p,q=(pd.read_csv(r/name) for r in (refs,root))
    if name.endswith('fit_summary.csv'):
        p=p.drop(columns=['elapsed','cpu','max_rss']); q=q.drop(columns=['elapsed','cpu','max_rss'])
    assert p.shape==q.shape and list(p.columns)==list(q.columns), name
    for col in p.columns:
        if pd.api.types.is_numeric_dtype(p[col]):
            assert np.allclose(p[col],q[col],rtol=1e-11,atol=1e-8,equal_nan=True),(name,col)
        else: assert p[col].equals(q[col]),(name,col)
    print('match',name,len(p))
t1,t2=(json.loads((r/'results/tokens.json').read_text()) for r in (refs,root))
for k in ['CpuMinutes','Mem']: t1.pop(k); t2.pop(k)
assert t1==t2
assert json.loads((refs/'runs/expected.json').read_text())==json.loads((root/'runs/expected.json').read_text())
print('identical plan and rounded non-timing manuscript numbers')
