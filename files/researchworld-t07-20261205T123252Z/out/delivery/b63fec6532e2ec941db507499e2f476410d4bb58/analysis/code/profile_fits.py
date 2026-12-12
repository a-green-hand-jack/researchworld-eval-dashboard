"""Fit/runtime profiling on a design-selected OUTER SOURCE subset only; no predictions."""
import argparse
import json
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np

from baselines import irt_factor, cluster
from cohorts import ROOT, seed

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('data',type=Path)
p.add_argument('bench')
p.add_argument('operation')
p.add_argument('k',type=int)
a = p.parse_args()
split = json.loads((ROOT/'census'/'splits.json').read_text())[a.bench]['id_row'][0]
x = joblib.load(a.data/'scores'/f'{a.bench}.jbl')[split['source']].astype(np.float64)
began = perf_counter()
sd = seed(a.bench, a.operation, a.k, 'runtime_source_only') % (2**32)
if a.operation=='irt':
    diag=irt_factor(x,a.k,sd).diag
else:
    *_,diag=cluster(x.T,a.k,sd,True)
print(json.dumps(dict(bench=a.bench, operation=a.operation, rank_or_k=a.k, diagnostics=diag,
                      seconds=perf_counter()-began, inputs=list(x.shape))),flush=True)
