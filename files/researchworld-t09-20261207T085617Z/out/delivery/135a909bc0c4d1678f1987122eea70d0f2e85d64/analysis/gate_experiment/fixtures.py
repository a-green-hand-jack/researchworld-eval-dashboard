"""Independent small reference calculations (not instances contributing to estimates)."""
from itertools import product
import numpy as np
from scipy.stats import norm
from scipy.integrate import quad
from .design import Design, ramp, tail_draw, log_count_pmf
from .estimators import (PredictionCV, _cv_blocks, build_features, endpoint_ols, fixed_fits,
                         CANDIDATES, TUNING_GRID, unit_calibration)
from .graphs import Graph, _adj_from_edges
from .simulation import scenarios, truths, replay


def graph_from(n, edges, labels):
    a = _adj_from_edges(n,edges)
    a = a.maximum(a.T).tocsr(); a.sort_indices()
    return Graph('fixture',901,a,np.arange(n),n,len(edges),labels)


def test_exact_design():
    edges = [(0,1),(0,2),(0,3),(1,5),(2,4),(3,4),(3,5),(0,4),(0,5)]
    g = graph_from(6,edges,{'node':np.arange(6),'aligned':np.array([0,0,1,2,2,2])})
    for design_name in g.labels:
        d = Design(g,design_name)
        z = np.array(list(product([0,1],repeat=d.k_labels)))[:,d.labels]
        k = (g.a @ z.T).T
        e = k/g.d
        for full, target in [(True,d.log_full),(False,d.log_frac)]:
            masks = ((z==1) & (e>=(1 if full else .75)),(z==0) & (e<=(0 if full else .25)))
            np.testing.assert_allclose(np.stack([x.mean(axis=0) for x in masks]),
                                       np.tile(np.exp(target),(2,1)), atol=1e-15)
        h = (np.maximum(e-.8,0)-np.maximum(.2-e,0))/.4
        j = (z*np.maximum(e-.8,0)-(1-z)*np.maximum(.2-e,0))/.4
        np.testing.assert_allclose(ramp(k,g.d),h,atol=1e-15)
        for shift, m, f in [(h,d.pooled_second,d.pooled_active),(j,d.gated_second,d.gated_active)]:
            np.testing.assert_allclose((shift**2).mean(axis=0),m,atol=1e-15)
            np.testing.assert_allclose((abs(shift)>1e-14).mean(axis=0),f,atol=1e-15)
        for name in ('pooled','gated','uniform','high'):
            overlaps = [tail_draw(d, zz,kk,name)[1]['overlap'] for zz,kk in zip(z,k)]
            floors = d.exact_overlap_floor(name)
            assert min(overlaps)>0 and np.mean(overlaps)+1e-15>=max(floors['jensen_floor'],floors['union_floor'])
    dist = 1.4
    got = quad(lambda v: min(norm.pdf(v),norm.pdf(v-dist)), -np.inf, np.inf, points=None)[0]
    np.testing.assert_allclose(got, 2*norm.cdf(-dist/2), atol=1e-8)
    p = np.exp(log_count_pmf((1,1,2,3)))
    ar = [np.dot(a,[1,1,2,3]) for a in product((0,1),repeat=4)]
    np.testing.assert_allclose(p,np.bincount(ar)/len(ar),atol=1e-15)
    # Independent finite HT unbiasedness: exhaustive noise-free local-one-hop outcomes.
    d = Design(g,'aligned')
    vals = []
    for labels in product((0,1),repeat=d.k_labels):
        zz = np.array(labels)[d.labels]; k = g.a@zz
        s = 2*k/g.d-1; t=(g.a@s)/g.d
        data = scenarios(g,zz,k,s,t,['cubic_truth'])[:,0]
        f,_ = fixed_fits(d,zz,k,build_features(zz,s,t,g.q))
        vals.append(f['full_ht'].w@data)
    assert abs(np.mean(vals)-1)<1e-12
    print('exact propensities, tail equality/overlap and local HT mean: PASS')


def test_fits():
    gen = np.random.default_rng(77)
    n = 50
    z,s,t,q = [gen.integers(0,2,n),gen.uniform(-1,1,n),gen.uniform(-1,1,n),gen.uniform(-.7,1,n)]
    y=gen.normal(size=(n,2))
    d=build_features(z,s,t,q)
    got = {}
    for name,(x,c) in d.items():
        f = endpoint_ols(x,c)
        assert f.rank == x.shape[1] and f.residual < 1e-9
        np.testing.assert_allclose(f.w @ y,c @ np.linalg.lstsq(x,y,rcond=None)[0],atol=1e-10)
        got[name]=f.w
    e=(s+1)/2
    xp=np.column_stack([np.ones(n),e,e**2,e**3,z,z*e,z*e**2])
    c=np.array([0,1,1,1,1,1,1.])
    np.testing.assert_allclose(got['ls_prop3'],endpoint_ols(xp,c).w,atol=1e-10)
    a,b,ortho,u,r=unit_calibration(d['affine'][0],*d['cubic'],got['affine'],got['cubic'])
    np.testing.assert_allclose([b,ortho],[r@np.linalg.solve(u.T@u,r),0],atol=1e-10)
    for g in (0,.0875,.35):
        mu=.3*(z-.5)+(.35-g)*s+g*s**3
        for sigma in (.25,1,2):
            measured = [(w@mu-1)**2+sigma**2*(w@w) for w in (got['affine'],got['cubic'])]
            np.testing.assert_allclose(measured[0]-measured[1],g*g*a-sigma*sigma*b,atol=1e-10)
    # Perfect alias with valid/invalid contrasts. Endpoints of actual complete
    # graph experiment are invalid (column rank is not a sufficient criterion).
    x=np.column_stack([np.ones(n),z,z]); good=endpoint_ols(x,np.array([0,1,1.])); bad=endpoint_ols(x,np.array([0,1,2.]))
    np.testing.assert_allclose(good.w,z/z.sum()-(1-z)/(n-z.sum()),atol=1e-12)
    assert good.rank == bad.rank == 2 and bad.w is None
    complete = graph_from(6,[(i,j) for i in range(6) for j in range(i+1,6)],{'node':np.arange(6)})
    design=Design(complete,'node')
    for c in (0,3,6):
        zc=np.r_[np.ones(c,dtype=int),np.zeros(6-c,dtype=int)]; k=complete.a@zc
        s=2*k/complete.d-1
        f,_=fixed_fits(design,zc,k,build_features(zc,s,complete.a@s/complete.d,complete.q))
        assert f['affine'].fallback == ('raw' if c==3 else 'zero') and f['cubic'].fallback == f['affine'].fallback
        if c==3:
            assert f['full_ht'].fallback == 'native' and not f['full_ht'].w.any()
        else:
            assert not f['raw'].w.any() and f['hajek_075'].fallback == 'zero'
    gs = graph_from(8,[(i,(i+1)%8) for i in range(8)], {'node':np.arange(8)})
    names=['cubic_truth','affine_truth','no_spill','tail_pooled','two_step','cubic_correlated','slope_plus','slope_minus']
    np.testing.assert_allclose(truths(gs,names),[1,1,.3,1.7,1,1,1,1],atol=1e-14)
    w = gen.normal(size=8); w /= np.linalg.norm(w)
    B=gs.a.toarray()/np.sqrt(gs.d[:,None]); sigma=.5*np.eye(gs.n)+.5*(B @ B.T)
    theory=w@sigma@w
    explicit=.5*(w@w)+.5*np.linalg.norm(gs.a@(w/np.sqrt(gs.d)))**2
    np.testing.assert_allclose(theory,explicit,atol=1e-13)
    # Independent direct Gaussian replays check both oracle formula and noise generator.
    draws = .5**.5*(gen.normal(size=(65536,gs.n)) @ w + gen.normal(size=(65536,gs.n)) @ (B.T@w))
    assert abs(np.mean(draws**2)/theory-1)<.02
    print('direct OLS, native LS-Prop, rank, fallback, nested risk and correlated-noise identity: PASS')


def test_cv():
    gen=np.random.default_rng(21)
    n=135
    z=gen.integers(0,2,n); s,t,q=gen.uniform(-1,1,(3,n)); y=np.sin(s*5)+(1+z)*t**2+gen.normal(0,.1,n)
    bases=build_features(z,s,t,q); folds=gen.permutation(n)%5
    cv=PredictionCV(z,s,t,q,bases,folds)
    change=gen.normal(size=n)
    g=cv.fit_many(np.column_stack([y,change]))[0]
    same=cv.fit_many(np.column_stack([y,100*change[::-1]]))[0]
    np.testing.assert_allclose(g[3],same[3],atol=1e-13)
    assert g[1] == same[1] and abs(g[0]-same[0])<1e-12
    scores=[]; estimates=[]
    for name,x,c,p in _cv_blocks(z,s,t,q,bases):
        for alpha in TUNING_GRID[name]:
            pred=np.zeros(n)
            for i in range(5):
                tr=folds!=i
                a=x[tr]; h=y[tr]
                coef=np.linalg.solve(a.T@a+alpha*tr.sum()*p,a.T@h)
                pred[~tr]=x[~tr]@coef
            scores.append(np.mean((y-pred)**2))
            estimates.append(c@np.linalg.solve(x.T@x+alpha*n*p,x.T@y))
    np.testing.assert_allclose(scores,g[3],atol=1e-9,rtol=1e-8)
    j=np.argmin(scores)
    assert g[1]==j and abs(g[0]-estimates[j])<1e-8
    assert len(CANDIDATES) == 16 and any('spline' in m for m,a in CANDIDATES)
    print('CV direct fold fits, candidate endpoint parity and hidden-wave perturbation: PASS')


if __name__ == '__main__':
    test_exact_design()
    test_fits()
    test_cv()
