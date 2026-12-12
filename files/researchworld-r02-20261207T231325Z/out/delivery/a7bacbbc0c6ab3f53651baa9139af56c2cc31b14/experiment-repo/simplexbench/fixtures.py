"""Independent comparator checks and analytic size oracles; never scientific runs."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import tempfile

import numpy as np
from scipy.linalg import helmert
from scipy.stats import binom

from . import design as dsg, methods, run
from .generate import hellinger, probe, responses, valid
from .metrics import invariants


def score_fixtures():
    rng = np.random.default_rng(3012026)
    x,y,_ = responses(rng,120,10,'NEAR',.20)
    g = methods.support_group(valid(y),10)
    fit = methods.fit_scores(x.p,y,x.h,g,2)
    x2,y2,_ = responses(rng,399,10,'NEAR',.20)
    g2 = methods.support_group(valid(y2),10)
    raw = fit.scores(x2.p,y2,x2.h)
    # Independent scalar oracles. Mahalanobis check uses direct solve of the
    # regularized form, not a second call to the production whitening path.
    basis = helmert(10).T
    errors=[]
    for h in (0,1):
        idx=x.h==h; even=np.flatnonzero(x2.h==h)
        a = np.array([basis.T @ (z-p) for z,p in zip(y[idx],x.p[idx])])
        r = a.T@a / len(a)
        rr = .9*r + np.eye(9)*(.1*np.trace(r)/9+1e-8)
        for i in even:
            dy = y2[i] - x2.p[i]
            t = basis.T @ dy
            errors.append(abs(raw['MX'][i] - np.sqrt(t @ np.linalg.solve(rr,t))))
            assert np.isclose(raw['L1'][i], .5*sum(abs(v) for v in dy), rtol=0,atol=1e-15)
            assert np.isclose(raw['H'][i], np.sqrt(1-np.sum(np.sqrt(y2[i]*x2.p[i]))), rtol=0,atol=1e-13)
    assert max(errors)<1e-12
    assert all(methods.rank(m)>m for m in range(9)) and all(methods.rank(m)<=m for m in range(9,5000))
    assert methods.cutoff(np.array([]),0)[0]['overflow']
    c0=methods.calibrate(fit,x2.p,y2,x2.h,g2,dsg.METHODS)
    mask=c0.members(raw,x2.h,g2)
    for h in (0,1):
        idx=x2.h==h
        rec,q=methods.cutoff(raw['H'][idx],h)
        if rec['overflow']:
            assert dsg.bit(mask[idx],'HX-X').all()
        else:
            assert np.array_equal(dsg.bit(mask[idx],'HX-X'),raw['H'][idx]<=q)
    # CDF tie cross-group: use rational arithmetic and actual inclusive cutoff.
    nn, sizes, a, b, gcopy = 30, (6,24), np.array([5,20]), np.array([25,25]), np.array([0,1])
    tie, den = methods.transform(nn,sizes,a,b,gcopy,20)
    assert tie[0]==tie[1] and Fraction(int(tie[0]),den)==Fraction(5,6)
    for q in tie:
        assert np.all(tie <= q)
    for w in (2,20):
        z = raw['HX']
        weights = tuple(map(len,fit.group))
        exact = lambda zz, gg: Fraction(int(np.sum(fit.group[gg]<=zz)),1) + w*Fraction(int(np.sum(fit.pool<=zz)),len(fit.pool))
        score = lambda zz,gg: exact(zz,gg)/(weights[gg]+w)
        qs0=sorted(score(zz,gg) for zz,gg in zip(z,g2))[methods.rank(len(z))-1]
        m='HX-F2' if w==2 else 'HX-F'
        rec0=c0.cutoffs[m][0]
        assert Fraction(rec0['q_num'],rec0['q_den'])==qs0
        xc,yc,_=responses(rng,700,10,'NEAR',.20)
        gc=methods.support_group(valid(yc),10)
        sc=fit.scores(xc.p,yc,xc.h)
        zz=np.r_[sc['HX'],fit.pool,z]  # Random scores AND all exact knots, incl. ties.
        gg=np.r_[gc,np.arange(len(fit.pool))%2,g2]
        got=c0.members({k:(zz if k=='HX' else np.zeros(len(zz))) for k in ('HX','L1','H','MX')},
                       np.zeros(len(zz),dtype=int),gg)
        want=np.array([score(s,t)<=qs0 for s,t in zip(zz,gg)])
        assert np.array_equal(want,dsg.bit(got,m))
    # Empty proper fit group: exact empirical pooled CDF, w cancels.
    a,b,den_g=np.zeros(31,dtype=int),np.arange(31),np.ones(31,dtype=int)
    for w in (2,20):
        num,den=methods.transform(30,(30,0),a,b,den_g,w)
        assert all(Fraction(int(n),den)==Fraction(int(v),30) for n,v in zip(num,b))
    return {'tie_fraction':'5/6','mahalanobis_max_error':max(errors),'empty_fit_uses_pool':True,
            'raw_cdf_knot_equivalence':True,'feature_scaling_cancels':True,'inclusive':True}


def geometry_fixtures():
    rng=np.random.default_rng(113111)
    draws=120_000
    rows=[]
    for d in (3,10):
        for k in range(1,d+1):
            yc = probe(rng,1,draws,k,d)[0]
            # TV from e0 is exactly 1-y0; independently evaluate with full L1.
            p=np.zeros(d); p[0]=1
            dist=.5*np.sum(np.abs(yc-p),axis=1)
            assert np.allclose(dist,1-yc[:,0],rtol=0,atol=1e-15)
            for r in (.25,.55,.85):
                exact = r**(d-1) if k==d else (k/d)*r**(k-1)
                hits=int(np.sum(dist<=r))
                # Simultaneous fixture check: exact binomial quantiles, conservative
                # 1e-6 per tail per fixture; exact expected zeros are not inferred.
                lo,hi=binom.ppf([1e-6,1-1e-6],draws,exact)
                assert lo <= hits <= hi
                rows.append(dict(d=d,k=k,r=r,hits=hits,n=draws,expected=exact))
    _,_,dia=responses(rng,5000,10,'OVERLAP',group=0)
    assert 0 < dia[0] < dia[1] and dia[2]<=1e-10 and dia[3]>0
    return {'tv_oracle':rows, 'arc_corrected':dia[0],'arc_draws':dia[1],
            'arc_max_error':dia[2],'arc_min_coord':dia[3]}


def recovery_fixture():
    with tempfile.TemporaryDirectory() as t:
        root=Path(t)
        c='D3-P03-N099-FAR'
        producer=run.code_fingerprint()
        meta,a=run.block('fixture',c,0)
        run.commit(root,meta,a,producer,'fixture')
        p=run.path_for(root,meta)
        assert run.same_committed(p,producer,'fixture','fixture',c,0)
        assert run.digest_arr(a)==run.digest_arr(run.load(p)[1])
        assert all(e==0 for _,_,e in invariants(meta,a))
        try:
            run.same_committed(p,'bad', 'fixture','fixture',c,0)
        except ValueError:
            stale=True
        p.with_suffix('.time.json').unlink()
        try:
            run.same_committed(p,producer,'fixture','fixture',c,0)
        except FileNotFoundError:
            missing=True
        a.pop('test-i_s')
        try:
            run.validate(meta,a)
        except KeyError:
            companion=True
        return dict(stale_rejected=stale,missing_time_rejected=missing,missing_test_rejected=companion)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args(); a.out.parent.mkdir(parents=True,exist_ok=True)
    results={'scores':score_fixtures(),'geometry':geometry_fixtures(),'recovery':recovery_fixture()}
    a.out.write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
    print(f'fidelity fixtures passed: {a.out}')


if __name__ == '__main__':
    main()
