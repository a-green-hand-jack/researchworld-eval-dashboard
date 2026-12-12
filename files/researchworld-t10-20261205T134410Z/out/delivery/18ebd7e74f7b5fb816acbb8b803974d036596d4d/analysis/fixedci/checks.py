"""Independent per-case measurement and baseline checks on reloaded outputs."""
import argparse
from fractions import Fraction
from itertools import permutations
import json
from math import comb, isclose, log, sqrt
from pathlib import Path
import subprocess
import tempfile

import numpy as np

from .baselines import betting_ppi
from .cases import real_frames, rng, synthetic_frames, sha
from .evaluate import Deployment, ELL, PRIMARY, endpoints_many, seeded
from .exact import D
from .seal import verify
from .tables import cond_file, load, pool_file, write_json


def take(n,k):
    return comb(n,k) if 0<=k<=n else 0


def segments(a,b):
    """Actual quantile coupling outcome masses via all CDF breakpoints, not q=a-b."""
    cuts=sorted({0,D,*map(int,a),*map(int,b)})
    return [(int(np.searchsorted(a,u,side='right')),int(np.searchsorted(b,u,side='right')),v-u)
            for u,v in zip(cuts,cuts[1:])]


def anchor_risk(out):
    """Compute central, directional, rare and reverse risks at C1 via exact
    endpoint segments and a separate, normalized fraction prior implementation.
    """
    tabs,meta=load(cond_file(out,(24,24,16),8))
    N=48
    for law in ('neutral','directional','rare','reverse'):
        masses=[Fraction(0) for _ in range(81)]
        for t in range(49):
            support=[k for k in range(25) if 0<=t-k<=24]
            plain=[comb(24,k)*comb(24,t-k) for k in support]
            odds={'directional':9,'reverse':Fraction(1,9)}.get(law,1)
            shift=[Fraction(v)*odds**k for v,k in zip(plain,support)]
            tprob=(Fraction(comb(56-t,8),comb(57,9)) if law=='rare' else Fraction(1,49))
            for k,v,sv in zip(support,plain,shift):
                prior=tprob*(Fraction(v,sum(plain))+sv/sum(shift))/2
                for x0 in range(9):
                    for x1 in range(9):
                        # Count gold placements in the *fixed audited positions*.
                        # This is a different integer identity from sample counting.
                        q=Fraction(take(8,x0)*take(16,t-k-x0)*take(8,x1)*take(16,k-x1),
                                   comb(24,t-k)*comb(24,k))
                        if q:
                            masses[9*x0+x1]+=prior*q
        assert sum(masses)==1
        for rule,tb in tabs.items():
            if rule.startswith('count_'):
                p=[sum(v for i,v in enumerate(masses) if i//9+i%9==s) for s in range(17)]
            else:
                p=masses
            val=sum(v*Fraction(sum((U-L)*d for L,U,d in segments(a,b)),D*N)
                    for v,a,b in zip(p,tb.a.T,tb.b.T))
            br=meta['design_risk'][rule][law]
            assert Fraction(br['lo_rational'])<=val<=Fraction(br['hi_rational']),(rule,law)
    # Check an exact score-aware coverage minimizer's observed interval
    # law independently, with the same draw coupling actually used in MC.
    l=[]
    for k in ('directional','count_directional','lr'):
        rule=meta['policy'][k];tb=tabs[rule]
        ds=[segments(a,b) for a,b in zip(tb.a.T,tb.b.T)]
        att=meta['audit'][rule]['argmin'];t=sum(att);p=Fraction(0)
        for x0 in range(9):
            for x1 in range(9):
                poss=Fraction(take(8,x0)*take(16,att[0]-x0)*take(8,x1)*take(16,att[1]-x1),
                              comb(24,att[0])*comb(24,att[1]))
                ix=x0+x1 if rule.startswith('count_') else 9*x0+x1
                p+=poss*Fraction(sum(d for L,U,d in ds[ix] if L<=t<=U),D)
        assert p==Fraction(meta['audit'][rule]['exact_min'])
        l.append(rule)
    return {'all_C1_arms_and_four_design_laws':True,'coverage_attainers_checked':l}


def scalar_betting(y,f,N,f_sum):
    """Direct prefix and grid loop following the PPI E.3 displayed equation."""
    z=[(int(v)-float(p)+1)/2 for v,p in zip(y,f)]
    n=len(z);s=sum(map(int,y)); h=[]
    for t in range(s,s+N-n+1):
        plus=minus=1.; ok=True
        for i,zi in enumerate(z):
            prefix=z[:i]
            m=(.5+sum(prefix))/(i+1)
            vhat=(.25+sum((u-m)**2 for u in prefix))/(i+1)
            lam=sqrt(2*log(40)/(n*vhat))
            rest=((t+N-f_sum)/2-sum(prefix))/(N-i)
            rest=max(0.,min(rest,1.))
            lp=lam if rest==0 else min(lam,.5/rest)
            lm=lam if rest==1 else min(lam,.5/(1-rest))
            plus*=1+lp*(zi-rest)
            minus*=1-lm*(zi-rest)
            ok &= max(plus,minus) < 40*(1+5e-12)
        if ok:
            h.append(t)
    return (min(h),max(h)) if h else (s,s)


def betting_check(data,source):
    frames=[f for f in synthetic_frames() if f.confirmatory]+real_frames(data,source=source)[0]
    verified=0
    for f in frames:
        rr=rng(78957,f.N,f.n)
        i=np.stack([rr.choice(f.N,f.n,replace=False) for _ in range(4)])
        mat=betting_ppi(f.Y[i],f.score[i],f.N,float(f.score.sum()))
        # First verify the scalar grid search at ladder sizes including continuous
        # scores; the full frame uses 2*48 binary searches rather than 16k grid.
        if f.N>192:
            continue
        scalar=np.asarray([scalar_betting(f.Y[j],f.score[j],f.N,float(f.score.sum())) for j in i])
        assert np.array_equal(np.column_stack(mat),scalar)
        verified+=len(i)
    N=10;n=5
    Y=np.asarray([1,0,1,0,0,1,1,0,0,0]);f=np.linspace(.07,.93,N)
    ids=np.asarray(list(permutations(range(N),n)))
    L,U=betting_ppi(Y[ids],f[ids],N,float(f.sum()))
    c=Fraction(int(np.count_nonzero((L<=sum(Y))&(sum(Y)<=U))),len(ids))
    assert c>=Fraction(19,20)
    reference=np.array([scalar_betting(Y[j],f[j],N,float(f.sum())) for j in ids[::211]])
    assert np.array_equal(reference,np.column_stack((L[::211],U[::211])))
    return {'scalar_replays_real_and_synthetic':verified,
            'small_frame_enumeration':{'N':N,'n':n,'orders':len(ids),'coverage':str(c)}}


def blw_check(out, upstream, rbinary='R'):
    """Cross-check the exact port against original R function on all study sizes."""
    from .baselines import blw
    from .exact import Experiment
    combos=sorted({(3,1),(12,4)} | {tuple(map(int,p.stem.split('-'))) for p in
                                      (out/'tables'/'pooled').glob('*.json')})
    script='a<-commandArgs(trailingOnly=TRUE);source(a[1]); for (z in a[-1]) { v<-as.integer(strsplit(z,"-")[[1]]); x<-CI_interval(v[1],v[2],0.05); cat(z,paste(x[1,],collapse=","),paste(x[2,],collapse=","),sep="|"); cat("\n") }'
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'check.R';p.write_text(script)
        cmd=[rbinary,'--vanilla','--slave','-f',str(p),'--args',str(upstream),*[f'{N}-{n}' for N,n in combos]]
        text=subprocess.check_output(cmd,text=True)
    version=subprocess.check_output([rbinary,'--version'],text=True).splitlines()[0]
    result={}
    for line in text.splitlines():
        design,L,U=line.split('|')
        N,n=map(int,design.split('-'))
        L=np.fromstring(L,sep=',',dtype=int);U=np.fromstring(U,sep=',',dtype=int)
        if pool_file(out,N,n).with_suffix('.npz').exists():
            h=load(pool_file(out,N,n))[0]['blw']
        else:
            h=blw(Experiment(N,0,n))
        lp,up=h.draw(np.arange(n+1),np.zeros(n+1,dtype=int))
        mismatch=np.flatnonzero((L!=lp)|(U!=up))
        result[design]={'observations_checked':n+1,'mismatch_count':len(mismatch),
                        'ties_or_discrepancies':[{'s':int(s),'R':[int(L[s]),int(U[s])],
                          'exact_port':[int(lp[s]),int(up[s])]} for s in mismatch]}
    assert len(result)==len(combos)
    return {'upstream_commit':'00986b682e56b47e2fb14d1a2bcc009fd75a1b64',
            'upstream_source_sha256':sha(upstream),'R_version':version,'by_design':result}


def independent_raw(f,a,row,z):
    ids=z['ordered_mask'];u=z['interval_u_cell'];N=f.N;n=f.n
    t=int(f.Y.sum());B=len(ids);meta=row['MC'];ss=f.Y[ids].sum(axis=1)
    assert ids.shape==(B,n) and B==meta['B'] and np.all(ids<N)
    assert np.all(np.diff(np.sort(ids,axis=1),axis=1)>0)
    assert np.all((0<=u)&(u<D))
    if a is not None:
        assert np.all((f.score[ids]>=.5).sum(axis=1)==a)
    e={k.removeprefix('endpoint_'):z[k].astype(np.int64) for k in z.files if k.startswith('endpoint_')}
    for k,i in e.items():
        L,U=i.T
        assert np.all((ss<=L)&(L<=U)&(U<=ss+N-n))
        width=(U-L)
        stat=meta['coverage_width_by_method'][k]
        numerator=int(width.sum()); mean=numerator/(B*N)
        cov=int(((L<=t)&(t<=U)).sum())
        assert mean==stat['mean_full_width'] or isclose(mean,stat['mean_full_width'],abs_tol=1e-14)
        assert cov==stat['covered'] and abs(cov/B-stat['coverage'])<1e-15
        # At a Wilson endpoint, the score-test statistic is +/- z_.975.
        for p in stat['wilson95']:
            if 1e-12<p<1-1e-12:
                assert abs((cov/B-p)**2/(p*(1-p)/B)-1.959963984540054**2)<1e-8
        if k==PRIMARY:
            continue
        dd=width-e[PRIMARY][:,1]+e[PRIMARY][:,0]
        s,ssq=int(dd.sum()),int((dd*dd).sum())
        mu=Fraction(s,B*N)
        var=Fraction(B*ssq-s*s,B*(B-1)*N*N)
        cx=meta['paired_savings'][k]
        assert abs(float(mu)-cx['savings_mc'])<1e-14
        assert abs(sqrt(float(var))-cx['sd_paired'])<1e-14
        if 'bounded_ci' in cx:
            eb=sqrt(2*float(var)*ELL/B)+14*(N-n)/N*ELL/(3*(B-1))
            assert abs(eb-cx['bounded_half_width'])<1e-14
    return e


def independent_exact(d,f,a,stored,cache):
    """Replay fixed-K risks through endpoint outcomes and gold placements.

    Within each fixed allocation, the hypergeometric argument counts possible
    placements of the K positives into the sampled slots, rather than possible
    samples given a fixed placement. Sum exact rational SRS allocations separately.
    """
    K0,K1=f.K;t=K0+K1;N=f.N;n=f.n
    den=comb(f.N0,K0)*comb(f.N1,K1)
    aw=(d.a_prob if a is None else {a:Fraction(1)})
    pooled_den=comb(N,t)
    pooled=[take(n,s)*take(N-n,t-s) for s in range(n+1)]
    laws={}
    for j in aw:
        if j not in d.tables:
            continue
        laws[j]=[(x+y,x*(j+1)+y,
                  take(n-j,x)*take(f.N0-n+j,K0-x)*take(j,y)*take(f.N1-j,K1-y))
                 for x in range(n-j+1) for y in range(j+1)]
        assert sum(v for _,_,v in laws[j])==den
    def by_obs(table, key):
        if key not in cache:
            br=[segments(x,y) for x,y in zip(table.a.T,table.b.T)]
            dlt=[sum((U-L)*p for L,U,p in z) for z in br]
            cache[key]=br,dlt
        br,dlt=cache[key]
        kc=(key,t)
        if kc not in cache:
            cache[kc]=[sum(p for L,U,p in z if L<=t<=U) for z in br]
        return dlt,cache[kc]
    for method,r in stored.items():
        if method in d.pool:
            dist,inc=by_obs(d.pool[method],('pool',method))
            W=Fraction(sum(x*y for x,y in zip(dist,pooled)),pooled_den*D*N)
            C=Fraction(sum(x*y for x,y in zip(inc,pooled)),pooled_den*D)
            F=Fraction(0)
        else:
            W=C=F=Fraction(0)
            for j,w in aw.items():
                table,e=d.table(j,method)
                if table is None:
                    W+=w*Fraction(N-n,N);C+=w;F+=w
                    continue
                wd,pc=by_obs(table,(j,method))
                row=[(s if e.mode=='count' else idx,v) for s,idx,v in laws[j] if v]
                W+=w*Fraction(sum(wd[k]*v for k,v in row),den*D*N)
                C+=w*Fraction(sum(pc[k]*v for k,v in row),den*D)
        assert W==Fraction(r['width']['rational']),(f.name,a,method,'width')
        assert C==Fraction(r['coverage']['rational']),(f.name,a,method,'coverage')
        assert F==Fraction(r['fallback']['rational']),(f.name,a,method,'fallback')


def replay_all(out,data,source,regenerate):
    lock,h=verify(out,data,source,deep=True)
    frames=sorted(list(synthetic_frames())+real_frames(data,source=source)[0],key=lambda f:f.design)
    rep=0;rows=0;exact_rows=0;score_rows={};last=None;d=None
    for f in frames:
        if last!=f.design:
            d=Deployment(out,f.design);last=f.design;cache={}
        for a in (None,*f.cond):
            p=out/'evaluation'/f.name/('SRS' if a is None else f'cond-n1-{a}')
            row=json.loads(p.with_suffix('.json').read_text())
            assert row['table_lock_sha256']==h
            independent_exact(d,f,a,row['exact_fixed_risk'],cache)
            exact_rows+=len(row['exact_fixed_risk'])
            with np.load(p.with_suffix('.npz'),allow_pickle=False) as z:
                e=independent_raw(f,a,row,z)
                if regenerate:
                    key,r=seeded(f,a,'main');assert key==row['MC']['main_seed_entropy']
                    i,u,E=endpoints_many(d,f,a,r,row['MC']['B'])
                    assert np.array_equal(i,z['ordered_mask']) and np.array_equal(u,z['interval_u_cell'])
                    assert all(np.array_equal(E[k],e[k]) for k in E)
            rep+=row['MC']['B'];rows+=1
            if f.confirmatory and a is None:
                score_rows[f.name]=row
    s0,s1=score_rows.values()
    for k in ('pooled_opt','pooled_equal_tail','blw'):
        a,b=[r['exact_fixed_risk'][k] for r in (s0,s1)]
        assert a['width']==b['width'] and a['coverage']==b['coverage'], k
    return {'table_lock_sha256':h,'evaluation_cases':rows,'main_repeats_total':rep,
            'independently_verified_fixed_K_exact_arms':exact_rows,
            'ordered_masks_and_endpoints_replayed':regenerate,'equal_total_pooled_exact_regression':True}


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',required=True,type=Path);ap.add_argument('--data',required=True,type=Path)
    ap.add_argument('--source',default='galaxies');ap.add_argument('--anchor-only',action='store_true')
    ap.add_argument('--upstream-r',type=Path);ap.add_argument('--r-binary',default='R')
    ap.add_argument('--regenerate-endpoints',action='store_true')
    a=ap.parse_args()
    res={'anchor_exact_independent_check':anchor_risk(a.out)}
    if not a.anchor_only:
        res['betting']=betting_check(a.data,a.source)
        res['replay']=replay_all(a.out,a.data,a.source,a.regenerate_endpoints)
    if a.upstream_r:
        res['published_BLW_comparator_replay']=blw_check(a.out,a.upstream_r,a.r_binary)
    write_json(a.out/'reports'/('anchor_check.json' if a.anchor_only else 'independent_checks.json'),res)
    print(json.dumps(res,indent=2),flush=True)
