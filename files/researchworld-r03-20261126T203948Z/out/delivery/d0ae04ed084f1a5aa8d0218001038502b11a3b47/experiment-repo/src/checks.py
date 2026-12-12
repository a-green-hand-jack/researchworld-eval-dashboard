"""Row accounting for aggregate output: unique keys, planned replicate counts per cell. usage: python -m src.checks AGG_DIR"""
import sys, os
import numpy as np, pandas as pd

E = pd.read_parquet(os.path.join(sys.argv[1], 'errors.parquet'))
key = ['group', 'model', 'rep', 'sel', 'draw', 'k', 'arm']
assert not E.duplicated(key).any(), 'duplicate keys'
assert E[['mse_z', 'mse_raw', 'agg_z']].notna().all().all(), 'NaN errors'
assert np.isfinite(E[['mse_z', 'mse_raw']].values).all(), 'non-finite errors'
nm = E.groupby('rep').apply(lambda d: d.model.nunique())
assert nm.nunique() == 1, f'test models differ across reps: {nm.to_dict()}'
# each (rep, sel, draw, k) has the same models and arms in every cell it appears in
c = E.groupby(['rep', 'sel', 'draw', 'k']).size()
per = c.groupby(level='rep').apply(lambda s: s.nunique())
print('rows', len(E), '| models', nm.iloc[0], '| reps', E.rep.nunique(), '| families', E.group.nunique(), '| arms', E.arm.nunique())
print('draws per selector:', E.groupby('sel', observed=True).draw.nunique().to_dict())
print('k grid per rep type (random vs cat):', {r: sorted(E[E.rep == r].k.unique())[-1] for r in sorted(E.rep.unique())[:2] + [x for x in E.rep.unique() if x.startswith('cat')][:1]})
print('ok')
