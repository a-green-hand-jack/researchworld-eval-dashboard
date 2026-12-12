"""Exhaustive low-budget allocation checks and high-precision independent oracle."""
import argparse
from collections import Counter
from itertools import product
from pathlib import Path
from time import perf_counter

import mpmath as mp
import numpy as np
from audit import refit
from bt import Schedule, Edits, baseline
from certificate import Pooled, Support, direct_path, exact_min
from common import write_json
from fetch_data import verify
from ingest import View, MT
from intervals import I, exact, sigmoid, sigprime, remainder, mat_range


def high_precision_fit(sc,s2):
    """Solve original total-win equations directly, using mpmath rather than BT fit code."""
    n=sc.weight
    m=len(n)
    wins=[mp.mpf(int(s2[i]+n[i].sum()))/2 for i in range(m)]
    ridge=mp.mpf(str(sc.graph.lam))
    def g(*x):
        return mp.matrix([ridge*x[i]-wins[i]+sum(int(n[i,j])/(1+mp.exp(x[j]-x[i])) for j in range(m) if n[i,j]) for i in range(m)])
    return mp.findroot(g,tuple(0 for i in range(m)),tol=mp.mpf('1e-65'),verify=True,maxsteps=80)


def allocations(ed,k,mask=None):
    if mask is None: mask=np.ones(len(ed.cap),dtype=bool)
    out=np.zeros(len(ed.cap),dtype=int)
    def recurse(t,left):
        if t==len(out):
            yield out.copy()
            return
        b=min(int(ed.cap[t]),left) if mask[t] else 0
        for r in range(-b if ed.tie[t] else 0,b+1):
            out[t]=r
            yield from recurse(t+1,left-abs(r))
    return recurse(0,k)


def fixtures():
    def make(name, rows):
        m=1+max(max(i,j) for i,j,y in rows)
        i,j,y=map(np.array,zip(*rows))
        return View(name,tuple(chr(97+i) for i in range(m)),i,j,y,np.arange(len(y)))
    yield make('fixture_equality',[(0,2,+1),(0,2,-1),(1,2,-1),(1,2,-1)]),False,2
    yield make('fixture_nonincident',[(0,2,+1),(0,2,-1),(1,3,-1),(1,3,+1),(2,3,+1)]),False,2
    yield make('fixture_ties',[(0,1,0),(0,1,1),(0,2,0),(0,2,1),(0,2,0),(1,2,0),(1,2,-1),(1,2,0)]),True,2


def integer_oracle(sc,s2,i,j):
    if all(sc.weight[i,l]==sc.weight[j,l] for l in range(sc.graph.m) if l not in (i,j)):
        return int(np.sign(s2[i]-s2[j]))
    # An exact automorphism swapping i,j (possibly permuting other names)
    # with fixed centered totals certifies equality even outside direct exposure symmetry.
    if s2[i]!=s2[j]: return 2
    from itertools import permutations
    rest=[k for k in range(sc.graph.m) if k not in (i,j)]
    for p in permutations(rest):
        ix=np.arange(sc.graph.m)
        ix[i],ix[j],ix[rest]=j,i,list(p)
        if np.array_equal(sc.weight,sc.weight[np.ix_(ix,ix)]) and np.array_equal(s2,s2[ix]): return 0
    return 2


def run_fixture(view,mutable,kmax):
    start=perf_counter()
    sc=Schedule(view); ed=Edits(sc,mutable)
    f=sc.graph.fit(sc.s2); pairs,_=baseline(sc,f)
    def truth(s2,x):
        sign=[]
        for a,b in zip(sc.i,sc.j):
            delta=x[int(a)]-x[int(b)]
            if abs(delta)>mp.mpf('1e-50'):
                z=1 if delta>0 else -1
            else:
                z=integer_oracle(sc,s2,int(a),int(b))
            sign.append(z)
        return np.array(sign,dtype=np.int8)
    base=truth(sc.s2,high_precision_fit(sc,sc.s2)); zs=[]; verified=[]; used=[]; rows=[]; store={}
    for al in allocations(ed,kmax):
        s2=sc.s2+al@ed.delta
        key=tuple(s2)
        if key in store: h=store[key]
        else:
            h=high_precision_fit(sc,s2)
            store[key]=h
        nf=sc.graph.fit(s2,f.x)
        verify=sc.signs(nf,s2)
        z=truth(s2,h)
        good=(z!=2)&(verify!=2)
        assert np.all(z[good]==verify[good]),(view.name,al,z,verify)
        k=int(np.abs(al).sum())
        used.append(k); zs.append(z); verified.append(verify)
        rows.append(dict(count=k,allocation=ed.serial(al),oracle=z,checked=verify,
                         oracle_margin=[float(h[int(a)]-h[int(b)]) for a,b in zip(sc.i,sc.j)], new_gap_err=nf.error))
    zs,verified,used=map(np.array,(zs,verified,used))
    tests=[]
    for p in pairs:
        q=p['pair']; a,b=p['i'],p['j']
        if base[q] not in (-1,1): continue
        pc=Pooled(sc,ed,f,a,b)
        assert (a<b)==(base[q]>0)
        balanced=not pc.raw.any()
        modes={'all':np.ones(len(ed.cap),dtype=bool),'incident':pc.inc,'nonincident':~pc.inc}
        for name,mask in modes.items():
            # Index the actual equivalent unrestricted allocations by allowed groups.
            attainable=np.array([not np.any((al!=0)&~mask) for al in allocations(ed,kmax)])
            sens=direct_path(ed,pc.edq,mask)
            if not balanced: pc.prepare(mask)
            z=np.where(zs[:,q]==2,2,zs[:,q]*base[q])
            check=np.where(verified[:,q]==2,2,verified[:,q]*base[q])
            for k in range(kmax+1):
                yes=attainable&(used<=k)
                loss=int(np.isin(z[yes],[-1,0]).sum()); oracle_unknown=int((z[yes]==2).sum())
                rev=int((z[yes]==-1).sum()); w=int(np.isin(check[yes],[-1,0]).sum())
                if balanced:
                    c=exact_min(sens,int(pc.mu))
                    r=exact_min(sens,int(pc.mu+1))
                    stable=c is None or c>k
                    assert stable==(not loss) and ((r is None or r>k)==(not rev))
                    record=dict(status='integer',threshold=c,reversal_threshold=r)
                else:
                    record=pc.check(k)
                    stable=record['status']=='certified'
                assert not stable or loss==0, (view.name,q,k,name,record)
                tests.append(dict(pair=q,k=k,mask=name,enumerated=int(yes.sum()),oracle_loss=loss,oracle_reversal=rev,
                                  oracle_unknown=oracle_unknown,checked_loss=w,checked_unknown=int((check[yes]==2).sum()),
                                  certified=stable,check=record))
    return dict(view=view.name,mutable=mutable,N=len(view.y),names=view.names,tests=tests,rows=rows,
                counts=dict(allocations=len(rows),unique_centered_totals=len(store),
                            oracle_unknown=int((zs==2).sum()),checked_unknown=int((verified==2).sum()),
                            overlaps=int(((zs!=2)&(verified!=2)).sum())),
                baseline_oracle=base,entries=[(int(a),int(b)) for a,b in zip(sc.i,sc.j)],
                wall_seconds=perf_counter()-start)


def arithmetic_checks():
    """High-precision observed inclusion, plus brute-force support with cap and bands."""
    rng=np.random.default_rng(98310)
    xs=np.r_[rng.normal(0,10,size=256),[-300,-64,0.,64,300]]
    b=I(xs-rng.uniform(0,.3,len(xs)),xs+rng.uniform(0,.3,len(xs)))
    p,w=sigmoid(exact(xs)),sigprime(exact(xs))
    r=remainder(exact(xs),p,w,b)
    def encloses(left,right,truth):
        return mp.mpf(float(left))<=truth<=mp.mpf(float(right))
    def sig(x): return 1/(1+mp.exp(-x))
    for i,u in enumerate(xs):
        mp_u=mp.mpf(float(u)); value=sig(mp_u); slope=value*(1-value)
        assert encloses(p.lo[i],p.hi[i],value)
        assert encloses(w.lo[i],w.hi[i],slope)
        candidates=[b.lo[i],b.hi[i],0.,-2*u]
        for v in candidates:
            if b.lo[i]<=v<=b.hi[i]:
                t=mp.mpf(float(v))
                assert encloses(r.lo[i],r.hi[i],sig(mp_u+t)-value-slope*t)
    checked=0
    for rep in range(16):
        c=rng.integers(-16,17,size=(4,6))/8
        cap=rng.integers(1,4,size=6)
        ties=rng.random(6)<.4
        mask=rng.random(6)<.5
        s=Support(exact(c),ties,cap); s.partition(mask)
        al=np.array(list(product(*(range(-n if t else 0,n+1) for n,t in zip(cap,ties)))))
        costs=np.abs(al).sum(axis=1); inc=np.abs(al[:,mask]).sum(axis=1)
        for k in (0,1,2,4,8,12):
            for b0,b1 in [(0,k),(k//2,k),(0,k//2),(k//3,k//3)]:
                keep=(costs<=k)&(inc>=b0)&(inc<=b1)
                if not np.any(keep) or cap[mask].sum()<b0: continue
                bb=s.bounds(k,[b0,b1]); vals=al[keep]@c.T
                assert np.all(bb.lo<=vals.min(axis=0)) and np.all(bb.hi>=vals.max(axis=0))
                assert np.allclose(bb.lo,vals.min(axis=0),rtol=0,atol=1e-10) and np.allclose(bb.hi,vals.max(axis=0),rtol=0,atol=1e-10)
                checked+=1
    return dict(sigmoid_points=len(xs),partition_support_checks=checked)


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--data',default='data'); p.add_argument('--out',type=Path,default=Path('work/validation'))
    a=p.parse_args(); verify(a.data); mp.mp.dps=80
    t=perf_counter()
    m=MT(a.data)
    data=list(fixtures())+[(v,False,2) for v in m.matched('oracle')]
    for v in m.matched('oracle'):
        keep=np.r_[True,np.array([q[2:]!=r[2:] for q,r in zip(v.keys[:-1],v.keys[1:])])]
        # The pair keys are interleaved by question id in the sorted view; drop the
        # exact second cell chosen on the first alphabetic pair to leave one/pair.
        keys=set(tuple(xs[0]) for xs in m.by_pair.values())
        keep=np.array([key in keys for key in v.keys])
        q=View(v.name.replace('oracle','oracle_balanced'),v.names,v.i[keep],v.j[keep],v.y[keep],v.source[keep],tuple(k for k,use in zip(v.keys,keep) if use))
        data.append((q,False,2))
    summary=[]
    for v,mutable,k in data:
        x=run_fixture(v,mutable,k)
        x['cell_keys']=v.keys; x['source_rows']=v.source; x['tie_and_decisive_labels']=v.y
        write_json(a.out/f'{v.name}.json',x)
        summary.append(dict(view=v.name,N=x['N'],tests=len(x['tests']),counts=x['counts'], seconds=x['wall_seconds']))
        print(v.name,x['counts'],flush=True)
    write_json(a.out/'summary.json',dict(fixtures=summary,arithmetic=arithmetic_checks(),wall_seconds=perf_counter()-t))

if __name__=='__main__': main()
