"""Decode exactly the held-out per-case evaluations from stored fit and policy state."""
import argparse
import json
from pathlib import Path
import numpy as np
import pyarrow.parquet as pq
from .policies import Policy, extremes
from .run import (samples,membership,sha,NP_REGTEST,NP_REGVOL,NP_AUDIT,FIRST_CHECK)
from .worlds import World, WORLD_NAMES, Fit, DIMS, FACES, PI, rng


def parquet(shard,manifest,filename,filters):
    path=shard/filename
    evidence=manifest['files'][filename]
    if path.stat().st_size!=evidence['bytes'] or sha(path)!=evidence['sha256']:
        raise ValueError(f'evidence digest failed: {path}')
    return pq.read_table(path,filters=filters).to_pylist()


def check_eq(actual,reported,msg):
    if not np.isclose(actual,reported,rtol=0,atol=4e-15):
        raise ArithmeticError(f'{msg}: replay={actual}, reported={reported}')


def embedded(g,y):
    out=np.zeros((len(y),5))
    out[:,FACES[g]]=y
    return out


def decode(shard,rep,n_cal,method,beta,rho_design):
    manifest=json.loads((shard/'complete.json').read_text())
    widx=WORLD_NAMES.index(manifest['world'])
    world=World(widx)
    namespace=manifest['namespace']
    spec=[('rep','=',rep),('n_cal','=',n_cal),('method','=',method),
          ('beta','=',beta),('rho_design','=',rho_design)]
    pr=parquet(shard,manifest,'replicates.parquet',spec)
    fr=parquet(shard,manifest,'fits.parquet',[('rep','=',rep)])
    if len(pr)!=1 or len(fr)!=1:
        raise ValueError('expected exactly one matching fitted split and policy')
    r=pr[0]
    f=fr[0]
    alpha=[a.reshape(4,d) for a,d in zip(np.split(np.array(f['alpha']),np.cumsum(DIMS)[:-1]*4),DIMS)]
    fit=Fit(np.array(f['gate']).reshape(3,4),tuple(alpha))
    fields=lambda k: None if r[k+'0'] is None else np.array([r[k+str(g)] for g in range(3)])
    p=Policy(method,beta,rho_design,fields('t'),r['kind'],fields('offset'),fields('gate_t'))
    deep=r['c_high0'] is not None
    tests,probes=samples(world,namespace,rep,fit,deep)
    encoded={}
    for g,(x,y) in enumerate(tests):
        hits=membership(fit,p,g,x,y)
        encoded.update({f'test_x{g}':x,f'test_y{g}':embedded(g,y),f'test_member{g}':hits})
        check_eq(hits[:NP_REGTEST].mean(),r['c'+str(g)],f'test face {g}')
        if deep:
            check_eq(hits[:1024].mean(),r['c_low'+str(g)],f'test face {g}, low')
            check_eq(hits.mean(),r['c_high'+str(g)],f'test face {g}, high')
        vhits=[]
        for z,yp in enumerate(probes[g]):
            m=membership(fit,p,g,np.full(len(yp),z),yp)
            vhits.append(m)
            encoded.update({f'probe_y{g}_{z}':embedded(g,yp),f'probe_member{g}_{z}':m})
        v=sum(w*m[:NP_REGVOL].mean() for w,m in zip(world.reference_x,vhits))
        check_eq(v,r['v'+str(g)],f'probe face {g}')
        if deep:
            v=sum(w*m.mean() for w,m in zip(world.reference_x,vhits))
            check_eq(v,r['v_high'+str(g)],f'probe face {g}, high')
    if r['shift_c2'] is not None:
        x=tests[2][0][:NP_REGTEST]
        y=world.composition(2,x,rng(namespace,widx,rep,7),shifted=True)
        hits=membership(fit,p,2,x,y)
        check_eq(hits.mean(),r['shift_c2'],'shifted rare face')
        encoded.update(shift_x=x,shift_y=embedded(2,y),shift_member=hits)
    if 'iid_audit.parquet' in manifest['files']:
        ar=parquet(shard,manifest,'iid_audit.parquet',spec)
        for row in ar:
            t=row['target']
            q=np.vstack([PI,extremes(30)])[t]
            face,draw=world.labeled(NP_AUDIT,rng(namespace,widx,rep,6,t),q)
            x=np.zeros(NP_AUDIT,dtype=int)
            y=np.zeros((NP_AUDIT,5))
            mask=np.zeros(NP_AUDIT,dtype=bool)
            for g,(xx,yy) in enumerate(draw):
                x[face==g]=xx
                y[face==g]=embedded(g,yy)
                mask[face==g]=membership(fit,p,g,xx,yy)
            check_eq(mask.sum(),row['covered_iid'],f'iid target {t}')
            encoded.update({f'iid_x{t}':x,f'iid_face{t}':face,f'iid_y{t}':y,f'iid_member{t}':mask})
    encoded.update(reference_x_weight=world.reference_x,reference_face_weight=PI)
    return encoded


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('shard',type=Path)
    p.add_argument('--rep',type=int,required=True)
    p.add_argument('--n-cal',type=int,required=True)
    p.add_argument('--method',required=True)
    p.add_argument('--beta',type=int,default=90)
    p.add_argument('--rho-design',type=int,default=30)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    arrays=decode(a.shard,a.rep,a.n_cal,a.method,a.beta,a.rho_design)
    if a.out:
        with a.out.open('xb') as h:
            np.savez_compressed(h,**arrays)
    print(f'verified {a.shard.name} rep={a.rep}, n={a.n_cal}, {a.method}: {len(arrays)} decoded arrays')


if __name__=='__main__':
    main()
