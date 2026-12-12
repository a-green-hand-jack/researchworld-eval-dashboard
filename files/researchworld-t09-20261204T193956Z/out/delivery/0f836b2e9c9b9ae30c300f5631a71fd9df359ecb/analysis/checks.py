"""Independent formula, rank, design-law and implementation assertions (small CPU tests)."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import fcntl
import json

import networkx as nx
import numpy as np
from numpy.testing import assert_allclose
from scipy.integrate import quad
from sklearn.ensemble import GradientBoostingRegressor

from diagnostics import exact_rate_difference, outside_two_step_mass
from graphs import BOARDS, Design, csr
from run import run
from estimators import (arm_geometry,audit,boost_design,boosted,design_weights,exposure_fit,
                        noiseless,ols_affine,ols_quadratic,slope_interaction)


def check_geometry():
    rng=np.random.default_rng(783017)
    max_error=max_num=0.
    for i in range(100):
        q = rng.beta(.7,2.1,rng.integers(3,40))
        if i%7==0: q[:2]=1.
        arm=arm_geometry(q)
        y=rng.normal(size=len(q))
        X=np.c_[np.ones(len(q)),q]
        independent=np.array([1.,1.]) @ np.linalg.lstsq(X,np.eye(len(q)),rcond=None)[0]
        assert_allclose(arm.weights,independent,atol=1e-12)
        max_error=max(max_error,max(abs(arm.weights-independent)))
        w=arm.weights
        def K(t): return (1-t)-w@np.maximum(q-t,0)
        assert min(K(t) for t in np.r_[q,np.linspace(0.,1,100)])>=-1e-12
        # Independent piecewise quadrature of kernel; exp(x) is nonquadratic.
        integ=quad(lambda t: K(t)*np.exp(t),0.,1.,points=np.unique(q))[0]
        assert_allclose(np.e-w@np.exp(q),integ,atol=2e-12)
        max_num=max(max_num,abs(np.e-w@np.exp(q)-integ))
        assert_allclose(quad(K,0.,1.,points=np.unique(q))[0],arm.curvature/2,atol=2e-12)
        audit2=audit([arm,arm],1.,2.)
        assert_allclose(audit2['U'], 2*(1/len(q)+(1-mean(q))**2/sum((q-mean(q))**2)))
        assert audit2['risk_upper']+1e-12>=max(audit2['risk_gap_lower'],audit2['risk_sign_lower'])
        refquad=np.linalg.lstsq(np.c_[X,q*q],y,rcond=None)[0].sum()
        assert_allclose(ols_quadratic(arm,y)[0],refquad,atol=2e-10)
        # Curvature witness saturates sharp bound and affine outcome preserves truth.
        assert_allclose(ols_affine(arm, 7+3*(q-1.))[0],7.,atol=1e-12)
        assert_allclose(ols_affine(arm, 7+3*(q-1.)+(q-1.)**2)[0]-7.,-arm.curvature,atol=1e-12)
    return dict(random_arms=100, max_weight_error=max_error, max_independent_kernel_error=max_num)


def mean(x):
    return np.mean(x)


def check_rank():
    q=np.array([1.,1.,1.]); y=np.array([2.,4.,6.])
    for method in (ols_affine,ols_quadratic):
        x,p,s=method(arm_geometry(q),y,np.array([1.,.9]))
        assert x==4. and p[0]==4. and np.isnan(p[1]) and s=='endpoint_only'
        for q_ in (np.array([]),np.full(3,2/3)):
            assert np.isnan(method(arm_geometry(q_),np.zeros(len(q_)))[0])
    q=np.array([.2,.2,1.,1.]); y=np.array([-3.,1.,10.,16.])
    assert_allclose(ols_quadratic(arm_geometry(q),y,np.array([1.,.2,.61]))[1],[13.,-1.,np.nan],atol=1e-12)
    assert np.isnan(ols_quadratic(arm_geometry(q/2),y)[0])
    assert_allclose(slope_interaction(np.ones(4),np.arange(4),y)[0],y.mean())
    assert np.isnan(slope_interaction(np.repeat(.2,4),np.arange(4),y)[0])
    # Complete graph with a mixed allocation: nonempty arms but constant interior q.
    a=csr(nx.complete_graph(9),9); z=np.arange(9)%2; d=np.asarray(a.sum(1)).ravel()
    count=a@z
    vals=np.where(z,count,d-count)/d
    assert all(arm_geometry(vals[z==v]).status=='constant_interior' for v in (0,1))
    return dict(complete_graph_nodes=9, statuses='rank-identified and unidentified cases checked')


def check_design():
    G=nx.Graph([(0,1),(1,2),(2,3),(3,4),(4,0),(0,2),(4,5)])
    n=len(G); A=csr(G,n); d=np.asarray(A.sum(1)).ravel()
    eps=np.array([.3,-.2,.6,.9,-.8,.4])
    summary=[]
    for labs in (np.arange(n),np.array([0,0,1,1,2,3])):
        op=Design(A,labs,d)
        fits=[]; fits_wrong=[]; means=[]; condvar=[]; exposure_counts=np.zeros((2,n))
        transition=A.toarray()/d[:,None]
        for c in product((0,1),repeat=op.n_coins):
            coins=np.array(c,dtype=np.int32); z=coins[labs]; treated=A@z
            cnt=np.where(z,treated,d-treated); q=cnt/d; full=cnt==d
            y=noiseless('quadratic',z,q,None,None,2.,.73)
            r1,r3,exp=design_weights(op,coins,z,full)
            x,*_=exposure_fit(exp,y)
            fits.append([exposure_fit(exp,y+eps)[0],r3@(y+eps)])
            e2=transition@(transition@z)
            qt=.5*(q+np.where(z,e2,1.-e2))
            y_wrong=noiseless('wrong_map',z,q,qt,None,2.,.73)+eps
            fits_wrong.append([exposure_fit(exp,y_wrong)[0],r1@y_wrong,r3@y_wrong])
            ww=np.zeros(n,dtype=float)
            for arm,(idx,rel,kmax) in enumerate(exp):
                assert_full=[i for i in range(n) if full[i] and z[i]==arm]
                assert list(idx)==assert_full
                ww[idx]=(2*arm-1)*np.exp2(op.k[idx].astype(float))/n
                exposure_counts[arm,idx]+=1
            # Fully expanded independent triple Rademacher monomials.
            explicit=np.zeros(n)
            for i in range(n):
                ids=sorted({labs[j] for j in [i,*G.neighbors(i)]})
                for x0 in ids:
                    explicit[i]+=2*coins[x0]-1
                    for x1 in (j for j in ids if j>x0):
                        for x2 in (j for j in ids if j>x1):
                            explicit[i]+=(2*coins[x0]-1)*(2*coins[x1]-1)*(2*coins[x2]-1)
            assert_allclose(r3,2*explicit/n,atol=1e-14)
            means.append(x); condvar.append(float(ww@ww))
        prob=np.exp2(-op.k.astype(float))
        assert_allclose(exposure_counts/(2**op.n_coins),np.tile(prob,(2,1)),atol=0,rtol=0)
        assert_allclose(np.mean(fits,0),[1.,1.],atol=1e-14)
        exact=op.exact_ht()
        true=float(exact['ht_correct_common_mse_numerator'])/exact['ht_correct_common_mse_denominator']
        brute=np.mean((np.asarray(means)-1)**2)+np.mean(condvar)
        assert_allclose(true,brute,rtol=1e-14)
        wrong_expected=1-.5*outside_two_step_mass(A,op).mean()
        assert wrong_expected<1.
        assert_allclose(np.mean(fits_wrong,axis=0),np.full(3,wrong_expected),atol=1e-14)
        summary.append(dict(coins=op.n_coins, assignments=2**op.n_coins,variance_enumerated=brute,
                            variance_integer_formula=true,wrong_map_expectation=wrong_expected))
    return summary


def check_boost():
    rng=np.random.default_rng(7472947)
    out=[]
    for q in (rng.uniform(0,.85,419),rng.choice(np.arange(23)/29,419)):
        y = np.sin(q*11.) + rng.normal(0,.4,len(q))
        qtest=np.r_[np.linspace(0,1,1000),1.]
        est,pred,flag=boosted(y,boost_design(q,qtest))
        ref=GradientBoostingRegressor(n_estimators=80,learning_rate=.08,max_depth=2,min_samples_leaf=20,
                                      random_state=1337).fit(q.reshape(-1,1),y).predict(qtest.reshape(-1,1))
        # scikit-learn internally casts input to float32, hence compare on a dense
        # test grid rather than at machine-level neighbors of split thresholds.
        assert_allclose(pred,ref,atol=1e-10)
        assert_allclose(est,ref[-1],atol=1e-10)
        out.append(dict(rows=len(q),unique_q=len(np.unique(q)),max_difference=float(np.max(abs(ref-pred)))))
    return out


def check_rates_and_lock():
    n=5000
    none=exact_rate_difference(np.ones(n),np.ones(n))
    assert none['value']==0 and none['lo']<0<none['hi'] and none['n_joint']==n
    different=exact_rate_difference([1.,1.,np.nan,0.],[1.,0.,0.,np.nan])
    assert different['n_joint']==2 and different['n_a']==different['n_b']==3
    assert_allclose(different['value'],1./3)
    assert different['method']=='own_eligible_exact_bonferroni'
    b=BOARDS[0]
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'.locks').mkdir()
        with (root/'.locks'/f'{b.name}.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            try:
                run(b,SimpleNamespace(output=root))
            except RuntimeError as exc:
                assert 'another writer holds this graph block' in str(exc)
            else:
                raise AssertionError('an overlapping writer was permitted')
        assert not (root/b.name).exists()
    return dict(zero_discordance_n=n,zero_discordance_exact_interval=[none['lo'],none['hi']],
                simultaneous_writer_refused=True)


if __name__=='__main__':
    report=dict(geometry=check_geometry(),rank=check_rank(),exposure_and_snipe=check_design(),
                boost=check_boost(),rates_and_lock=check_rates_and_lock())
    print(json.dumps(report,indent=2))
