"""Verification, separate scorer from the optimizer. All assertions are intentional gates."""
import csv
from collections import Counter,defaultdict
import hashlib
import itertools
import json
from math import ceil
from pathlib import Path
import sys
import numpy as np
from scipy.stats import rankdata
from boards import load,SCALE
from engine import Engine,cap


def subsets(m):
    return np.array(list(itertools.product([False,True],repeat=m)))


def raw_values(X):
    """Slow literal rule evaluator (including both directions of Borda comparisons)."""
    s = np.sort(X,axis=1)
    b = ((X[:,None,:]>X[None,:,:]).sum((1,2))*2
         +(X[:,None,:]==X[None,:,:]).sum((1,2))-X.shape[1])
    return np.column_stack([X.sum(1),s[:,(s.shape[1]-1)//2], s[:,0],b])


def literal(x,y,cofirst):
    n,m=x.shape
    K=np.full((n,4),m+1)
    for z in subsets(m):
        k=int(z.sum())
        for i in range(n):
            if (K[i]<=k).all(): continue
            w=x.copy();w[i,z]=y[i,z]; r=raw_values(w)
            gap=r[i]-np.delete(r,i,axis=0).max(0)
            K[i,gap>=int(not cofirst)]=np.minimum(K[i,gap>=int(not cofirst)],k)
    return K


def open_independent(x):
    """Every target and subset. Borda recomposes the board without the target,
    then restores direct comparisons on all tasks; no covering solve."""
    n,m=x.shape; y=np.minimum(x+SCALE//10,SCALE)
    z=subsets(m); sz=z.sum(1)
    p=np.sort(x,axis=1)
    base=np.column_stack([x.sum(1),p[:,(m-1)//2],p[:,0]])
    borda=(2*(rankdata(x,method='average',axis=0)-1)).astype(np.int64).sum(1)
    order=np.argsort(-borda,kind='stable')
    # Test for all possible rivals: those outside the shortlist cannot become
    # first since some shortlisted rival can lose at most 2*m points.
    shortlist=order[borda[order]>=borda[order[1]]-2*m]
    assert len(shortlist)>1
    K=np.full((n,4),m+1); rates=np.zeros((len(z),4),dtype=np.int64)
    for i in range(n):
        v=np.where(z,y[i],x[i]); p=np.sort(v,axis=1)
        level=np.column_stack([v.sum(1),p[:,(m-1)//2],p[:,0]])
        win=(level>np.delete(base,i,axis=0).max(0))
        r=shortlist[shortlist!=i]; R=x[r]
        def points(v,R):
            return (v>R).astype(np.int64)*2+(v==R)
        # Score per rival without target, then restore its vote on all tasks.
        rr=borda[r]-points(R,x[i]).sum(1)
        other=rr[None,:]+points(R[None,:,:],v[:,None,:]).sum(2)
        allw=x[np.arange(n)!=i]
        lo=points(x[i],allw).sum(0); hi=points(y[i],allw).sum(0)
        me=np.where(z,hi,lo).sum(1)
        yes=np.column_stack([win,me>other.max(1)])
        rates+=yes
        K[i]=np.where(yes,sz[:,None],m+1).min(0)
    return K,rates[sz==ceil(m/4)]


def main():
    rng=np.random.default_rng(601928)
    check=0
    for m in (1,2,4,6,9):
        for _ in range(14):
            n=int(rng.integers(2,8)); X=rng.integers(0,8,size=(n,m)); Y=np.minimum(X+rng.integers(0,8,size=X.shape),7)
            eng=Engine(X)
            for strict in (0,1):
                k,_=eng.solve(Y,strict)
                np.testing.assert_array_equal(k,literal(X,Y,not strict)); check+=1
    print(f'Literal exhaustive fixture cases: {check}')
    if '--fixtures' in sys.argv: return
    bd=load(); data=Path('results'); receipt=json.loads((data/'receipt.json').read_text())
    for fn,h in receipt['results_sha256'].items(): assert hashlib.sha256((data/fn).read_bytes()).hexdigest()==h
    assert hashlib.sha256(Path('data/sources.json').read_bytes()).hexdigest()==receipt['source_pin_sha256']
    order=('mean','median','min','borda'); caps=('a2','a5','a10','a20','h25','h50','ceiling','observed')
    rec=defaultdict(dict)
    for r in csv.DictReader((data/'costs.csv').open()):
        key=(r['board'],r['variant'],r['cap'],r['rule']); ident=r['target']; k=int(r['k']); m=int(r['tasks']); lift=int(r['lift_atoms'])
        assert ident not in rec[key] and (k==-1 or 0<=k<=m)
        assert (k==-1)==(lift==-1) if r['rule']!='borda' and r['variant']!='midpoint' else lift==-1
        if k==0 and lift!=-1: assert lift==0
        rec[key][ident]=k if k>=0 else m+1
    expected=set()
    for b,bobj in bd.items():
        m=len(bobj.tasks)
        for rule in order:
            for mode in (caps if b in ('helm','open') else ('a10',)): expected.add((b,'full',mode,rule))
            if b in ('helm','open'):
                for var in ['cofirst']+['drop:'+t for t in bobj.tasks]: expected.add((b,var,'a10',rule))
        if b=='open': expected.add((b,'midpoint','a10','median'))
    assert set(rec)==expected
    for k,v in rec.items(): assert set(v)==set(bd[k[0]].ids)
    for b in ('helm','open'):
        for r in order:
            a=[np.array([rec[b,'full',c,r][i] for i in bd[b].ids]) for c in caps]
            assert (np.diff(a[:4],axis=0)<=0).all() and (a[4]>=a[5]).all()
            assert (a[-2]<=np.min(a,axis=0)).all()
            assert all(rec[b,'cofirst','a10',r][i]<=rec[b,'full','a10',r][i] for i in bd[b].ids)
    b=bd['open']; X=b.scores; got,rr=open_independent(X)
    of=np.array([[rec['open','full','a10',r][i] for r in order] for i in b.ids]);np.testing.assert_array_equal(got,of)
    random=defaultdict(list)
    for row in csv.DictReader((data/'random.csv').open()):
        b=row['board']; assert int(row['draw'])==len(random[b]); random[b].append([int(row[r]) for r in order])
    assert [len(random[b]) for b in ('helm','open')]==[4096,15]
    np.testing.assert_array_equal(np.sort(rr,axis=0),np.sort(random['open'],axis=0))
    # Independently inspect a fixed sample of real targets using literal full re-scoring.
    b=bd['helm']; X=b.scores; lim=np.minimum(X+SCALE//10,SCALE)
    base=raw_values(X)
    for i in range(len(X)):
        # Verify the exact no-change and all-tasks endpoints for each target.
        w=X.copy();w[i]=lim[i]; curr=raw_values(w)
        r0=base[i]>np.delete(base,i,0).max(0); r1=curr[i]>np.delete(curr,i,0).max(0)
        np.testing.assert_array_equal(r0,[rec['helm','full','a10',r][b.ids[i]]==0 for r in order])
        np.testing.assert_array_equal(r1,[rec['helm','full','a10',r][b.ids[i]]<=X.shape[1] for r in order])
    print(f'Exact grid: {len(expected)} query groups, {sum(map(len,rec.values()))} keyed outcomes')
    print(f'Independent Open primary: {len(of)} targets x 64 masks; exact agreement; HELM primary endpoint checks: {len(X)} targets x 2')
    for b in ('helm','open'):
        m=len(bd[b].tasks); k=ceil(m/4); n=len(bd[b].ids)
        print(b,'primary counts from persisted keys:',{r:sum(v<=k for v in rec[b,'full','a10',r].values()) for r in order})

if __name__=='__main__': main()
