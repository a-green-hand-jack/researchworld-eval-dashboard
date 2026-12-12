"""Independent small rational HG and high precision WSR test oracles, no final draws."""
from itertools import product
from decimal import Decimal, localcontext
from fractions import Fraction as F
from math import comb, perm
import argparse
import json
from pathlib import Path
import numpy as np
from auditstudy import hg,bet
from auditstudy.data import get_raw, mask
from auditstudy.run import Panel,DEV


def pmf(M,K,m,i):
    if max(0,m-M+K)<=i<=min(m,K):
        return F(comb(K,i)*comb(M-K,m-i),comb(M,m))
    return F(0)


def hg_box(M,m,x,c):
    L=max(K+1 for K in [-1]+[K for K in range(M+1) if sum((pmf(M,K,m,i) for i in range(x,m+1)),F(0)) <= c])
    return L,M-max(K+1 for K in [-1]+[K for K in range(M+1) if sum((pmf(M,K,m,i) for i in range(m-x,m+1)),F(0)) <= c])


def truth_outcomes(M,K,m):
    return [(i,pmf(M,K,m,i)) for i in range(max(0,m-M+K),min(m,K)+1)]


def rational_panel(M,m):
    Kset=list(product(*(range(u+1) for u in M)))
    Xset=list(product(*(range(u+1) for u in m)))
    pm=dict((K,dict(((i,j),p*r) for (i,p),(j,r) in product(*(truth_outcomes(t,k,n) for t,k,n in zip(M,K,m)))))
            for K in Kset)
    scores={x:sum((F(t*i,n) if n else F(0) for t,i,n in zip(M,x,m)),F(0)) for x in Xset}
    tails={(x,K):sum((p for o,p in pm[K].items() if scores[o]>=scores[x]),F(0)) for x in Xset for K in Kset}
    ws=hg.workspace(M,sum(m))
    probs=0
    h0= M[0]*m[1] if m[1] else 1
    h1= M[1]*m[0] if m[0] else 1
    n=sum(m)
    for x,K in tails:
        q=(*M,*m,h0,h1,h0*x[0]+h1*x[1],1)
        assert abs(hg.prob(q,*K,ws)-float(tails[x,K]))<=2e-11
        probs+=1
    cases=0;capped=0
    checked=[]
    for mode in (0,1,2):
        interval={}
        for z,x in enumerate(Xset):
            if mode==2:
                exact_boxes = [hg_box(t,b,v,F(1,80)) for t,b,v in zip(M,m,x)]
                a,u=map(sum,zip(*exact_boxes))
            else:
                box = [hg_box(t,b,v,F(1,800)) for t,b,v in zip(M,m,x)] if mode==0 else [(0,t) for t in M]
                keep=[K for K in Kset if all(l<=k<=u for k,(l,u) in zip(K,box))]
                refl = [(t-u,t-l) for t,(l,u) in zip(M,box)]
                keep_refl=[K for K in Kset if all(l<=k<=u for k,(l,u) in zip(K,refl))]
                xref=tuple(u-v for u,v in zip(m,x))
                c=F(9,400) if mode==0 else F(1,40)
                a=max([-1]+[t for t in range(sum(M)+1) if max((tails[x,K] for K in keep if sum(K)<=t),default=F(0))<=c])+1
                u=sum(M)-max([-1]+[t for t in range(sum(M)+1) if max((tails[xref,K] for K in keep_refl if sum(K)<=t),default=F(0))<=c])-1
            feas=sum(x),sum(M)-n+sum(x)
            a,u=max(feas[0],a),min(feas[1],u)
            if a>u:
                a,u=feas
            l,r,f,_=hg.fit_strata(*M,*m,*x,ws,8*z+8,8192,mode)
            if not f&hg.AMBIG:
                assert (l,r)==(a,u),(M,m,x,mode,(l,r),(a,u),f)
            else:
                assert l<=a<=u<=r,(M,m,x,mode,(l,r),(a,u),f)
            l2,r2,f2,_=hg.fit_strata(*M,*m,*x,ws,8*z+12,1,mode)
            assert l2<=l<=r<=r2
            capped+=int(bool(f2&hg.CAP))
            interval[x]=(l,r)
            cases+=1
        for K in Kset:
            v=sum((p for x,p in pm[K].items() if interval[x][0]<=sum(K)<=interval[x][1]),F(0))
            assert 20*v >= 19
            checked.append(float(v))
    return cases,probs,len(checked),min(checked),capped


def log_series(a,terms):
    z=(a-1)/(a+1)
    s=2*sum((z**(2*j+1)/F(2*j+1) for j in range(terms)),F(0))
    # Bound all later denominators by the first omitted one, then sum the geometric series.
    r=2*z**(2*terms+1)/(F(2*terms+1)*(1-z*z))
    return s,s+r


def test_ln40():
    l,u=log_series(F(2),45); p,q=log_series(F(5,4),20)
    assert F.from_float(np.nextafter(bet.LOG40,-np.inf))<5*l+p
    assert F.from_float(np.nextafter(bet.LOG40,np.inf))>5*u+q


def oracle_prefix(s,idx,y,Ks):
    with localcontext() as ctx:
        ctx.prec=72
        M,n=len(s),len(y)
        s=list(map(Decimal.from_float,map(float,s)))
        R=1+max(s)-min(s)
        z=[(Decimal(int(v))-s[i]+max(s))/R for i,v in zip(idx,y)]
        a=Decimal('.5'); d=Decimal('.25'); N=2*Decimal(40).ln()
        off=M*max(s)-sum(s)
        lam=[]; prefix=[Decimal(0)]
        for i,v in enumerate(z):
            lam.append((N*(i+1)/(n*d)).sqrt())
            prefix.append(prefix[-1]+v)
            mean=(a+prefix[-1])/(i+2)
            d+=(v-mean)**2
        result=[]
        for K in Ks:
            total=(K+off)/R
            upper=lower=Decimal(1)
            maxpos=maxneg=Decimal(1)
            for i,v in enumerate(z):
                # Decimal can be +/-tiny at an exactly-feasible boundary.
                mu=min(Decimal(1),max(Decimal(0),(total-prefix[i])/(M-i)))
                lp=min(lam[i],a/mu) if mu else lam[i]
                ln=min(lam[i],a/(1-mu)) if mu<1 else lam[i]
                upper*=1+lp*(v-mu)
                lower*=1-ln*(v-mu)
                maxpos=max(maxpos,upper); maxneg=max(maxneg,lower)
            result.append((maxpos>=40,maxneg>=40,max(upper,lower)>=40))
        return result


def bet_fixtures():
    rng=np.random.default_rng(172)
    checked=0; prefix_not_final=0; both_signs=[0,0]; intervals=0
    for rep in range(24):
        M,n=47,25
        s=np.tile(np.array([0,.25,.662,.75,.999]),10)[:M]
        if rep%4==0:
            s[:]=.5
        idx=rng.choice(M,n,replace=False)
        y=(rng.random(n)<.4).astype(float) if rep%4<2 else np.r_[np.ones(n//2),np.zeros(n-n//2)]
        if rep%2:
            y=y[::-1].copy()
        info=bet.frame_info(s)
        z,p,lam=bet.prepare(s[idx],y,info[0],info[1]); x=int(y.sum())
        Ks=list(range(x,M-n+x+1))
        oracle=oracle_prefix(s,idx,y,Ks)
        accepted=[]
        for K,(pos,neg,fixed) in zip(Ks,oracle):
            for j,value in enumerate([pos,neg]):
                status=bet.test_direction(K,M,info[1],info[2],z,p,lam,1-2*j)
                assert status==-1 or bool(status)==value
                both_signs[j]+=int(value)
                checked+=1
            if (pos or neg) and not fixed:
                prefix_not_final+=1
            if not (pos or neg):
                accepted.append(K)
        l,u,f=bet.bet_fit(M,s[idx],y,info)
        if not f&hg.AMBIG:
            assert (l,u)==((min(accepted),max(accepted)) if accepted else (x,M-n+x))
        intervals+=1
    assert prefix_not_final and all(both_signs)
    # Every feasible candidate can be rejected in a rare realized path. Check that
    # the inversion observes the last legal endpoint and uses the prescribed fallback.
    s=np.r_[np.zeros(40),np.ones(100)]
    idx=np.arange(40); y=np.ones(40)
    extreme=oracle_prefix(s,idx,y,range(40,141))
    assert all(t[0] for t in extreme)
    assert bet.bet_fit(len(s),s[idx],y,bet.frame_info(s))==(40,140,hg.BET_EMPTY)
    return dict(fixture_intervals=intervals,candidate_directions=checked,prefix_only_rejections=prefix_not_final,
                rejection_witnesses_by_direction=both_signs, all_rejected_grid_fallback=True)


def bet_exact_srs():
    M,n=18,9
    s=np.full(M,.5)
    info=bet.frame_info(s)
    miss=[0]*(M+1)
    for bits in product((0.,1.),repeat=n):
        y=np.array(bits)
        l,u,f=bet.bet_fit(M,s[:n],y,info)
        x=int(y.sum())
        for K in range(x,M-n+x+1):
            if not l<=K<=u:
                miss[K]+=perm(K,x)*perm(M-K,n-x)
    denom=perm(M,n)
    assert max(miss)>0 and 20*max(miss)<=denom
    return dict(ordered_outcome_patterns=2**n,totals_verified=M+1,min_exact_coverage=float(1-F(max(miss),denom)))


def exposure_check(data_dir,table_dir):
    # Paired fits identical when every non-audited label is flipped; score output need not be.
    c='R-FOREST-100'
    s,y,_=get_raw(c,data_dir)
    n,M=100,len(y)
    idx=mask(M,n,DEV,c,388)
    yp=1-y
    yp[idx]=y[idx]
    assert yp.sum()!=y.sum()
    with np.load(table_dir/f'{M}-{n}.npz') as tab:
        p=Panel(s,n,'balanced score-only',tab,8192)
    a=p.work(idx,y[idx],1); b=p.work(idx,yp[idx],2)
    for j in (0,1,2,4):
        assert np.array_equal(a[j],b[j],equal_nan=True)
    return {'test':'flip every non-audit outcome with audit and frame scores fixed','fits_equal':True,'cell':c}


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--data-dir',type=Path,required=True); ap.add_argument('--table-dir',type=Path,required=True)
    args=ap.parse_args()
    test_ln40()
    fixtures=[(M,m) for M in [(1,3),(2,4),(4,5)] for m in product(*(range(t+1) for t in M))]
    fixtures.extend([((8,8),(4,4)),((3,19),(2,11)),((7,17),(1,8)),((3,15),(0,10))])
    hgc=[rational_panel(M,m) for M,m in fixtures]
    info={'hg_conditional':dict(designs=len(hgc),endpoints=sum(v[0] for v in hgc),probability_checks=sum(v[1] for v in hgc),
                               coverage_checks=sum(v[2] for v in hgc),min_exact_coverage=min(v[3] for v in hgc),
                               capped_outward_checks=sum(v[4] for v in hgc)),
          'bet_decimal':bet_fixtures(),'bet_srs':bet_exact_srs(),
          'outcome_exposure': exposure_check(args.data_dir,args.table_dir)}
    cov=[]
    for M in [2,3,9,15,20,29]:
        for n in range(M+1):
            intervals=[hg.marginal_interval(M,n,x,.025) for x in range(n+1)]
            for x,(a,b,f) in enumerate(intervals):
                l,u=hg_box(M,n,x,F(1,40))
                assert (a<=l<=u<=b if f&hg.AMBIG else (a,b)==(l,u))
            for K in range(M+1):
                v=sum((p for x,p in truth_outcomes(M,K,n) if intervals[x][0]<=K<=intervals[x][1]),F(0))
                assert 20*v>=19
                cov.append(float(v))
    info['srs_hg']={'coverage_checks':len(cov),'min_exact_coverage':min(cov)}
    print(json.dumps(info,indent=2))


if __name__=='__main__':
    main()
