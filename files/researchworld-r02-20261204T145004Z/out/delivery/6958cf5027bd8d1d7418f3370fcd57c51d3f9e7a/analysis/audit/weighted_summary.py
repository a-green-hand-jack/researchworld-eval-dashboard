"""Paired numerical HPD sensitivity on precisely the same outer cases.
Descriptive 95% pointwise paired Student intervals; not new efficacy tests."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from .finite_summary import export_cell,fit_arrays,metric,mean_ci
from .factorial import CONFIG
from .common import jsonl


def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True)
    p.add_argument('--base',type=Path,required=True); p.add_argument('--weighted',type=Path,required=True); a=p.parse_args()
    conf=json.loads(CONFIG.read_text()); rows=[]
    keys=['rep','level','policy','context','score'];
    for c in conf['cells']:
        meta=export_cell(c)
        file=f"cell-{c['id']:02d}.parquet"
        x,_=fit_arrays(a.base/file,c['p']); y,_=fit_arrays(a.weighted/file,c['p'])
        # Every non-HPD value must be byte-for-byte unchanged at the numeric table level.
        d,e=pd.read_parquet(a.base/file),pd.read_parquet(a.weighted/file)
        d=d.loc[~d.score.str.endswith('hpd')].sort_values(keys).reset_index(drop=True)
        e=e.loc[~e.score.str.endswith('hpd')].sort_values(keys).reset_index(drop=True)
        pd.testing.assert_frame_equal(d,e,check_exact=True)
        for m in ('deficit','volume','coverage','coverage_tight','coverage_diffuse','volume_diffuse','saturated_diffuse','fallback_diffuse'):
            for policy in ('pooled','group'):
                for level in (80,90,95):
                    for sc in ('aware_hpd','common_hpd'):
                        before=metric(x,level,policy,sc,m).astype(float); after=metric(y,level,policy,sc,m).astype(float)
                        rows.append(meta | dict(level=level,policy=policy,score=sc,metric=m,base=float(before.mean()),
                                             weighted=float(after.mean()),**mean_ci(after-before)))
    jsonl(a.out/'sensitivity.jsonl',rows)


if __name__=='__main__':
    main()
