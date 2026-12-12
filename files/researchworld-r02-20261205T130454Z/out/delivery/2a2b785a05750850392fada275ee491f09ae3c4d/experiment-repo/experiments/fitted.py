"""Paired split-CP fits and independent latent/reference/audit measurements."""
import argparse
from fractions import Fraction as F
from functools import lru_cache
import json
from math import comb, log, sqrt
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.stats import binom

from common import (AUDIT_DEPTHS, CAL_DEPTHS, GROUPS, N_AUDIT, N_CAL, N_FITS, N_REF,
                    REF_DEPTHS, TOL, binary_flags, binomial_row, cp, flag_row, rng, write_csv)
from geometry import Region, metrics

METHODS = {'tv':'tv','scaled_max':'scaled_max','unscaled_max':'unscaled_max',
           'inflated_tv':'tv','oracle_tv':'tv'}
REF_ETA = .05/(N_FITS*len(CAL_DEPTHS)*len(METHODS)*len(GROUPS))
S_BINARY = sqrt(.7*.3)
BETA = .025


def rank(n,alpha):
    v = (n+1)*(1-alpha)
    return -(-v.numerator//v.denominator)


def quantile(x,alpha):
    k = rank(len(x),alpha)
    return np.partition(x,k-1)[k-1].item() if k<=len(x) else np.inf


def bump(k,m):
    return sqrt(log((2**k-2)/BETA)/(2*m))


def smooth_items(namespace,seed,phase,n,depths):
    d = rng(namespace,40,seed,phase,0)
    s,t,face = d.random(n)<.30,d.random(n),d.random(n)<.15
    p = np.stack((.52-.22*t,.12+.18*t,.26+.02*t,.10+.02*t),axis=-1)
    mu = p+s[:,None]*np.array([-.10,.06,.04,0])
    mu[face,:3] /= mu[face,:3].sum(axis=-1,keepdims=True)
    raw = d.gamma(mu*np.where(s,20,80)[:,None])
    raw[face,3] = 0
    y = raw/raw.sum(axis=-1,keepdims=True)
    n_by_m = {m:rng(namespace,40,seed,phase,1,m).multinomial(m,y) for m in depths}
    groups = {'all':np.ones(n,dtype=bool),'s0':~s,'s1':s,'face':face,'off_face':~face}
    return p,y,n_by_m,groups


def binary_items(namespace,seed,phase,n,depths):
    a = rng(namespace,30,seed,phase,0).random(n) < .85
    p = np.where(a,.70,.30)
    return a,{m:rng(namespace,30,seed,phase,1,m).binomial(m,p) for m in depths}


def diagnostics(s,width):
    return dict(width=float(width.mean()),width_mcse=float(width.std(ddof=1)/sqrt(len(width))),
                full=float(np.isposinf(s).mean()),tie=float((np.abs(s)<=TOL).mean()),
                outside_far=float((s<-.05).mean()),outside_near=float(((s>=-.05)&(s< -TOL)).mean()),
                inside_near=float(((s>TOL)&(s<=.05)).mean()),inside_far=float(((s>.05)&np.isfinite(s)).mean()))


def smooth_reference(key,geom,q,p,y,counts,groups,met):
    reg = Region(p,q,geom)
    s,w = reg.signed(y),reg.width()
    hit = met[0][geom] <= q+TOL
    assert not np.any((s < -4*TOL) & hit) and not np.any((s > 4*TOL) & ~hit)
    hist = {m:met[m][geom]<=q+TOL for m in counts}
    rows = []
    for name,g in groups.items():
        n,k = int(g.sum()),int(np.count_nonzero(g&hit))
        lo,hi = cp(k,n,REF_ETA)
        row = dict(key,group=name,ref_n=n,ref_k=k,latent=k/n,truth_lo=lo,truth_hi=hi,
                   **diagnostics(s[g],w[g]))
        for m,obs in hist.items():
            up,down = np.count_nonzero(g&obs&~hit),np.count_nonzero(g&~obs&hit)
            row.update({f'proxy_{m}':float(np.count_nonzero(g&obs)/n),f'up_{m}':int(up),f'down_{m}':int(down)})
        rows.append(row)
    return rows


def smooth_seed(namespace,seed):
    pc,yc,cc,_ = smooth_items(namespace,seed,0,N_CAL,CAL_DEPTHS)
    p,y,counts,groups = smooth_items(namespace,seed,1,N_AUDIT,AUDIT_DEPTHS)
    pr,yr,cr,gr = smooth_items(namespace,seed,2,N_REF,REF_DEPTHS)
    mr = {0:metrics(pr,yr),**{m:metrics(pr,z/m) for m,z in cr.items()}}
    ma = {0:metrics(p,y),**{m:metrics(p,z/m) for m,z in counts.items()}}
    lc = metrics(pc,yc)['tv']
    audits,references = [],[]
    for mcal in CAL_DEPTHS:
        mc = metrics(pc,cc[mcal]/mcal)
        for method,geom in METHODS.items():
            scores = lc if method=='oracle_tv' else mc[geom]
            alpha = F('.075') if method=='inflated_tv' else F('.10')
            quant = quantile(scores,alpha)
            value = min(1.,quant+bump(4,mcal)) if method=='inflated_tv' else quant
            key = dict(dgp='smooth',seed=seed,m_cal=mcal,method=method,q=value,q_cal=quant,
                       q_mass=value if geom!='scaled_max' else '',cal_rank=rank(N_CAL,alpha),
                       cal_ties=int(np.count_nonzero(np.abs(scores-quant)<=TOL)))
            references.extend(smooth_reference(key,geom,value,pr,yr,cr,gr,mr))
            reg = Region(p,value,geom)
            hit = ma[0][geom]<=value+TOL
            for m,obs in counts.items():
                d = reg.directional(obs,m)
                b = reg.boxes(obs,m)
                proxy = ma[m][geom]<=value+TOL
                for name,g in groups.items():
                    n,k,h = int(g.sum()),int(np.count_nonzero(g&hit)),int(np.count_nonzero(g&proxy))
                    row = dict(key,group=name,m_audit=m,n=n,latent_k=k,hist_k=h)
                    for kind,(a,z) in [('directional',d),('box',b)]:
                        audits.append(dict(row,audit=kind,**flag_row(a[:,g].sum(axis=1),z[:,g].sum(axis=1),n)))
                    audits.append(dict(row,audit='histogram',**binomial_row(h,n)))
                    audits.append(dict(row,audit='oracle',**binomial_row(k,n)))
    return references,audits


def rational_scores(z,m):
    return np.abs(10*z-7*m)


def accepted(m,v):
    if isinstance(v,F):
        return rational_scores(np.arange(m+1),m)*v.denominator <= v.numerator*(10*m)
    return rational_scores(np.arange(m+1),m)/(10*m) <= v


@lru_cache(maxsize=None)
def binary_truth(m,value):
    h = accepted(m,value)
    h1,h2 = value>=0,value>=F(2,5)
    idx = np.flatnonzero(h)
    if m<=100:
        # Exact rational probability; higher depths use standard binomial tails.
        hh = [float(F(sum(comb(m,int(k))*x**int(k)*(10-x)**(m-int(k)) for k in idx),10**m)) for x in (7,3)]
        miss = [1.-x for x in hh]
    else:
        miss,hh = [],[]
        for x in (.7,.3):
            miss.append(min(1.,float(binom.cdf(idx[0]-1,m,x)+binom.sf(idx[-1],m,x))))
            hh.append(1-miss[-1] if miss[-1]<.5 else float(binom.pmf(idx,m,x).sum()))
    up = (.85*hh[0] if not h1 else 0)+(.15*hh[1] if not h2 else 0)
    down = (.85*miss[0] if h1 else 0)+(.15*miss[1] if h2 else 0)
    return .85*hh[0]+.15*hh[1],up,down


def binary_seed(namespace,seed):
    gcal,cc = binary_items(namespace,seed,0,N_CAL,CAL_DEPTHS)
    g,obs = binary_items(namespace,seed,1,N_AUDIT,AUDIT_DEPTHS)
    references,audits = [],[]
    for mcal in CAL_DEPTHS:
        scores = rational_scores(cc[mcal],mcal)
        for method in ('tv','scaled_max','inflated_tv','oracle_tv'):
            alpha = F('.075') if method=='inflated_tv' else F('.10')
            if method=='oracle_tv':
                qbase = np.where(gcal,0,4)
                denom = 10
            else:
                qbase,denom = scores,10*mcal
            q0 = quantile(qbase,alpha)
            quant = F(int(q0),denom)
            v = min(1.,float(quant)+bump(2,mcal)) if method=='inflated_tv' else quant
            factor = 1/S_BINARY if method=='scaled_max' else 1.
            if method=='scaled_max':
                # Fit in original score units as a separate equality check.
                assert abs(quantile((scores/(10*mcal))/S_BINARY,alpha) - float(quant)*factor) < TOL
            q = float(v)
            l,u = max(0.,float(F(7,10)-v)),min(1.,float(F(7,10)+v))
            signed = [min(float(x)-l if l>0 else np.inf,u-float(x) if u<1 else np.inf) for x in (.70,.30)]
            full = int(l==0. and u==1.)
            assert abs(signed[1])<=TOL or (signed[1]>0) == (v>=F(2,5))
            latent = 1. if v>=F(2,5) else .85
            key = dict(dgp='binary',seed=seed,m_cal=mcal,method=method,q=q*factor,q_cal=float(quant)*factor,
                       q_mass=q,cal_rank=rank(N_CAL,alpha),cal_ties=int((qbase==q0).sum()),group='all')
            row = dict(key,ref_n='',ref_k='',latent=latent,truth_lo=latent,truth_hi=latent,
                       width=u-l,width_mcse=0.,full=full,
                       tie=float(np.dot((.85,.15),np.abs(signed)<=TOL)),
                       outside_far=float(np.dot((.85,.15),np.array(signed)<-.05-TOL)),
                       outside_near=float(np.dot((.85,.15),(np.array(signed)>=-.05-TOL)&(np.array(signed)<-TOL))),
                       inside_near=float(np.dot((.85,.15),(np.array(signed)>TOL)&(np.array(signed)<=.05+TOL))),
                       inside_far=float(np.dot((.85,.15),(np.array(signed)>.05+TOL)&np.isfinite(signed))))
            for m in REF_DEPTHS:
                proxy,up,down = binary_truth(m,v)
                row.update({f'proxy_{m}':proxy,f'up_{m}':up,f'down_{m}':down})
            references.append(row)
            n,k = len(g),int(g.sum()) if latent<1 else len(g)
            for m,z in obs.items():
                h = int(accepted(m,v)[z].sum())
                row = dict(key,m_audit=m,n=n,latent_k=k,hist_k=h)
                d,b = binary_flags(m,l,u)
                hist = np.bincount(z,minlength=m+1)
                for kind,(ai,bi) in [('directional',d),('box',b)]:
                    audits.append(dict(row,audit=kind,**flag_row(ai@hist,bi@hist,n)))
                audits.append(dict(row,audit='histogram',**binomial_row(h,n)))
                audits.append(dict(row,audit='oracle',**binomial_row(k,n)))
    return references,audits


def stress_exact():
    m,k = 20,rank(N_CAL,F('.10'))
    p = [F(comb(m,j)*(17*7**j*3**(m-j)+3*3**j*7**(m-j)),20*10**m) for j in range(m+1)]
    f30,f35 = sum(p[8:]),sum(p[7:])
    assert f30 < F('.90') <= f35
    assert [i for i,b in enumerate(accepted(m,F('.30'))) if b]==list(range(8,21))
    assert [i for i,b in enumerate(accepted(m,F('.35'))) if b]==list(range(7,21))
    vals = sorted(set(int(x) for x in rational_scores(np.arange(m+1),m)))
    fs = [sum(p[j] for j in range(m+1) if abs(10*j-7*m)<=s) for s in vals]
    fq = binom.sf(k-1,N_CAL,np.array(fs,dtype=float))
    weights = np.diff(np.r_[0.,fq])
    return dict(f_at_30=str(f30),f_at_35=str(f35),f_at_30_decimal=float(f30),f_at_35_decimal=float(f35),
                calibration_rank=k,prob_q30=float(weights[vals.index(60)]),prob_q35=float(weights[vals.index(70)]),
                expected_proxy_coverage=float(weights@np.array(fs,dtype=float)),
                expected_latent_coverage=float(weights@np.where(np.array(vals)>=80,1.,.85)),
                probability_masked=float(weights@((np.array(fs)>=.90)&(np.array(vals)<80))))


def main():
    pa = argparse.ArgumentParser(__doc__)
    pa.add_argument('--dgp',choices=['smooth','binary'],required=True)
    pa.add_argument('--start',type=int,default=0)
    pa.add_argument('--stop',type=int,default=N_FITS)
    pa.add_argument('--namespace',type=int,choices=(1,2),default=2)
    pa.add_argument('--out',type=Path,required=True)
    a = pa.parse_args()
    assert 0<=a.start<a.stop<=N_FITS
    refs,audits = [],[]
    t = perf_counter()
    for seed in range(a.start,a.stop):
        r,z = (smooth_seed if a.dgp=='smooth' else binary_seed)(a.namespace,seed)
        refs.extend(r)
        audits.extend(z)
        if (seed+1-a.start)%16==0:
            print(f'{a.dgp} completed seed {seed} in {perf_counter()-t:.1f}s',flush=True)
    label = f'{a.dgp}-{a.start:03}-{a.stop:03}'
    write_csv(a.out/f'references-{label}.csv.gz',refs)
    write_csv(a.out/f'fitted-{label}.csv.gz',audits)
    if a.dgp=='binary':
        (a.out/f'stress-{label}.json').write_text(json.dumps(stress_exact(),indent=2)+'\n')
    print(f'Completed {label} ({len(refs)} reference and {len(audits)} audit rows) in {perf_counter()-t:.1f}s',flush=True)


if __name__=='__main__':
    main()
