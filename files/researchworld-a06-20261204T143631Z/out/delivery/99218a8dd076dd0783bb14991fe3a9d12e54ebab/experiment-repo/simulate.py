#!/usr/bin/env python3
"""Controlled known-iid mechanism and fixed-frame calibration checks, not LLM data."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.stats import norm
from threadpoolctl import threadpool_limits

from replay import K_GRID, TUNE_GRID, Writer, replay_seeds, run_primary

SIM_N=8192
MECH_SEED=483730881
SETTINGS = {
    'homogeneous_tied': (529485821,250,8,(224,896,1792),True),
    'heterogeneous_tied': (529485822,250,8,(224,896,1792),True),
    'rare_tied': (529485823,250,8,(224,896,1792),True),
    'small_strata_tied': (529485824,24,8,(56,112),True),
    'poor_transfer_tied': (529485825,250,2,(224,896,1792),True),
    'heterogeneous_margins': (529485826,250,8,(224,896,1792),False),
}


def synthetic_frame(setting):
    seed,N,n,frontier,is_null = SETTINGS[setting]
    H,K = 14,32
    rng = np.random.default_rng(seed)
    if setting=='homogeneous_tied':
        p = np.full(H,.35)
        rho = np.full(H,.65)
    elif setting=='small_strata_tied':
        p = np.linspace(.20,.65,H)
        rho = np.tile([.35,.88],H//2)
    elif setting=='poor_transfer_tied':
        p = np.full(H,.35)
        rho = np.tile([.25,.93],H//2)
    else:
        p = np.linspace(.20,.65,H)
        rho = np.linspace(.03,.99,H)
    totals = np.broadcast_to(np.round(p[:,None]*N).astype(int),(H,K)).copy()
    if setting=='heterogeneous_margins':
        for j,gain in enumerate((.06,.04,.02,.01),1):
            totals[:,j] = np.round((p+gain)*N).astype(int)
    latent = (np.sqrt(rho)[:,None,None]*rng.standard_normal((H,N,1)) +
              np.sqrt(1-rho)[:,None,None]*rng.standard_normal((H,N,K)))
    rank = latent.argsort(axis=1).argsort(axis=1)
    Y = (rank<totals[:,None,:]).astype(np.int8)
    if setting=='rare_tied':
        # For five subjects, one success/failure swap per nondefault column (2/N discordance).
        # Other subjects are exact duplicates. Structural default lock stays separately flagged.
        Y[:] = Y[:,:,:1]
        for h in range(5):
            yes,no = np.flatnonzero(Y[h,:,0]),np.flatnonzero(1-Y[h,:,0])
            for j in range(1,K):
                Y[h,rng.choice(yes),j]=0
                Y[h,rng.choice(no),j]=1
    assert np.array_equal(Y.sum(axis=1),totals)
    info = dict(panel=setting,frame_seed=seed,replay_seed=seed+10_000,n=n*H,n_strata=H,
                frame_per_stratum=N,k=K,conditioning='fixed finite synthetic frame',
                known_null_both_thresholds=is_null,binary_success_totals=totals.tolist(),
                pair_default_disagreement_by_subject=np.abs(Y-Y[:,:,:1]).mean(axis=1).tolist(),
                frame_sha256=hashlib.sha256(Y.tobytes()).hexdigest(),frontier=frontier)
    return Y,info


def calibrate(setting,out,reps,shards,shard):
    Y,info=synthetic_frame(setting)
    out.mkdir(parents=True,exist_ok=True)
    if shard==0:
        (out/f'{setting}_settings.json').write_text(json.dumps(info,indent=2)+'\n')
    K=Y.shape[2]
    s,N,n,frontier,is_null=SETTINGS[setting]
    with threadpool_limits(limits=1):
        run_primary(Y,np.arange(K),setting,out,s+10_000,reps,n,frontier,shards,shard,allnull=is_null)


def mechanism(out,reps,setting):
    if setting=='duplicate':
        rho,margin = 1.,0.
    else:
        rho,margin=map(float,setting.split(':'))
    H,K,tmax = 14,32,max(TUNE_GRID)
    p = np.full(K,.35)
    p[1] += margin
    c = norm.ppf(p)
    out.mkdir(parents=True,exist_ok=True)
    name=setting.replace(':','_')
    writer=Writer(out/f'mech_{name}.parquet')
    block=128
    started=time.monotonic()
    for base,seed in enumerate(replay_seeds(MECH_SEED,(reps+block-1)//block)):
        rng=np.random.default_rng(seed)
        size=min(block,reps-base*block)
        common = rng.standard_normal((size,H,tmax,1),dtype=np.float32)
        if rho==1:
            Y=np.broadcast_to(common<c[0],(size,H,tmax,K))
        else:
            E=rng.standard_normal((size,H,tmax,K),dtype=np.float32)
            Y=(np.sqrt(rho)*common+np.sqrt(1-rho)*E)<c
        for n in TUNE_GRID:
            stats=Y[:,:,:n,:].sum(axis=(1,2))
            diff=np.not_equal(Y[:,:,:n,1:],Y[:,:,:n,:1]).sum(axis=(1,2))
            for k in K_GRID:
                j=stats[:,:k].argmax(axis=1)
                t=stats[np.arange(size),j]/(H*n)
                td=t-stats[:,0]/(H*n)
                target=p[j]
                tu=target-p[0]
                d=diff[:,:k-1].sum(axis=1)/(H*n*(k-1)) if k>1 else np.zeros(size)
                writer.write([dict(panel='sim_iid_known',condition=setting,rho=rho,leader_margin=margin,
                                   n=n*H,k=k,replay=base*block+i,seed=int(seed),
                                   seed_offset=i,winner=int(j[i]),default_lock=bool(j[i]==0),
                                   tune_acc=t[i],known_acc=target[i],tune_uplift=td[i],known_uplift=tu[i],
                                   acc_error=t[i]-target[i],uplift_error=td[i]-tu[i],
                                   realized_mean_default_disagreement=d[i]) for i in range(size)])
    writer.close()
    print(f'{setting}: {reps} paired trials at each (n,K), {time.monotonic()-started:.1f}s',flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind',choices=('calibration','mechanism'))
    p.add_argument('setting',help='calibration panel label (SETTINGS) or "rho:leader_margin" / "duplicate"')
    p.add_argument('out',type=Path)
    p.add_argument('--reps',type=int,default=SIM_N)
    p.add_argument('--shards',type=int,default=1)
    p.add_argument('--shard',type=int,default=0)
    a=p.parse_args()
    if a.kind=='calibration':
        calibrate(a.setting,a.out,a.reps,a.shards,a.shard)
    else:
        mechanism(a.out,a.reps,a.setting)


if __name__=='__main__':
    main()
