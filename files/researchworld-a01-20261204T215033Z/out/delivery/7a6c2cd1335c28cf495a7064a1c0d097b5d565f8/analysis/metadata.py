#!/usr/bin/env python3
"""Regenerate population metadata and source-mean checks from pinned inputs."""
import json, platform
import numpy as np,pandas as pd,scipy,pyarrow
from audit import load,scores,ranks
out={}
for name in ['helm','openllm']:
    X,ids,cols=load(name)
    if name=='helm':
        rows=json.load(open('data/helm.json'))['rows']
        actual=np.array([[c['value'] for c in row[2:]] for row in rows],float)
        good=np.isfinite(actual).all(axis=1); official=np.array([row[1]['value'] for row in rows])[good]; actual=actual[good]
    else:
        d=pd.read_parquet('data/openllm.parquet'); actual=d[cols].to_numpy(float)/100; good=np.isfinite(actual).all(axis=1);actual=actual[good]; official=d.loc[good,'Average ⬆️'].to_numpy()/100
    err=float(np.max(np.abs(official-actual.mean(axis=1))))
    R=np.stack([ranks(v) for v in scores(X)],axis=1)
    out[name]={'n':len(X),'m':len(cols),'task_columns':cols,'rank1_counts':[int(sum(R[:,j]==1)) for j in range(3)],'matched_n':int(((R.min(axis=1)<=20)&(R.min(axis=1)>1)).sum()),'source_mean_max_abs_error':err}
out['environment']={'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'pandas':pd.__version__,'pyarrow':pyarrow.__version__}
json.dump(out,open('results/metadata.json','w'),indent=2)
print(json.dumps({k:v['source_mean_max_abs_error'] for k,v in out.items() if k!='environment'}))
