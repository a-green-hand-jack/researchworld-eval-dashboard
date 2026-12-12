"""Summarize common remaining targets in exploratory deployment control.

This is a post-panel intersection, different at every budget; unlike the
fixed-role audit it cannot define a comparable cross-budget frontier.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from run import load_inputs
from summary import group_frame, summarize_pair


def common_remaining(cases, canonical, out):
    scores, groups, _ = load_inputs(canonical,'mteb')
    groups = pd.factorize(groups.group_link,sort=True)[0]
    y = scores.to_numpy()
    frames = []
    for path in sorted(cases.glob('f*/deploy.json')):
        spec = json.loads(path.read_text())
        with np.load(path.with_suffix('.npz')) as a:
            ids, pred = a['ids'], a['pred']
        policies = ['fva','mask_trace','pooled']
        for k in spec['budgets'][1:]:
            index = {v['policy']:i for i,v in enumerate(spec['keys']) if v['k']==k}
            common = np.isfinite(pred[[index[p] for p in policies]]).all(0)
            ok = common.any(1)
            n = common.sum(1)[ok]
            for p in policies:
                c = np.where(common,pred[index[p]],np.nan)[ok]
                mae = np.nansum(np.abs(y[ids[ok]]-np.clip(c,0,1)),axis=1)/n
                frames.append(pd.DataFrame(dict(row=ids[ok],group=groups[ids[ok]],episode='deploy_common',
                                      k=k,policy=p,mae=mae,targets=n)))
    rows = pd.concat(frames,ignore_index=True)
    results = []
    for k, frame in rows.groupby('k'):
        f = frame.loc[frame.policy=='fva']
        for p in ('mask_trace','pooled'):
            rhs = frame.loc[frame.policy==p]
            results.append(summarize_pair(f,rhs,dict(k=k,lhs='fva',rhs=p,
                      cohort='post_panel_three_way_intersection',contrast_kind='deployment_diagnostic')))
    out.parent.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(results).to_csv(out,index=False,float_format='%.10g')


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--cases',type=Path,required=True)
    a.add_argument('--canonical',type=Path,required=True)
    a.add_argument('--out',type=Path,required=True)
    args=a.parse_args()
    common_remaining(args.cases,args.canonical,args.out)
