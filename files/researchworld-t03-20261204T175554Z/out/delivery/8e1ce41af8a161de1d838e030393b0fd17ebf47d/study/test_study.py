"""Invariants and known games; tests do not require downloading the study data."""
from itertools import permutations
from math import factorial

import numpy as np
import pytest

from analyze import correct, paired_agreement, reason, policy_records, boot_weights
from background_size import extend, SIZES
from estimators import CAPS, exact_from_values, indicators, make_plan, solve
from models import _gray_neural, _reference, _project_values, bitcounts, shapley_weights


@pytest.mark.parametrize('d',[8,10,20])
@pytest.mark.parametrize('method',['permutation','kernel','leverage'])
def test_caps_efficiency_and_additive_recovery(d,method):
    rng = np.random.default_rng(21+d)
    coefs = rng.normal(size=d)
    for cap in CAPS:
        p = make_plan(method,d,cap,rng)
        assert len(np.unique(p.masks)) <= p.slots <= cap
        assert p.masks.min() > 0 and p.masks.max() < (1<<d)-1
        estimate,rank = solve(p,indicators(p.masks,d)@coefs+11,11,11+sum(coefs),d)
        assert np.allclose(sum(estimate),sum(coefs),rtol=0,atol=1e-10)
        if rank:
            assert np.allclose(estimate,coefs,rtol=0,atol=1e-9)
        if method == 'leverage' and not p.exact:
            assert set((1<<d)-1-p.masks)==set(p.masks)
            assert len(np.unique(p.masks))==cap


def test_enumeration_against_permutation():
    d=5
    rng=np.random.default_rng(7)
    v=rng.normal(size=1<<d)
    total=np.zeros(d)
    for order in permutations(range(d)):
        z=0
        for j in order:
            total[j] += v[z | (1<<j)] - v[z]
            z |= 1<<j
    phi=exact_from_values(v)
    assert np.allclose(phi,total/factorial(d),rtol=0,atol=1e-12)
    from estimators import constrained_fit
    z=np.arange(1,(1<<d)-1,dtype=np.int32)
    present=indicators(z,d).astype(float)
    s=present.sum(-1).astype(int)
    from math import comb
    w=np.array([1/(comb(d,k)*k*(d-k)) for k in range(1,d)])[s-1]
    x, identified=constrained_fit(present,w,v[z]-v[0],v[-1]-v[0])
    assert identified and np.allclose(x,phi,rtol=0,atol=1e-12)


def test_donor_reduction_and_gray():
    d,h=6,7
    rng=np.random.default_rng(9)
    v=np.arange(1<<d,dtype=np.int32)
    active=np.array([0,1,4],dtype=np.int32)
    base=rng.normal(size=h)
    out=rng.normal(size=h)
    delta=np.zeros((d,h))
    delta[active]=rng.normal(size=(len(active),h))
    values=np.maximum(base+indicators(v,d)@delta,0) @ out
    donor=_gray_neural(base,delta[active],out)
    assert np.allclose(_project_values(v,active,donor),values,rtol=0,atol=1e-12)
    phi=exact_from_values(values)
    assert np.allclose(phi[active],_reference(donor,bitcounts(len(active)),shapley_weights(len(active))))
    assert np.allclose(phi[[2,3,5]],0.)


def test_wrong_agreement_can_be_perfect():
    ref=np.array([[1.1,-1.],[1.,-1.],[.2,-.8]])
    lab=reason(ref,reference=True)[0]
    assert lab.tolist()==[1,0,-2]
    codes=np.array([[-2,-2,-2],[2,2,1],[-2,-2,2]])
    agree, wrong=paired_agreement(codes,lab)
    assert np.allclose(agree,[1,1/3,1/3])
    assert np.allclose(wrong,[1,1/3,0])
    assert correct(codes,lab).sum()==2


def test_policy_does_not_choose_threshold_using_audit_rows():
    # Calibrate on perfect leaders; flip only the audit outcome. The threshold
    # and acceptance cannot move; conditional audit error must change.
    cal = np.arange(100)<50
    v = np.tile(np.array([2.,-.5,.25]),(100,4,1))
    t = np.full(100,1)
    bb={'dataset':'german','model':'tree','method':'leverage','cap':80}
    w=boot_weights('german',50)
    p,_,_=policy_records(bb,v,v,t,cal,w)
    t[~cal]=-2
    q,_,_=policy_records(bb,v,v,t,cal,w)
    assert all(p0['coverage'] == p1['coverage'] == 1. for p0,p1 in zip(p,q))
    assert all(p0['wrong'] == 0. and p1['wrong'] == 1. for p0,p1 in zip(p,q))


def test_background_extension_retains_frozen_order():
    train = np.arange(0,500,2)
    anchors = np.stack([np.random.default_rng(i).choice(train,32,replace=False) for i in range(4)])
    donors = extend(train,anchors,123)
    assert donors.shape == (len(anchors),max(SIZES))
    assert np.array_equal(donors[:,:32],anchors)
    assert np.array_equal(extend(train,anchors,123),donors)
    assert not np.array_equal(extend(train,anchors,124),donors)
    assert all(len(set(row))==max(SIZES) and set(row)<=set(train) for row in donors)
