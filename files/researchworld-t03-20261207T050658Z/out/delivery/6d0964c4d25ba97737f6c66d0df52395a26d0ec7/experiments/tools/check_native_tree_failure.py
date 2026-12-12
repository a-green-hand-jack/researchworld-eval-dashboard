#!/usr/bin/env python3
"""Post-lock diagnostic only: independently verify the exact oracle on a failed native alternative."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.data import FEATURES
from audit.estimators import Runner, leaf_paths, leaf_shap
from audit.pipeline import load_fit


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--data',type=Path,required=True)
    a=p.parse_args()
    out=[]
    for shard in sorted((a.work/'shards').glob('PD_GBT_*')):
        diag=json.loads((shard/'diagnostics.json').read_text())
        for failure in diag['errors']:
            if failure['id']!=['TREE_NATIVE',0,-1]:
                continue
            f,b=load_fit(a.data,a.work,'PD','GBT')
            rows=pd.read_parquet(a.data/'PD_test.parquet')
            x=rows[rows.group_id.eq(failure['case'])][list(FEATURES['PD'])].to_numpy()
            assert x.shape==(1,8)
            r=Runner(f,b)
            fx=float(f(x)[0]); reference=r.exact(x[0],fx,'enum')['phi']
            independent=leaf_shap(leaf_paths(f.model),b,x[0])
            native=r.tree.shap_values(x,check_additivity=False)[0]+0.
            tree_raw=float(r.tree.model.predict(x)[0])
            out.append({'case':failure['case'],'shard':shard.name,'status':'post_lock_diagnostic',
                        'enumeration_vs_leaf_max_abs':float(np.max(np.abs(independent-reference))),
                        'native_model_vs_executed_score_abs':abs(tree_raw-fx),
                        'native_attribution_plus_base_vs_executed_score_abs':float(abs(native.sum()+r.tree.expected_value-fx)),
                        'native_admissible':False,'oracle_status':'unchanged_exact_enumeration'})
    print(json.dumps(out,indent=2))


if __name__=='__main__':
    main()
