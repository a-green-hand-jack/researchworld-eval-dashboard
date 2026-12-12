#!/usr/bin/env python3
"""Compare independently produced locked outputs, excluding non-reproducible resource measurements."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

KEY=['dataset','model','case','method','cap','repeat']
CUT={'cost','fingerprint','error_quantiles'}  # raw numerical errors checked directly below
DETERMINISTIC=['record_id','rng','status','reason','valid','known','outcome','stratum','radius_limit',
               'tied','scale_floored','display','inside','signed','joint','vector','k1','unsigned','e05','e20',
               'saturated','charged','unique','model_rows','model_calls','varying']
CONTINUOUS=['score','raw_gap','rho','error','raw_error','base','eff_resid','scale','overlap']
ATOL=1e-9


def compare(a,b,path):
    if isinstance(a,dict) and isinstance(b,dict):
        assert a.keys()==b.keys(), path
        for k in a.keys()-CUT:
            compare(a[k],b[k],f'{path}.{k}')
    elif isinstance(a,list) and isinstance(b,list):
        assert len(a)==len(b),path
        for i,(x,y) in enumerate(zip(a,b)):
            compare(x,y,f'{path}[{i}]')
    elif type(a) is float and type(b) is float:
        assert abs(a-b)<=ATOL,(path,a,b)
    else:
        assert a==b,(path,a,b)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('production_results',type=Path)
    p.add_argument('reproduction_results',type=Path)
    a=p.parse_args()
    x,y=[pd.read_parquet(d/'trials_scored.parquet').sort_values(KEY).reset_index(drop=True)
         for d in (a.production_results,a.reproduction_results)]
    pd.testing.assert_frame_equal(x[KEY+DETERMINISTIC],y[KEY+DETERMINISTIC],check_dtype=False,check_exact=True)
    dev=[]
    for u,v in zip(x.phi,y.phi):
        if u is None or v is None:
            assert u is v
        else:
            dev.append(np.max(np.abs(u-v)))
    assert max(dev,default=0.) <= ATOL
    np.testing.assert_allclose(x[CONTINUOUS].to_numpy(dtype=float),y[CONTINUOUS].to_numpy(dtype=float),
                               rtol=0,atol=ATOL,equal_nan=True)
    count={}
    for o in ('cases_rates','cases_agreement','cases_release'):
        f,g=[pd.read_parquet(d/f'{o}.parquet').drop(columns='lock_fingerprint') for d in (a.production_results,a.reproduction_results)]
        excluded=['wall_s','cpu_s']
        pd.testing.assert_frame_equal(f.drop(columns=excluded,errors='ignore'),g.drop(columns=excluded,errors='ignore'),check_exact=True)
        count[o]=len(f)
    first,second=[json.loads((d/'summary.json').read_text()) for d in (a.production_results,a.reproduction_results)]
    compare(first,second,'summary')
    print(json.dumps({'scientific_attestation':'Matched keyed hypotheses, rates, intervals, classifications, masks and physical row counts. Timings and resulting producer fingerprint are separate measurements.',
                      'approximate_attempts':len(x),'case_result_rows':count,'tolerance_raw_logit':ATOL,
                      'max_abs_phi_difference':float(max(dev,default=0.)),
                      'original_fingerprint':first['fingerprint'],'reproduction_fingerprint':second['fingerprint']},indent=2))


if __name__=='__main__':
    main()
