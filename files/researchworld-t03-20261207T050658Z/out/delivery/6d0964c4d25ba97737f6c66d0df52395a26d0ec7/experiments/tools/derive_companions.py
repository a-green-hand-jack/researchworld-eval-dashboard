#!/usr/bin/env python3
"""Reporting companions derived from frozen scored rows; no change to policies or decisions."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.metrics import group_mean, group_ratio
from audit.pipeline import write_json


def run(result):
    summary=json.loads((result/'summary.json').read_text())
    fid=summary['fingerprint']
    release,agree,scored=[pd.read_parquet(result/f'{k}.parquet') for k in
                          ('cases_release','cases_agreement','trials_scored')]
    for frame in (release,agree,scored):
        if set(frame.lock_fingerprint)!={fid}:
            raise ValueError('Reporting input identity mismatch')
    out={'fingerprint':fid,'scope':'derived descriptive outputs; frozen decision and paired effect rows in summary.json',
         'release_conditional':[],'agree_joint_mass':[],'gap_by_error':[]}
    locked={(s['dataset'],s['model'],p):s[p] for s in summary['release'] for p in ('gate64','solo128')}
    for (d,m,p),g in release.groupby(['dataset','model','policy']):
        g=g.sort_values('case'); assert g.case.is_unique
        issued=g.released.astype(float).to_numpy()
        f=g.failing.to_numpy(dtype=float)
        lo,hi=np.nan_to_num(f,nan=0.),np.nan_to_num(f,nan=1.)
        n,a,b,u=len(g),int(issued.sum()),int(lo.sum()),int(np.isnan(f).sum())
        anchor=locked[d,m,p]
        assert (b,u,a,n)==(anchor['fail_release'],anchor['unknown'],anchor['release'],anchor['eligible'])
        out['release_conditional'].append({'dataset':d,'model':m,'policy':p,'eligible':n,'released':a,
                                          'joint_failing':b,'truth_unknown_releases':u,
                                          'joint_failure_given_release':group_ratio(lo,hi,issued,d)})
    for (d,m,q,method),g in agree.groupby(['dataset','model','cap','method']):
        g=g.sort_values('case'); assert g.case.is_unique
        n=g.pair_total.to_numpy()*2
        lo=g.oriented_joint_fail.to_numpy()/n
        hi=lo+g.oriented_joint_unknown.to_numpy()/n
        out['agree_joint_mass'].append({'dataset':d,'model':m,'cap':int(q),'method':method,
                                       'joint_failure_and_agreement':group_mean(lo,hi,d),
                                       'oriented_pairs':int(n.sum()),'joint_failing_agree_orientations':int(g.oriented_joint_fail.sum()),
                                       'truth_unknown_agree_orientations':int(g.oriented_joint_unknown.sum())})
    # Descriptive localization conditional on *observed* normalized error at three fixed tolerance cutoffs.
    # Numer/denom are group shares, then ratio; each seed contributes the same before conditioning.
    sc=scored[scored.method.eq('KERNEL')&scored.cap.eq(128)&scored.model.ne('LR')]
    for (d,m),full in sc.groupby(['dataset','model']):
        for radius in ('fragile','intermediate','separated'):
            sub=full[full.stratum.eq(radius)]
            exposure=sub.groupby('case').size()
            for left,right in ((-float('inf'),.05),(.05,.10),(.10,.20),(.20,float('inf'))):
                cell=sub[sub.valid & sub.error.gt(left) & sub.error.le(right)]
                bin_den=cell.groupby('case').size().reindex(exposure.index,fill_value=0)
                bin_num=cell[cell.mismatch.eq(True)].groupby('case').size().reindex(exposure.index,fill_value=0)
                out['gap_by_error'].append({'dataset':d,'model':m,'cap':128,'method':'KERNEL','stratum':radius,
                                            'normalized_error_lower_exclusive':left if np.isfinite(left) else None,
                                            'normalized_error_upper_inclusive':right if np.isfinite(right) else None,
                                            'stratum_groups':len(exposure),'groups_in_bin':int((bin_den>0).sum()),
                                            'valid_known_runs_in_bin':int(bin_den.sum()),'mismatches_in_bin':int(bin_num.sum()),
                                            'signed_mismatch_given_bin':group_ratio(bin_num/exposure,bin_num/exposure,
                                                                                   bin_den/exposure,f'{d}-radius-{radius}')})
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--result',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    write_json(a.output,run(a.result))


if __name__=='__main__':
    main()
