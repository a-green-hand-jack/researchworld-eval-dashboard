#!/usr/bin/env python3
"""Annotate support, joint-band validity and finite-bound decisions without changing them."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def annotate(results):
    dec=pd.read_csv(results/'budget_decisions.csv',float_precision='round_trip')
    op=pd.read_csv(results/'operational.csv',float_precision='round_trip')
    chosen=op.method.eq('group_tail')&op.decoder.eq('cov')
    op['band_status']=np.select([~chosen,~op.band_eligible,~np.isfinite(op.upper_simultaneous)],
          ['not_prespecified','inadequate_family_support','invalid_joint_band'],default='finite_upper')
    explain=[]
    for _,d in dec.iterrows():
        a=op[chosen&op.dataset.eq(d.dataset)&op.cohort.eq(d.cohort)].sort_values('k')
        pt=a[a.mae.le(d.tolerance)].copy()
        pt['reason']=np.select([pt.band_status.eq('inadequate_family_support'),pt.band_status.eq('invalid_joint_band'),
                          pt.upper_simultaneous.gt(d.tolerance)],
                          ['inadequate_family_support','invalid_joint_band','finite_upper_above_tolerance'],
                          default='finite_upper_meets_tolerance')
        cnt=pt.reason.value_counts()
        first=pt.reason.iat[0] if len(pt) else 'no_point_crossing'
        explain.append(dict(first_point_crossing_reason=first,
          n_point_crossings_inadequate_family_support=cnt.get('inadequate_family_support',0),
          n_point_crossings_invalid_joint_band=cnt.get('invalid_joint_band',0),
          n_point_crossings_finite_upper_above_tolerance=cnt.get('finite_upper_above_tolerance',0),
          n_point_crossings_finite_upper_meets_tolerance=cnt.get('finite_upper_meets_tolerance',0)))
    for key in explain[0]: dec[key]=[v[key] for v in explain]
    op.to_csv(results/'operational.csv',index=False)
    dec.to_csv(results/'budget_decisions.csv',index=False)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('results',type=Path);annotate(p.parse_args().results)
