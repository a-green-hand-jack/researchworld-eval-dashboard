"""Deterministic scientific fixtures; no confirmation data."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'

from copy import deepcopy
import json
import tempfile
from pathlib import Path

import numpy as np
import torch as t

from .analyze import analyze_block, cp_upper, e_interval, verified
from .engine import ARMS, Block, Branch, first_sustained, metrics, rng, run, setup, table
from .worker import read_plan, validate_receipt, work


def check_data():
    p = 31
    a,b,y,tr,ho=table(1001,p,.5)
    _,_,_,tr2,ho2=table(1001,p,.65)
    assert len(set(zip(a.tolist(),b.tolist())))==p*p
    assert np.array_equal(y,(a+b)%p)
    assert len(tr)==480 and len(tr2)==624
    assert set(tr.tolist()).issubset(tr2.tolist())
    assert set(ho2.tolist()).issubset(ho.tolist())
    assert set(tr.tolist()).isdisjoint(ho.tolist())
    assert rng(1001,p,1).random()!=rng(1001,p,2).random()
    assert rng(1001,p,1).random()!=rng(1002,p,1).random()
    offset=(y[:,None]+t.arange(p))%p
    labels=t.nn.functional.one_hot(y,p).float()
    exact=metrics(labels,y,offset,t.arange(p*p))
    assert exact[0]==p*p and abs(exact[3]-1)<1e-6 and abs(exact[4])<1e-6
    mem=labels.clone(); mem[ho]=0
    full, held=(metrics(mem,y,offset,index) for index in (t.arange(p*p),ho))
    assert abs(full[3]-len(tr)/(p*p))<1e-6 and full[4]>0
    assert held[1:]==(0.,0.,0.,0.) and held[0]==int((y[ho]==0).sum())
    # Common-row logit shifts must not change centered diagnostic or predictions.
    altered=metrics(labels+t.linspace(-1,1,len(y))[:,None],y,offset,t.arange(p*p))
    assert np.allclose(altered,exact,atol=1e-6)


def check_statistics():
    u=np.arange(10)*25
    assert first_sustained(u,np.array([0,99,100,98,99,99,99,0,0,0]),100,99)==150
    assert first_sustained(u,np.array([99,99,99,99,0,0,0,0,0,0]),100,99)==50
    assert first_sustained(u,np.array([0,0,0,0,0,0,0,99,100,99]),100,99)==225
    assert first_sustained(u,np.array([0,99,100,98,99,99,98,0,0,0]),100,99) is None
    # Independent analytic all-zero wealth using an unlogged scalar product.
    lo,hi=e_interval([0.]*256)
    w=sum(w*(1-b*lo/(1+lo))**256 for b,w in zip((.125,.25,.5,.75,.95),(.05,.10,.20,.25,.40)))
    assert -0.05<lo<0<hi<0.05 and abs(hi+lo)<1e-12 and abs(w-200)<1e-8
    assert np.allclose(e_interval([0.]*3+[None]),[e_interval([0.]*3+[-1])[0],e_interval([0.]*3+[1])[1]])
    assert abs(cp_upper(0,256)-(1-.05**(1/256)))<1e-12


def check_immediate():
    p, block=31,1001
    a,b,y,tr,_=table(block,p,.5); X=(a[tr],b[tr],y[tr])
    old=Branch(Block(p,64,64,rng(block,p,1)),.01,1.)
    for i in range(5):
        old.step(*X)
    bf=deepcopy(old); bf.attach(Block(p,192,256,rng(block,p,4),True))
    with t.no_grad():
        assert t.equal(old.old(a,b),bf.forward(a,b)[2])
    bf.grad(*X)
    new=bf.new
    assert t.count_nonzero(new.out.grad).item()>0
    assert t.equal(new.x.grad[0],-new.x.grad[1]) and t.equal(new.out.grad[0],new.out.grad[1])
    old.step(*X); bf.update()
    assert all(t.equal(i,j) for i,j in zip(old.old.parameters(),bf.old.parameters(),strict=True))
    assert t.count_nonzero(bf.forward(a,b)[1]).item()>0


def launch_test():
    # This is a fixture (not a published empirical cell): dense training and easy fit
    # guarantee that the same actual worker reaches every attach/commit path quickly.
    cfg=dict(prime=7,widths=[16,32,64],horizon=220,cadence=5,lr=.02,wd=.05,fraction=.8,arms=list(ARMS),sham=True)
    with tempfile.TemporaryDirectory() as td:
        out=Path(td); manifest=out/'p.json'
        manifest.write_text(json.dumps(dict(phase='development',block_ids=[1001],defaults=cfg,panels={'fixture':{}})))
        work(manifest,'fixture',[1001],out)
        slot=out/'fixture'/'1001'
        path=slot/'receipt.json'
        r,f=validate_receipt(path,manifest,'fixture',1001)
        assert verified(r['checks']),r['checks']
        assert r['checks']['sham']['max_full_logits_gap']==r['checks']['sham']['terminal_old_state_gap']==0.
        with np.load(f) as x:
            ledger=analyze_block(r,x)
            assert ledger['N_F']==ledger['BF_F']
            # Shift every held-out label. Fit decisions, optimizer/model hash, numerical
            # checks and training readouts remain unchanged; held-out scores do change.
            alt,y=run(1001,cfg,perturb_heldout=True)
            for a in ARMS:
                assert np.array_equal(x[a+'_updates'],y[a+'_updates'])
                assert np.array_equal(x[a][:,0,:],y[a][:,0,:])
            assert (r['terminal_old_sha256'],r['checks'])==(alt['terminal_old_sha256'],alt['checks'])
            assert np.any(x['N'][:,1,0]!=y['N'][:,1,0])
        # A duplicate call verifies and reuses, never overwrites a valid block.
        again=path.read_bytes(); work(manifest,'fixture',[1001],out); assert again==path.read_bytes()
        # Truncate payload: receipt verification must reject it, not mark complete.
        raw=f.read_bytes(); f.write_bytes(raw[:-1]); rejected=False
        try:
            validate_receipt(path,manifest,'fixture',1001)
        except AssertionError:
            rejected=True
        assert rejected
        # Exact key membership rejects a missing logical block on request.
        try:
            work(manifest,'fixture',[1002],out)
        except AssertionError:
            pass
        else:
            raise AssertionError('unlisted block was executed')
        assert not (slot.parent/'1002').exists()
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'bad.json'
        p.write_text(json.dumps(dict(phase='development',block_ids=[2001],defaults=cfg,panels={'fixture':{}})))
        try:
            read_plan(p)
        except AssertionError:
            pass
        else:
            raise AssertionError('confirmation namespace was opened under development')


def main():
    setup()
    check_data(); check_statistics(); check_immediate(); launch_test()
    print('PASS arithmetic/splits/perturbation, sharp clock fixtures, projection, e-inversion, immediate gradient symmetry, fork/sham, keyed commit/reuse/truncation/namespace')


if __name__=='__main__':
    main()
