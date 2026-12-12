"""Adversarial development-only fixture: assigned failure, invalid fork, replay."""
from __future__ import annotations

import argparse
import csv
from copy import deepcopy
import fcntl
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np

from . import worker
from .analyze import PRIMARY, by_H, contrasts_between_panel, e_interval, load_panel, summary, write_trajectories
from .audit import audit, audit_coverage
from .bundle import pack
from .disposition import KIND, record
from .engine import setup


def raises(t, fn, *args):
    try:
        fn(*args)
    except t:
        return
    raise AssertionError(f'{fn.__name__} admitted an invalid route')


def alter_fork(manifest, raw, panel, block):
    """Make a fixture-only invalid intervention that appears to reach G later."""
    path=raw/panel/str(block)/'receipt.json'
    receipt,score=worker.validate_receipt(path,manifest,panel,block)
    with np.load(score,allow_pickle=False) as data:
        x=dict(data)
    f=receipt['checks']['fit']
    assert f is not None and len(x['BF_updates'])>=3
    x['N'][:,1,0]=0
    x['N'][:,2,0]=x['N'][:,0,0]
    x['BF'][:,1,0]=len(x['holdout_ids'])
    x['BF'][:,2,0]=x['BF'][:,0,0]+x['BF'][:,1,0]
    receipt['checks']['first_step']['old_state_params_maxabs']=.125
    np.savez_compressed(score,**x)
    receipt['raw_sha256']=worker.sha(score)
    worker.atomic_json(path,receipt)
    return int(x['BF_updates'][2]),f


def fixture(root):
    root.mkdir(parents=True,exist_ok=True)
    manifest=root/'fixture-plan.json'; raw=root/'raw'; final=root/'results'; final.mkdir(exist_ok=True)
    args=dict(prime=7,widths=[16,32,64],horizon=220,cadence=5,lr=.02,wd=.05,fraction=.8,
        arms=['N','M','W','B0','BF'],sham=False)
    plan=dict(phase='development',defaults=args,block_ids=[1001,1002,1003],
        panels={'lo':{},'hi':{'fraction':.9}})
    manifest.write_text(json.dumps(plan,sort_keys=True,indent=2)+'\n')
    worker.work(manifest,'lo',[1001,1003],raw)
    worker.work(manifest,'hi',[1001,1002,1003],raw)
    with patch.object(worker,'run',side_effect=RuntimeError('fixture-injected process failure')):
        raises(RuntimeError,worker.work,manifest,'lo',[1002],raw)
    missing_slot=raw/'lo'/'1002'
    assert not (missing_slot/'receipt.json').exists()
    raises(ValueError,load_panel,manifest,plan,'lo',raw)
    packed=root/'fixture-canonical.tar.gz'
    raises(ValueError,pack,manifest,raw,packed,['lo','hi'])
    assert not packed.exists()
    attempts=[x.name for x in missing_slot.glob('attempt-*')]
    adjudicate=(manifest,raw,'lo',1002,attempts,'injected fixture failure','automated fixture only',
        'terminal failure deliberately left unrecoverable for the fixture')
    with (missing_slot/'lock').open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX)
        raises(BlockingIOError,record,*adjudicate)
    record(*adjudicate)
    raises(AssertionError,record,*adjudicate)
    expected_invalid_G,fit=alter_fork(manifest,raw,'lo',1003)
    rows={}; report=dict(phase='development',plan_sha256=worker.sha(manifest),panels={})
    for panel in plan['panels']:
        records,missing=load_panel(manifest,plan,panel,raw)
        data=[r[0] for r in records]; rows[panel]=data
        assert not missing and len(data)==len(plan['block_ids'])
        s=summary(data,worker.config_for(plan,panel))
        s['training_revisions']=sorted({r[1]['source_sha256'] for r in records if r[2] is not None})
        report['panels'][panel]=s
        with (final/(panel+'_blocks.csv')).open('w',newline='') as fp:
            out=csv.DictWriter(fp,fieldnames=list(data[0]));out.writeheader();out.writerows(data)
        write_trajectories(records,final/(panel+'_trajectories.csv.gz'))
    fail=rows['lo'][1]; invalid=rows['lo'][2]
    assert fail['execution_disposition']==KIND and fail['N_state']=='event_unknown_producer_failure'
    assert not fail['A_known'] and fail['n_holdout']+fail['n_train']==49
    assert all(fail[k] is None for k in (*PRIMARY,'N_G','N_Gcap','W_G','W_Gcap','cpu_s'))
    assert invalid['BF_realized_invalid_G']==expected_invalid_G and invalid['BF_realized_invalid_last_scored']==220
    assert invalid['BF_last_scored']==fit and invalid['BF_F']==fit and invalid['fork_G'] is None
    assert invalid['BF_G'] is None and invalid['BF_state']=='event_unknown_invalid_fork'
    assert by_H(invalid,'BF','fit')==1 and by_H(invalid,'BF','generalize') is None and by_H(invalid,'BF','delayed') is None
    prefix=deepcopy(invalid); prefix['N_G']=fit-5
    assert by_H(prefix,'BF','generalize')==1 and by_H(prefix,'BF','delayed')==0
    s=report['panels']['lo']; registered=s['effects']['fork_G']; only=rows['lo'][0]['fork_G']
    assert registered['mean'] is None and (registered['n'],registered['n_known'])==(3,1)
    assert np.allclose(registered['e_ci'],[e_interval([only,-1,-1])[0],e_interval([only,1,1])[1]])
    incidence=s['paired_by_H_incidence_secondary']['BF_minus_N']
    assert incidence['generalize']['unknown']==incidence['delayed']['unknown']==2
    b=contrasts_between_panel(rows['lo'],rows['hi']); d=b['differences']['fork_G']
    known_difference=rows['hi'][0]['fork_G']-only
    assert (d['n'],d['n_known'])==(3,1)
    assert np.allclose(d['e_ci'],[e_interval([known_difference,-2,-2],.025,2.)[0],
                                 e_interval([known_difference,2,2],.025,2.)[1]])
    report['fixture_scope_comparison']=b
    (final/'summary.json').write_text(json.dumps(report,allow_nan=False,sort_keys=True,indent=2)+'\n')
    pack(manifest,raw,packed,['lo','hi'])
    audit(manifest,raw,final,['lo','hi'],root/'audit')
    audit_coverage(manifest,raw,'lo','hi')
    print('PASS: strict unresolved retry; terminal evidence/lease; all assigned signed ±1/±2; invalid BF prefix and binary unknowns; archive and rates')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True,type=Path)
    a=p.parse_args();setup();fixture(a.out)
