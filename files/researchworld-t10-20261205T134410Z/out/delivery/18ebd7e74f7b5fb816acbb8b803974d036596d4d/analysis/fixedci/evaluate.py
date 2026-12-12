"""Stage 2: replay locked tables and measure exact and paired fixed-frame risks."""
import argparse
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from math import ceil, comb, log, sqrt
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.special import ndtri

from .baselines import betting_ppi, poststrat_wald, ppi_plus
from .cases import real_frames, rng, synthetic_frames
from .exact import (D, Experiment, allocation_weights, audit, fixed_m, fixed_risk,
                    tv_floor)
from .seal import verify
from .solve import box
from .tables import cond_file, load, pair, pool_file, tag, write_json

PRIMARY='frontier_directional'
POLICY={PRIMARY:'directional','frontier_neutral':'neutral',
        'count_directional':'count_directional','count_neutral':'count_neutral',
        'lr_rand':'lr','lr_det':'lr_det','sidak':'sidak'}
POOL={'pooled_opt':'neutral','pooled_equal_tail':'equal_tail','blw':'blw'}
MC_ONLY=('ppi_betting','ppi_plus','poststrat_wald')
CAP=500_000  # declared pre-main; no sequential extension
SEED=92844577
EPS=.0025
ELL=log(16/.05)
CHUNK=1024


def nznum(v):
    return {'value':float(v),'rational':str(v)}


def _guarantee(method):
    if method in POLICY:
        return 'conditionally_exact_also_SRS'
    if method in POOL:
        return 'SRS_exact_not_conditionally_certified'
    if method=='ppi_betting':
        return 'SRS_time_uniform_applicable_PPI_E3'
    return 'Wald_not_exact'


class Deployment:
    def __init__(self,root,d):
        self.N0,self.N1,self.n=d
        self.N=self.N0+self.N1
        self.d=d
        self.a_prob=allocation_weights(*d)
        self.tables={};self.stats={};self.exps={}
        for a in self.a_prob:
            p=cond_file(root,d,a)
            gated=json.loads(p.with_suffix('.json').read_text())
            self.stats[a]=gated
            if gated['gate']=='enabled':
                self.tables[a]=load(p)[0]
                self.exps[a]={k:Experiment(*d,a,mode=k) for k in ('full','count')}
        t,m=load(pool_file(root,self.N,self.n))
        self.poolmeta=m
        self.pool_exp=Experiment(self.N,0,self.n)
        self.pool={k:t[m['policy'][v]] for k,v in POOL.items() if v in m['policy']}
        self.score_methods=(tuple(POLICY) if self.N<=192 else (PRIMARY,))
        self.policy_methods=self.score_methods+tuple(self.pool)

    def table(self,a,k):
        label=self.stats[a]['policy'][POLICY[k]]
        if label=='logical':
            return None,None
        mode='count' if label.startswith('count_') else 'full'
        return self.tables[a][label],self.exps[a][mode]

    def exact(self,K,a=None):
        N=self.N
        logical=(Fraction(N-self.n,N),Fraction(1))
        risk={}
        for k in self.score_methods:
            wt=Fraction(0);cv=Fraction(0);fb=Fraction(0)
            weights=({a:Fraction(1)} if a is not None else self.a_prob)
            for aa,p in weights.items():
                t,e=self.table(aa,k)
                if t is None:
                    q,v=logical
                    fb+=p
                else:
                    q,v=fixed_risk(e,t,K)
                wt+=p*q;cv+=p*v
            risk[k]={'width':nznum(wt),'coverage':nznum(cv),'fallback':nznum(fb),
                     'guarantee':_guarantee(k)}
        if a is None:
            for k,t in self.pool.items():
                w,c=fixed_risk(self.pool_exp,t,(sum(K),0))
                risk[k]={'width':nznum(w),'coverage':nznum(c),'fallback':nznum(Fraction(0)),
                         'guarantee':_guarantee(k)}
        return risk

    def unconditional_audit(self):
        """Sum exact coverage *numerators*, because allocation probabilities
        cancel the conditional urn denominator at every fixed composition K.
        """
        wd=comb(self.N,self.n)*D
        res={}
        for method in self.score_methods:
            eval_allocs={};fb=Fraction(0); accum=None; vac=0
            for a,p in self.a_prob.items():
                t,e=self.table(a,method)
                if t is None:
                    fb+=p;vac+=int(wd*p)
                    eval_allocs[a]={'coverage_min':1.,'exact_min':'1','logical':True}
                    continue
                c,k,counts=audit(e,t)
                assert c>=Fraction(19,20)
                eval_allocs[a]={'coverage_min':float(c),'exact_min':str(c),'argmin':k,'logical':False}
                if accum is None:
                    accum=[v.astype(object) for v in counts]
                else:
                    for i,count in enumerate(counts):
                        accum[i]+=count
            if accum is None:
                low,arg=Fraction(1),(0,0)
            else:
                v,t,j=min((int(vv),t,j) for t,a in enumerate(accum) for j,vv in enumerate(a))
                low=Fraction(v+vac,wd)
                k1=max(0,t-self.N0)+j
                arg=(t-k1,k1)
            assert low>=Fraction(19,20)
            res[method]={'SRS_coverage_min':nznum(low),'argmin_K':arg,
                         'allocation_conditional_audits':eval_allocs,
                         'fallback':nznum(fb),
                         'coverage_constraint_rows':(self.N0+1)*(self.N1+1),
                         'guarantee':_guarantee(method)}
        for method,rule in POOL.items():
            if rule not in self.poolmeta['policy']:
                continue
            aud=self.poolmeta['audit'][self.poolmeta['policy'][rule]]
            res[method]={'SRS_coverage_min':nznum(Fraction(aud['exact_min'])),'argmin_t':aud['argmin'][0],
                         'fallback':nznum(Fraction(0)), 'coverage_constraint_rows':self.N+1,
                         'guarantee':_guarantee(method)}
        return res

    def fixed_certificate(self,K,a):
        """Oracle risk certificate only; no oracle interval enters evaluation."""
        t,e=self.table(a,PRIMARY)
        if t is None:
            return {'status':'not_computed_disabled_allocation'}
        m=fixed_m(e,K)
        lo,b=box(e,m,oracle=True)
        tv=tv_floor(e,K)
        # Explicit empty-stratum floor; no use of unknown totals for this bound.
        empty=max([Fraction(0)]+[Fraction(19*(Nh+1)-20,20*e.N)
                                for Nh,nh in zip((e.N0,e.N1),(e.n-e.n1,e.n1)) if Nh and nh==0])
        full_lo=max(lo,tv,empty)
        candidates={k:fixed_risk(ee,tt,K)[0] for k in self.score_methods
                    for tt,ee in [self.table(a,k)] if tt is not None}
        full_hi=min(candidates.values())
        assert full_lo<=full_hi
        lr=candidates['lr_rand']
        return {'status':'certified','oracle_box_lower':nznum(lo),'tv_lower':nznum(tv),
                'unsampled_bin_lower':nznum(empty),'optimal_width_bracket':pair(full_lo,full_hi),
                'LR_headroom_bracket':pair(max(0,lr-full_hi),lr-full_lo),
                'oracle_solver':b}

    def endpoints(self,f,ids,u,conditional):
        Y=f.Y[ids]
        ff=f.score[ids]
        gg=ff>=.5
        x1=(Y*gg).sum(axis=1,dtype=int)
        a=gg.sum(axis=1,dtype=int)
        s=Y.sum(axis=1,dtype=int)
        ep={}
        for k in self.score_methods:
            L=s.copy();U=s+self.N-self.n
            for aa in np.unique(a):
                ix=np.flatnonzero(a==aa)
                t,e=self.table(int(aa),k)
                if t is None:
                    continue
                x=s[ix] if e.mode=='count' else (s[ix]-x1[ix])*(aa+1)+x1[ix]
                L[ix],U[ix]=t.draw(x,u[ix])
            ep[k]=(L,U)
        if conditional is None:
            for k,t in self.pool.items():
                ep[k]=t.draw(s,u)
            ep['ppi_betting']=betting_ppi(Y,ff,self.N,float(f.score.sum()))
            ep['ppi_plus']=ppi_plus(Y,ff,self.N,float(f.score.mean()))
        ep['poststrat_wald']=poststrat_wald(Y,gg,self.N0,self.N1)
        for k,(L,U) in ep.items():
            assert np.all((s<=L)&(L<=U)&(U<=s+self.N-self.n)),k
        return ep


def bernstein(sd,B,r):
    return sqrt(2*sd*sd*ELL/B)+7*2*r*ELL/(3*(B-1))


def required_b(sd,r):
    lo,hi=10_000,10_000
    while bernstein(1.25*sd,hi,r)>EPS:
        hi*=2
    while lo<hi:
        b=(lo+hi)//2
        if bernstein(1.25*sd,b,r)<=EPS:
            hi=b
        else:
            lo=b+1
    return lo


def wilson(k,B):
    z=ndtri(.975)
    p=k/B
    z2=z*z/B
    c=(p+z2/2)/(1+z2)
    h=z*sqrt(p*(1-p)/B+z2/(4*B))/(1+z2)
    return max(0.,c-h),min(1.,c+h)


def seeded(f,a,phase):
    key=f'{f.name}|{a}|{phase}'.encode()
    keyseq=[SEED]+list(map(int,np.frombuffer(sha256(key).digest()[:16],dtype='<u4')))
    return keyseq, [rng(*keyseq,key) for key in (1,2,3)]


def draws(f,a,r,B):
    mask,order,random=r
    if a is None:
        ids=np.stack([mask.choice(f.N,f.n,replace=False,shuffle=False) for _ in range(B)])
    else:
        g=f.score>=.5
        i,j=np.flatnonzero(~g),np.flatnonzero(g)
        ids=np.stack([np.r_[mask.choice(i,f.n-a,replace=False,shuffle=False),
                            mask.choice(j,a,replace=False,shuffle=False)] for _ in range(B)])
    return order.permuted(ids,axis=1),random.integers(D,size=B,dtype=np.int64)


def endpoints_many(d,f,a,r,B):
    ep=defaultdict(list); ids=[];uu=[]
    for b in range(0,B,CHUNK):
        i,u=draws(f,a,r,min(CHUNK,B-b))
        ids.append(i);uu.append(u)
        for k,(L,U) in d.endpoints(f,i,u,a).items():
            ep[k].append(np.column_stack((L,U)))
    cast=np.uint8 if f.N<256 else np.uint16 if f.N<65536 else np.uint32
    return np.concatenate(ids).astype(cast), np.concatenate(uu), {k:np.concatenate(v).astype(cast) for k,v in ep.items()}


def paired_width(f,ref,cand):
    w=lambda v: (v[:,1].astype(np.int64)-v[:,0].astype(np.int64))
    return (w(ref)-w(cand))/f.N


def mc(d,f,a,risk):
    pilotseed,rr=seeded(f,a,'pilot')
    _,_,pilot=endpoints_many(d,f,a,rr,1000)
    primary=(f.confirmatory and a is None)
    r=(f.N-f.n)/f.N
    pstats={}; desired=10_000
    for method in MC_ONLY:
        if method not in pilot:
            continue
        sd=float(np.std(paired_width(f,pilot[method],pilot[PRIMARY]),ddof=1))
        is_primary=primary and method=='ppi_betting'
        demand=(required_b(sd,r) if is_primary else max(10_000,ceil((1.25*ndtri(.975)*sd/EPS)**2)))
        desired=max(desired,demand)
        pstats[method]={'pilot_sd':sd,'desired_n':demand,'sizing':'empirical_Bernstein' if is_primary else 'normal'}
    B=min(CAP,desired)
    mainseed,rr=seeded(f,a,'main')
    ids,u,E=endpoints_many(d,f,a,rr,B)
    t=sum(f.K)
    stat={}; diffs={}
    for method,h in E.items():
        w=(h[:,1].astype(int)-h[:,0].astype(int))/f.N
        cov=int(np.count_nonzero((h[:,0]<=t)&(t<=h[:,1])))
        stat[method]={'mean_full_width':float(np.mean(w)), 'sd_full_width':float(np.std(w,ddof=1)),
                      'covered':cov,'coverage':cov/B,'wilson95':wilson(cov,B),
                      'guarantee':_guarantee(method)}
        if method==PRIMARY:
            continue
        diff=paired_width(f,h,E[PRIMARY])
        assert np.max(np.abs(diff))<=r
        avg=float(diff.mean()); sd=float(diff.std(ddof=1))
        u1=(primary and method in ('ppi_betting','pooled_opt'))
        has_exact=(method in risk and PRIMARY in risk)
        z=ndtri(1-.05/(8 if u1 else 2))
        q=z*sd/sqrt(B)
        row={'baseline':method,'candidate':PRIMARY,'savings_mc':avg,'sd_paired':sd,
             'normal_ci':[avg-q,avg+q],'normal_ci_kind':'family4_Bonferroni' if u1 else 'pointwise_95',
             'normal_half_width':q,'unit':'full_prevalence_width','exact_available':has_exact,
             'u1_family':u1}
        if u1 and not has_exact:
            hwd=bernstein(sd,B,r)
            row.update({'bounded_ci':[avg-hwd,avg+hwd],'bounded_ci_kind':'empirical_Bernstein_family4',
                        'bounded_half_width':hwd,'verified_abs_bound':r})
        if has_exact:
            v=Fraction(risk[method]['width']['rational'])-Fraction(risk[PRIMARY]['width']['rational'])
            row['exact_savings']=nznum(v)
        diffs[method]=row
    fallback_freq=sum(not bool(d.tables.get(int(aa))) for aa in (f.score[ids]>=.5).sum(axis=1))/B
    raw={'ordered_mask':ids,'interval_u_cell':u,**{'endpoint_'+k:v for k,v in E.items()}}
    return {'B':B,'pilot_B':1000,'desired_main_B':desired,'main_cap':CAP,'main_seed_entropy':mainseed,
            'pilot_seed_entropy':pilotseed,'pilot':pstats,'coverage_width_by_method':stat,
            'paired_savings':diffs,'logical_allocation_fallback_frequency':fallback_freq},raw


def evaluate_case(root,d,f,a,lock_hash):
    start=perf_counter()
    dest=root/'evaluation'/f.name/('SRS' if a is None else f'cond-n1-{a}')
    risk=d.exact(f.K,a)
    cert=None if a is None else d.fixed_certificate(f.K,a)
    repeats,raw=mc(d,f,a,risk)
    meta=f.manifest() | {'table_lock_sha256':lock_hash,'regime':'SRS' if a is None else 'conditional',
           'n1':a,'exact_fixed_risk':risk,'fixed_frame_certificate':cert,'MC':repeats,
           'case_seconds':perf_counter()-start}
    dest.parent.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(dest.with_suffix('.npz'),**raw)
    write_json(dest.with_suffix('.json'),meta)
    print('evaluation', f.name, meta['regime'], 'n1',a, 'B',repeats['B'],
          'seconds',round(meta['case_seconds'],3),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True); p.add_argument('--data',type=Path,required=True)
    p.add_argument('--source',default='galaxies');p.add_argument('--sizes',type=int,nargs='+')
    p.add_argument('--partition',default='0/1');p.add_argument('--srs-only',action='store_true')
    p.add_argument('--cond-only',action='store_true')
    a=p.parse_args()
    lock,digest=verify(a.out,a.data,a.source,deep=True)
    fs,source=real_frames(a.data,source=a.source)
    cases=list(synthetic_frames())+fs
    if a.sizes:
        cases=[f for f in cases if f.N in a.sizes]
    ix,B=map(int,a.partition.split('/')); assert 0<=ix<B
    groups=defaultdict(list)
    for f in cases:
        groups[f.design].append(f)
    for k in sorted(groups,key=lambda k:(sum(k[:2]),k))[ix::B]:
        deploy=Deployment(a.out,k)
        if not a.cond_only:
            write_json(a.out/'deployment_audit'/f'{tag(k)}.json',{
                       'design':k,'coverage':deploy.unconditional_audit(),'table_lock_sha256':digest})
        for f in groups[k]:
            if not a.cond_only:
                evaluate_case(a.out,deploy,f,None,digest)
            if not a.srs_only:
                for i in f.cond:
                    evaluate_case(a.out,deploy,f,i,digest)


if __name__=='__main__':
    main()
