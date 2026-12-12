"""Independent checks on delivered records and boundary-sensitive geometry."""
import argparse
from fractions import Fraction as F
from functools import lru_cache
from itertools import accumulate, product
import json
from math import comb, isqrt, log, sqrt
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.special import betaincinv
from scipy.stats import binom

from common import AUDIT_DEPTHS, CAL_DEPTHS, FIX_CASES, N_FITS, N_FIXED
from fitted import binary_items, smooth_items
from geometry import Region, box_tables
from summarize import files


def cp_lower(k,n,e):
    return np.where(k==0,0.,betaincinv(k,n-k+1,e))


def audit_invariants(d, method_col):
    assert d.lo.between(0,1).all() and d.hi.between(0,1).all() and (d.lo<=d.hi).all()
    assert (d.call == np.where(d.hi<.9,'under',np.where(d.lo>.9,'above','unresolved'))).all()
    assert ((d.lo==0)&(d.hi==1))[d.failed!=0].all()
    n = d.n.to_numpy()
    for method,count in [('histogram','hist_k'),('oracle','latent_k')]:
        s = d[method_col]==method
        k = d.loc[s,count].to_numpy()
        assert np.allclose(d.loc[s,'lo'],cp_lower(k,n[s],.025),atol=1e-12,rtol=0)
        assert np.allclose(d.loc[s,'hi'],1-cp_lower(n[s]-k,n[s],.025),atol=1e-12,rtol=0)
    f = d[method_col].isin(['directional','box'])
    for j in range(4):
        assert d[f'in{j}'][f].between(0,n[f]).all() and d[f'out{j}'][f].between(0,n[f]).all()
    a = d.loc[f,[f'in{i}' for i in range(4)]].to_numpy()
    b = d.loc[f,[f'out{i}' for i in range(4)]].to_numpy()
    delta = np.array((.005,.01,.025,.05))
    n = n[f,None]
    lo = np.maximum(0,np.max((cp_lower(a,n,.00625)-delta)/(1-delta),axis=1))
    hi = np.minimum(1,np.min((1-cp_lower(b,n,.00625))/(1-delta),axis=1))
    invalid = lo>hi
    assert (d.loc[f,'failed'].astype(bool)==invalid).all()
    assert np.allclose(d.loc[f,'lo'],np.where(invalid,0,lo),atol=1e-12,rtol=0)
    assert np.allclose(d.loc[f,'hi'],np.where(invalid,1,hi),atol=1e-12,rtol=0)


@lru_cache(maxsize=None)
def fraction_flags(m):
    """Verify independently using integer binomial tails at 7/20, not SciPy."""
    den = 20**m
    cdf = list(accumulate(comb(m,k)*7**k*13**(m-k) for k in range(m+1)))
    assert cdf[-1]==den
    tail = [den]+[den-a for a in cdf[:-1]]
    d = [F('.005'),F('.01'),F('.025'),F('.05')]
    def cf(div):
        inn = [[t*e.denominator*div <= e.numerator*den for t in tail] for e in d]
        out = [[t*e.denominator*div <= e.numerator*den-int(div==2) for t in cdf] for e in d]
        return np.array(inn,dtype=np.int64),np.array(out,dtype=np.int64)
    return {'directional':cf(1),'box':cf(2)}


@lru_cache(maxsize=None)
def exact_cdf_rows(m,cells):
    """Independent integer binomial kernels for outward dyadic matrix replay."""
    scale = 2**42
    co = [comb(m,k) for k in range(m)]
    gg = [list(accumulate(co[k]*i**k*(cells-i)**(m-k) for k in range(m))) for i in range(cells+1)]
    den = cells**m
    low = [[v*scale//den for v in r] for r in gg[1:]]
    neg_hi = [[-((v*scale+den-1)//den) for v in r] for r in gg[:-1]]
    return tuple(np.concatenate((np.array(low,dtype=object).T,np.array(neg_hi,dtype=object).T))), tuple(int(i*20>=7*cells) for i in range(cells))


def cert_replay(r,data):
    scale,duals = 2**42,2**36
    m,k,n = r.m,int(r.lp_cells),r.n
    eta = .025 if r.method=='count_lp_eta025' else .05
    cdf = np.cumsum(data)[:-1]
    # Source implementation used a rational upper log bound and integer sqrt.
    # Reconstruct epsilon independently at much finer precision than dyadic quantum.
    from decimal import Decimal, localcontext, ROUND_CEILING
    with localcontext() as ctx:
        ctx.prec=90
        v = (Decimal(2)/Decimal(str(eta))).ln() * (scale*scale)/(2*Decimal(int(n)))
        e = isqrt(int(v.to_integral_value(rounding=ROUND_CEILING))) + 1
    obs = [int(i)*scale for i in cdf]
    b = [min(scale,(j+n-1)//n+e) for j in obs]+[-max(0,j//n-e) for j in obs]
    rows,c = exact_cdf_rows(m,k)
    p = []
    for sign,name in [(1,'min'),(-1,'negmax')]:
        v = np.array(c,dtype=object)*(scale*duals*sign)
        rhs = 0
        s = getattr(r,name+'_dual')
        if isinstance(s,str):
            for term in s.split(';'):
                j,w = (int(t) for t in term.split(':'))
                assert 0<=j<2*m and w>0
                v += rows[j]*w
                rhs += b[j]*w
        p.append(F((int(v.min())-rhs)*sign,scale*duals))
    lo,hi = (max(0,min(1,x)) for x in p)
    assert F.from_float(r.lo)<=lo and F.from_float(r.hi)>=hi
    assert abs(r.lo-float(lo))<3e-15 and abs(r.hi-float(hi))<3e-15


def verify_fixed(run):
    d = files(run,'fixed-*.csv.gz')
    audit_invariants(d,'method')
    by = ['case','world','m','n','method']
    common = ('directional','box','histogram','oracle')
    expected = set()
    for c in ('strong','weak','boundary','interior'):
        for m in (20,50,100,200,400,800,1600):
            for n in set([2000,640000//m,3200000//m]):
                expected.update((c,-1,m,n,v) for v in common)
                if m<=100 and n in (2000,640000//m):
                    expected.add((c,-1,m,n,'count_lp'))
                if c!='interior' and (m,n)==(20,32000):
                    expected.add((c,-1,m,n,'count_lp_800'))
    expected.update(('equivalence',w,4,32000,v) for w in (0,1) for v in (*common,'count_lp'))
    assert not d.duplicated(by+['seed']).any() and set(d.groupby(by).groups)==expected
    for key,x in d.groupby(by):
        assert sorted(x.seed)==list(range(20 if key[-1]=='count_lp_800' else N_FIXED))
    dkey = ['case','m','n','seed']
    histories = {}
    for r in files(run,'joint-*.csv.gz').itertuples(index=False):
        a,b,c = (np.array(json.loads(v),dtype=np.int64) if isinstance(v,str) else None for v in (r.first,r.second,r.third))
        h = a if c is not None else a+b
        assert len(h)==r.m+1 and h.sum()==r.n and np.min(h)>=0
        if c is not None:
            assert (b==0).all() and (c<=h).all()
            ks = (int(b.sum()),int(c.sum()))
        else:
            ks = (r.n if FIX_CASES[r.case]>=.35 else int(a.sum()),)
        hit = int(h[np.arange(r.m+1)*20>=r.m*7].sum())
        assert (r.case,r.m,r.n,r.seed) not in histories
        histories[r.case,r.m,r.n,r.seed] = h,ks,hit
    memo = set()
    nc=0
    if (run/'sensitivity-anchor.csv.gz').exists():
        s = files(run,'sensitivity-anchor.csv.gz')
        s = s.merge(d.query('case=="strong" and m==20 and n==32000 and method=="count_lp"')[['seed','latent_k','hist_k']],on='seed',validate='one_to_one')
        assert len(s)==N_FIXED
        audit_invariants(s,'method')
        d = pd.concat([d,s],ignore_index=True)
    for r in d.itertuples(index=False):
        key = (r.case,r.m,r.n,r.seed)
        h,ks,k = histories[key]
        assert r.latent_k==ks[r.world if r.world>=0 else 0] and r.hist_k==k
        if r.method in ('directional','box'):
            for prefix, mat in zip(('in','out'),fraction_flags(r.m)[r.method]):
                assert [getattr(r,f'{prefix}{i}') for i in range(4)] == list(mat@h)
        if r.method.startswith('count_lp') and not r.failed and (key,r.method) not in memo:
            cert_replay(r,h)
            memo.add((key,r.method))
            nc+=1
    a = d.query('case=="equivalence" and method!="oracle"')
    match = a[a.world==0].merge(a[a.world==1],on=['seed','method'],suffixes=('_0','_1'),validate='one_to_one')
    assert (match.lo_0==match.lo_1).all() and (match.hi_0==match.hi_1).all()
    print(f'Fixed checks: {len(histories)} joint tallies, {len(d)} audit rows and {nc} distinct successful LP certificates replayed')


def geometry_checks():
    gen = np.random.default_rng(59987)
    # Hand check: a singleton at an included cutoff, wrong if strict membership.
    c = np.array([[.35,.65]])
    assert sum(c[0])==1 and c[0,0]>=.35
    p = gen.dirichlet([4,3,2,1],size=12)
    # Alternate both near (inside) and substantially displaced counts; compare
    # box decisions to LPs on the simplex, not to the region's shortcuts.
    obs = gen.multinomial(400,np.where((np.arange(len(p))%2==0)[:,None],p,p[:,::-1]))
    cl,cu = box_tables(400)
    for geom in ('tv','scaled_max','unscaled_max'):
        r = Region(p,.18,geom)
        inside,outside = r.boxes(obs,400)
        for i in range(len(p)):
            a = np.vstack((r.subs,-r.subs.astype(int)))
            b = np.r_[r.right[i],-r.left[i]]
            width=0.
            for e in np.eye(4):
                mn = linprog(e,A_ub=a,b_ub=b,A_eq=np.ones((1,4)),b_eq=[1.],method='highs-ds')
                mx = linprog(-e,A_ub=a,b_ub=b,A_eq=np.ones((1,4)),b_eq=[1.],method='highs-ds')
                assert mn.success and mx.success
                width += (-mx.fun-mn.fun)/4
            assert abs(width-r.width()[i])<1e-12
            j = 3
            bounds = list(zip(cl[j,obs[i]],cu[j,obs[i]]))
            hit = linprog(np.zeros(4),A_ub=a,b_ub=b,A_eq=np.ones((1,4)),b_eq=[1.],bounds=bounds)
            assert hit.status in (0,2) and outside[j,i]==(hit.status==2)
            feasible = True
            for constraint,rhs in zip(a,b):
                z = linprog(-constraint,A_eq=np.ones((1,4)),b_eq=[1.],bounds=bounds)
                assert z.success
                feasible &= -z.fun <= rhs+1e-11
            assert inside[j,i]==feasible
    # Distinguish feasible projected band width from raw coordinate width.
    r = Region(np.array([[.85,.05,.05,.05]]),.2,'unscaled_max')
    # Upper mass of each small coordinate can rise to .25, but the first
    # coordinate can fall only to .65 (both bounds achievable); first upper is 1.
    assert abs(r.width()[0]-(.35+3*.25)/4)<1e-12
    r = Region(p,1.,'tv')
    n = gen.multinomial(20,p)
    for inner,outer in (r.directional(n,20),r.boxes(n,20)):
        assert inner.all() and not outer.any()


def verify_binary(run):
    d = files(run,'fitted-binary-*.csv.gz')
    h = files(run,'references-binary-*.csv.gz')
    audit_invariants(d,'audit')
    methods = ('tv','inflated_tv','oracle_tv','scaled_max')
    keys = ['m_cal','method','m_audit','audit']
    assert set(d.groupby(keys).groups)==set(product((20,100,400),methods,(20,100,1600),('directional','box','histogram','oracle')))
    assert set(h.groupby(keys[:2]).groups)==set(product((20,100,400),methods))
    for _,v in d.groupby(keys):
        assert sorted(v.seed)==list(range(N_FITS))
    for _,v in h.groupby(['m_cal','method']):
        assert sorted(v.seed)==list(range(N_FITS))
    a = h[h.method=='tv'].merge(h[h.method=='scaled_max'],on=['seed','m_cal','group'],suffixes=('_a','_b'),validate='one_to_one')
    for v in ['q_mass','latent','width','cal_ties']+[f'proxy_{m}' for m in (20,100,400,1600)]:
        assert (a[v+'_a']==a[v+'_b']).all()
    p = F('.70')
    @lru_cache(maxsize=None)
    def inspect(m,rad):
        k = [j for j in range(m+1) if abs(F(j,m)-p)<=rad]
        assert k==list(range(min(k),max(k)+1))
        prox = .85*(binom.cdf(max(k),m,.7)-binom.cdf(min(k)-1,m,.7))
        prox+=.15*(binom.cdf(max(k),m,.3)-binom.cdf(min(k)-1,m,.3))
        return min(k),max(k),prox
    for seed in range(N_FITS):
        a,c = binary_items(2,seed,0,2000,CAL_DEPTHS)
        z,counts = binary_items(2,seed,1,2000,AUDIT_DEPTHS)
        for r in h[h.seed==seed].itertuples(index=False):
            m = r.m_cal
            if r.method=='oracle_tv':
                base = F(0) if a.sum()>=1801 else F('.4')
                nt = a.sum() if base==0 else (~a).sum()
            else:
                rank = 1851 if r.method=='inflated_tv' else 1801
                freq = np.bincount(c[m],minlength=m+1)
                bins = sorted([(abs(F(i,m)-p),int(f)) for i,f in enumerate(freq)])
                cum = 0
                for base,f in bins:
                    cum += f
                    if cum>=rank:
                        break
                nt = sum(f for k,f in bins if k==base)
            rad = min(1.,float(base)+sqrt(log(80)/(2*m))) if r.method=='inflated_tv' else base
            assert abs(float(rad)-r.q_mass)<2e-15 and r.cal_ties==nt
            assert (.85 if rad<F('.4') else 1.)==r.latent
            assert abs(float(min(1,p+rad)-max(0,p-rad))-r.width)<2e-15
            for m in (20,100,400,1600):
                lo,hi,prox = inspect(m,rad)
                assert abs(prox-getattr(r,f'proxy_{m}'))<2e-14
            for q in d[(d.seed==seed)&(d.m_cal==r.m_cal)&(d.method==r.method)&(d.audit=='oracle')].itertuples(index=False):
                lo,hi,_ = inspect(q.m_audit,rad)
                count = counts[q.m_audit]
                assert q.hist_k==((count>=lo)&(count<=hi)).sum()
                assert q.latent_k==(z.sum() if rad<F('.4') else len(z))
    print(f'Binary checks: replayed all {len(h)} threshold/reference rows, {len(d)} population audit outputs')


def verify_fitted(run):
    d = files(run,'fitted-smooth-*.csv.gz')
    r = files(run,'references-smooth-*.csv.gz')
    audit_invariants(d,'audit')
    groups = ('all','s0','s1','face','off_face')
    methods = ('tv','inflated_tv','oracle_tv','scaled_max','unscaled_max')
    keys = ['dgp','m_cal','method','group','m_audit','audit']
    designs = (('smooth',),(20,100,400),methods,groups)
    assert set(r.groupby(keys[:4]).groups)==set(product(*designs))
    assert set(d.groupby(keys).groups)==set(product(*designs,(20,100,1600),('directional','box','histogram','oracle')))
    for v in r.groupby(['dgp','m_cal','method','group']).seed:
        assert sorted(v[1])==list(range(N_FITS))
    for v in d.groupby(['dgp','m_cal','method','group','m_audit','audit']).seed:
        assert sorted(v[1])==list(range(N_FITS))
    s = r[r.dgp=='smooth']
    assert np.max(np.abs(s.ref_k/s.ref_n-s.latent))<1e-15
    assert np.max(np.abs(s[['full','tie','outside_far','outside_near','inside_near','inside_far']].sum(axis=1)-1))<1e-15
    for m in (20,100,400,1600):
        assert np.max(np.abs((s[f'up_{m}']-s[f'down_{m}'])/s.ref_n - (s[f'proxy_{m}']-s.latent)))<1e-14
    # Replay separated independent smooth data splits for four seeds and use TV
    # via every subset (not half L1), and alternate direct score calculations.
    def score(p,y,geom):
        t = y-p
        if geom in ('tv','oracle_tv','inflated_tv'):
            z = [t[:,[j for j in range(4) if (1<<j)&i]].sum(axis=1) for i in range(1,15)]
            return np.max(z,axis=0)
        scale = np.maximum(.1,np.sqrt(p-p*p)) if geom=='scaled_max' else 1.
        return np.max(np.abs(t)/scale,axis=1)
    for seed in (0,79,131,255):
        p,y,c,g = smooth_items(2,seed,2,65536,(20,100,400,1600))
        a,b,obs,ag = smooth_items(2,seed,1,2000,AUDIT_DEPTHS)
        pc,yc,cc,_ = smooth_items(2,seed,0,2000,CAL_DEPTHS)
        for x in s[s.seed==seed].itertuples(index=False):
            mask = g[x.group]
            h = score(p,y,x.method)<=x.q+2e-14
            assert mask.sum()==x.ref_n and h[mask].sum()==x.ref_k
            for m in c:
                h = (score(p,c[m]/m,x.method)<=x.q+2e-14)
                assert abs(h[mask].mean()-getattr(x,f'proxy_{m}'))<1e-15
            yc0 = yc if x.method=='oracle_tv' else cc[x.m_cal]/x.m_cal
            k = 1851 if x.method=='inflated_tv' else 1801
            assert x.cal_rank==k and abs(np.sort(score(pc,yc0,x.method))[k-1]-x.q_cal)<1e-14
            for q in d[(d.dgp=='smooth')&(d.seed==seed)&(d.m_cal==x.m_cal)&(d.method==x.method)&(d.group==x.group)&(d.audit=='oracle')].itertuples(index=False):
                a0 = ag[x.group]
                assert a0.sum()==q.n
                assert ((score(a,b,x.method)<=x.q+2e-14)&a0).sum()==q.latent_k
                assert ((score(a,obs[q.m_audit]/q.m_audit,x.method)<=x.q+2e-14)&a0).sum()==q.hist_k
    geometry_checks()
    print(f'Fitted checks: {len(r)} fit/stratum reference rows and {len(d)} audit rows; source-data replay and geometry checks passed')


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('run',type=Path)
    p.add_argument('--part',choices=['fixed','fitted','binary','smooth','all'],default='all')
    a = p.parse_args()
    if a.part in ('fixed','all'):
        verify_fixed(a.run)
    if a.part in ('fitted','binary','all'):
        verify_binary(a.run)
    if a.part in ('fitted','smooth','all'):
        verify_fitted(a.run)


if __name__=='__main__':
    main()
