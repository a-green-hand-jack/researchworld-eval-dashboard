"""Exact radial controls and independent numerical/sampling checks (C1, C3)."""
import argparse
import math
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.stats import beta, binom, kstest, qmc, t as student
from .common import cutoff, rank, rng, jsonl, write_json

SIMPLEX_AREA = np.sqrt(3)/2
INRADIUS = 1/np.sqrt(6)
TARGET = .90
SHIFTS = (0., .025, .05, .10, .20)
DESIGNS = {'hetero': ([.11, .20], [0, 1]), 'equal': ([.20, .20], [0, 1]),
           'nested': ([.11, .14, .17, .20], [0, 0, 1, 1])}


def shifted_mass(u, delta, *, tol=2e-12, angle=False):
    """Integrate true mass of a disk with squared relative radius u and relative shift."""
    if u <= 0:
        return 0.
    if delta == 0:
        return 1-(1-min(1.,u))**2
    rad = math.sqrt(u)
    if rad+delta <= 1 and not angle:
        return 2*u*(1-delta**2)-u**2
    if rad >= 1+delta:
        return 1.
    lo, hi = min(1.,(rad-delta)**2), min(1.,(rad+delta)**2)
    base = 1-(1-lo)**2 if rad > delta else 0.
    def integrand(w):
        c = (w+delta**2-u)/(2*delta*math.sqrt(w))
        return 2*(1-w)*math.acos(min(1.,max(-1.,c)))/math.pi
    return base+(quad(integrand,lo,hi,epsabs=tol,epsrel=tol,limit=200)[0] if hi > lo else 0.)


def absolute_radii(v, weights, groups, delta, obligation, *, tol=2e-12, angle=False):
    u = np.zeros_like(v)
    for ix in ([np.ones(len(v),dtype=bool)] if obligation == 'marginal' else [groups==g for g in np.unique(groups)]):
        vv, p = v[ix], weights[ix]/weights[ix].sum()
        def cov(threshold):
            return p @ [shifted_mass(a,delta,tol=tol,angle=angle) for a in np.maximum(0.,1-threshold*vv/2)]
        if cov(0.) < TARGET:
            raise ValueError('Target lies in saturation jump')
        cut = brentq(lambda t: cov(t)-TARGET, 0., 2/min(vv), xtol=tol)
        assert cut > 0
        u[ix] = np.maximum(0., 1-cut*vv/2)
    return u


def fixture():
    rows = []
    for design,(rad,g) in DESIGNS.items():
        r, g = np.array(rad), np.array(g)
        v = np.pi*r*r/SIMPLEX_AREA
        weights = np.ones(len(v))/len(v)
        for delta in SHIFTS if design != 'nested' else (0., .10):
            assert np.max(r)*(1+delta) < INRADIUS
            for check in (False,True):
                tol = 2e-13 if check else 2e-11
                oracle_p = absolute_radii(v,weights,g,0.,'marginal',tol=tol)
                oracle_g = absolute_radii(v,weights,g,0.,'group',tol=tol)
                if shifted_mass(1,delta,tol=tol,angle=check) < TARGET:
                    raise ValueError('Target lies in saturation jump')
                norm = brentq(lambda u: shifted_mass(u,delta,tol=tol,angle=check)-TARGET,0.,1.,xtol=tol)
                for obligation in ('marginal','group'):
                    raw = absolute_radii(v,weights,g,delta,obligation,tol=tol,angle=check)
                    for score,d,u in [('shifted_raw',delta,raw),('shifted_normalized',delta,np.repeat(norm,len(v))),
                                      ('true_content',0.,np.repeat(1-np.sqrt(1-TARGET),len(v))),
                                      ('true_pooled',0.,oracle_p),('true_group',0.,oracle_g)]:
                        coverage = np.array([shifted_mass(a,d,tol=tol,angle=check) for a in u])
                        h = 1-np.sqrt(1-coverage)
                        row = dict(design=design,delta=delta,check=check,obligation=obligation,score=score,
                                   score_delta=d,squared_relative_radius=u.tolist(),radius=r.tolist(),group=g.tolist(),
                                   context_coverage=coverage.tolist(),context_volume=(v*u).tolist(),
                                   coverage=weights@coverage,volume=weights@(v*u),
                                   group_coverage=[float(coverage[g==j].mean()) for j in (0,1)],
                                   group_volume=[float((v*u)[g==j].mean()) for j in (0,1)],
                                   group_price=weights@(v*(oracle_g-oracle_p)))
                        if max(abs(np.array(row['group_coverage'])-TARGET)) < 1e-9:
                            row.update(within_group_price=weights@(v*(h-oracle_g)),shape_price=weights@(v*(u-h)))
                        rows.append(row)
    return rows


def sqdisp(unit, delta):
    return np.sum(unit**2,axis=-1)-2*delta*unit[...,0]+delta**2


def radial_draw(uniforms):
    r = np.sqrt(-np.expm1(.5*np.log1p(-uniforms[...,0])))
    angle = 2*np.pi*uniforms[...,1]
    return np.stack((r*np.cos(angle),r*np.sin(angle)),axis=-1)


def checks(rows, blocks=16, power=18):
    """Independent Owen-scrambled Sobol blocks for outcome and uniform volume integrals.
    Area is counted on the affine simplex, not using the radial outcomes."""
    chosen = [r for r in rows if not r['check']]
    allrows = []
    for b in range(blocks):
        uv = qmc.Sobol(d=2,scramble=True, seed=rng(31,1,b)).random_base2(power)
        uo = qmc.Sobol(d=2,scramble=True, seed=rng(31,2,b)).random_base2(power)
        root = np.sqrt(uv[:,0]); y = np.array([1-root, root*uv[:,1],root*(1-uv[:,1])]).T-1/3
        plane = y @ np.array([[1/np.sqrt(2),1/np.sqrt(6)],[-1/np.sqrt(2),1/np.sqrt(6)],[0,-2/np.sqrt(6)]])
        truth = radial_draw(uo)
        volume, coverage = {}, {}
        for row in chosen:
            d = row['score_delta']
            if d not in coverage:
                coverage[d] = sqdisp(truth,d)
            cv = []; sz = []
            for r,u in zip(row['radius'],row['squared_relative_radius']):
                if (r,d) not in volume:
                    volume[r,d] = sqdisp(plane/r,d)
                sz.append(float(np.mean(volume[r,d] <= u if u > 0 else False)))
                cv.append(float(np.mean(coverage[d] <= u if u > 0 else False)))
            allrows.append({k:row[k] for k in ('design','delta','obligation','score')} |
                           dict(block=b, power=power, context_coverage=cv,context_volume=sz,
                                volume=float(np.mean(sz)),coverage=float(np.mean(cv))))
    return allrows


def finite_fixture(n=1000, reps=512):
    """Random iid calibration and independent fixed-stratum outcomes, exact disk sizes.
    All scores and shifts paired on draws; actual finite split, not target-matched."""
    nums = 4096
    for di,(design,(rad,gg)) in enumerate(DESIGNS.items()):
        r = np.array(rad); gr = np.array(gg); v = np.pi*r*r/SIMPLEX_AREA
        for rep in range(reps):
            cal_ctx = rng(32,di,rep,0).integers(len(r),size=n)
            cal = radial_draw(rng(32,di,rep,1).random((n,2)))
            test = radial_draw(rng(32,di,rep,2).random((len(r),nums,2)))
            for delta in SHIFTS if design != 'nested' else (0.,.10):
                for sc,d in [('shifted_raw',delta),('shifted_normalized',delta),('true_content',0.)]:
                    s = sqdisp(cal,d)
                    if sc == 'shifted_raw':
                        # -density orders identically to negative log density including zero-density ties.
                        s = -2/v[cal_ctx]*np.maximum(0.,1-s)
                    else:
                        s = np.minimum(1.,s)
                    for pol in ('pooled','group'):
                        cv = []; sz = []; fb = []; sat = []; rad_sq = []; hits = []
                        for j in range(len(r)):
                            mask = gr[cal_ctx]==gr[j] if pol == 'group' else np.ones(n,dtype=bool)
                            q,f = cutoff(s[mask],90)
                            saturated = bool(not f and q >= (0. if sc=='shifted_raw' else 1.))
                            if f or saturated:
                                u,c,z,h = None,1.,1.,nums
                            else:
                                u = float(max(0.,1+q*v[j]/2) if sc=='shifted_raw' else q)
                                c,z = shifted_mass(u,d),u*v[j]
                                h = int(np.count_nonzero(sqdisp(test[j],d) <= u))
                            cv.append(c); sz.append(z); fb.append(f); sat.append(saturated); rad_sq.append(u); hits.append(h)
                        yield dict(design=design,delta=delta,n=n,rep=rep,score=sc,policy=pol,
                                   context_coverage=cv, context_volume=sz, context_hits=hits, test_per_context=nums,
                                   rank_fallback=fb,saturation=sat,squared_relative_radius=rad_sq,
                                   n_cal_context=np.bincount(cal_ctx,minlength=len(r)).tolist(),volume=float(np.mean(sz)))


def rank_check(reps=32768, ntest=4096):
    """Explicit grouped raw-score order statistics, iid binomial counts at p=.05.
    Test fractions generated from independent response-score PIT (inverse equivalent)."""
    for ns,n in enumerate((200,1000)):
        for ds,delta in enumerate((0.,.20,.40)):
            p = shifted_mass(1.,delta)
            for rep in range(reps):
                m = int(rng(33,ns,rep,0).binomial(n,.05))
                k = rank(m,90)
                if k>m:
                    c = 1.; f = True; saturated = False; q = None
                elif delta==0:
                    # A continuous probability-content score evaluates the PIT exactly.
                    q,_ = cutoff(rng(33,ns,rep,1).random(m),90)
                    c = float(q); f = False; saturated = False
                else:
                    unit = radial_draw(rng(33,ns,rep,2).random((m,2)))
                    q,_ = cutoff(np.minimum(1.,sqdisp(unit,delta)),90)
                    f = False; saturated = bool(q>=1.)
                    c = 1. if saturated else shifted_mass(q,delta)
                # Same iid test uniforms across shifts; binomial is the marginal law.
                h = np.count_nonzero(rng(33,ns,rep,3).random(ntest)<=c)
                pit = float(beta.cdf(c,k,m+1-k)) if delta==0 and not f else None
                yield dict(n=n,rep=rep,delta=delta,count=m,rank=k,rank_fallback=f,saturated=saturated,
                           realized=c,threshold=q,test_hits=int(h),test_n=ntest,pit=pit,p_positive=p)


def summarize_checks(pop, checks, ranks):
    keyed = {(r['design'],r['delta'],r['obligation'],r['score'],r['check']):r for r in pop}
    maxcheck = max(abs(r['volume']-keyed[(r['design'],r['delta'],r['obligation'],r['score'],True)]['volume'])
                   for r in pop if not r['check'])
    gaps = []
    for design,delta in sorted({(r['design'],r['delta']) for r in checks}):
        for ob in ('marginal','group'):
            a = [r for r in checks if (r['design'],r['delta'],r['obligation'],r['score'])==(design,delta,ob,'shifted_raw')]
            b = [r for r in checks if (r['design'],r['delta'],r['obligation'],r['score'])==(design,delta,ob,'true_content')]
            d = np.array([x['volume']-y['volume'] for x,y in zip(a,b)])
            cv = np.array([x['context_coverage'] for x in a]); ess=len(d)
            c = student.ppf(.975,ess-1)/np.sqrt(ess)
            tr = keyed[design,delta,ob,'shifted_raw',False]
            gaps.append(dict(design=design,delta=delta,obligation=ob,exact_gap=tr['volume']-keyed[design,delta,ob,'true_content',False]['volume'],
                             block_gap=d.mean(),block_gap_halfwidth=c*d.std(ddof=1),n_blocks=ess,
                             true_raw_context_coverage=tr['context_coverage'],block_raw_context_coverage=cv.mean(axis=0).tolist(),
                             block_raw_context_coverage_halfwidth=(c*cv.std(ddof=1,axis=0)).tolist()))
    rank_stats = []
    for n,delta in sorted({(a['n'],a['delta']) for a in ranks}):
        rr = [a for a in ranks if a['n']==n and a['delta']==delta]
        count = np.arange(n+1); prob = binom.pmf(count,n,.05); k = np.array([rank(i,90) for i in count]); f=k>count
        theo_sat = float(prob[~f]@binom.cdf(k[~f]-1,count[~f],rr[0]['p_positive']))
        beta_mean = np.where(f,1.,k/(count+1)); beta_var = np.where(f,0.,k*(count+1-k)/((count+1.)**2*(count+2)))
        obs = np.array([a['realized'] for a in rr]); ts = np.array([a['test_hits']/a['test_n'] for a in rr])
        pit = [a['pit'] for a in rr if a['pit'] is not None]
        sat = np.mean([a['saturated'] for a in rr]); fallback = np.mean([a['rank_fallback'] for a in rr])
        row=dict(n=n,delta=delta,reps=len(rr),theory_fallback=prob[f].sum(),obs_fallback=fallback,
                 theory_saturation=theo_sat,obs_saturation=sat,obs_mean=obs.mean(),obs_sd=obs.std(ddof=1),
                 obs_q05_q50_q95=np.quantile(obs,[.05,.5,.95]).tolist(),test_sd=ts.std(ddof=1),test_mean=ts.mean())
        if pit:
            ks = kstest(pit,'uniform')
            row.update(theory_mean=prob@beta_mean,theory_sd=np.sqrt(prob@(beta_var+beta_mean**2)-(prob@beta_mean)**2),
                       ks_stat=ks.statistic,ks_p=ks.pvalue,n_pit=len(pit))
        rank_stats.append(row)
    return dict(max_abs_volume_quadrature_difference=maxcheck,gaps=gaps,rank=rank_stats)


def main():
    p = argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True)
    p.add_argument('--reps',type=int,default=32768); p.add_argument('--blocks',type=int,default=16)
    p.add_argument('--power',type=int,default=18); p.add_argument('--finite-reps',type=int,default=512)
    a = p.parse_args(); start=perf_counter()
    rows = fixture(); jsonl(a.out/'population.jsonl',rows)
    b = checks(rows,a.blocks,a.power); jsonl(a.out/'qmc_blocks.jsonl',b)
    jsonl(a.out/'finite.jsonl',finite_fixture(reps=a.finite_reps))
    r = list(rank_check(a.reps)); jsonl(a.out/'rank.jsonl',r)
    write_json(a.out/'summary.json',summarize_checks(rows,b,r))
    print(f'radial complete in {perf_counter()-start:.1f}s',flush=True)


if __name__ == '__main__':
    main()
