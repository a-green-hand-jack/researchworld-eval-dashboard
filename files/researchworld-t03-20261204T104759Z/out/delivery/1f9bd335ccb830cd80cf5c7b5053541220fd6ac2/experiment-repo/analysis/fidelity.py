"""Deterministic development fixtures and audits against pinned author implementations."""
import argparse
import importlib
from math import comb
from pathlib import Path
import subprocess
import sys
from types import ModuleType

import numpy as np

from estimators import ALPHA, PAIRS, cap, reason, explain, gate_scores, gh_membership, leverage, leverage_request, leverage_design
from oracle import Game, design, exact_from_values, fixture
from study import dump

GH_REV = 'd87e3c7b5e41c1aa76583d02a9f47f2560126696'
LEV_REV = '9702c2cc6386e13fca20b9caeb8747dedf253cef'


def check_authors(gh, lev):
    for checkout, rev in ((gh, GH_REV), (lev, LEV_REV)):
        assert subprocess.check_output(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], text=True).strip() == rev
    sys.path.insert(0, str(gh/'HelperFiles'))
    # Import the estimator source files unmodified, without running unrelated
    # package plotting/data/benchmark modules imported by the package's __init__.
    for name, location in [('leverageshap', lev/'leverageshap'),
                           ('leverageshap.estimators', lev/'leverageshap'/'estimators')]:
        package = ModuleType(name)
        package.__path__ = [str(location)]
        sys.modules[name] = package
    from helper import test_top_k_set, test_for_max
    from leverageshap.estimators.leverage_shap import LeverageSHAP
    from leverageshap.estimators.sampling import CoalitionSampler
    # Check the adopted fixed-total quota scheme against the author design.
    quota_report = []
    for d in (10,20):
        for p in PAIRS:
            n = cap(d,p)
            sampler = CoalitionSampler(d, np.ones(d-1), random_state=9)
            sampler.sample(n)
            mask = sampler._sampled_coalitions_matrix
            ks = mask.sum(axis=1)
            authored = np.bincount(ks, minlength=d+1)
            authored_m = (mask @ (1 << np.arange(d))).astype(np.int64)
            masks, weights = leverage_request(d,n,190)
            own = np.bincount(design(masks, d).sum(axis=1), minlength=d+1)
            quota_report.append(dict(d=d, p=p, author_quotas=authored, our_quotas=own,
                                     author_masks=int(len(np.unique(authored_m))), our_masks=int(len(np.unique(masks))),
                                     l1_quota_difference=int(np.abs(authored-own).sum())))
            assert len(np.unique(masks)) == len(masks) == n
            z = design(masks[2:],d)
            size = z.sum(1)
            design_weight = np.array([1/(int(own[s])*s*(d-s)) for s in size])
            np.testing.assert_allclose(design_weight, weights, atol=1e-16, rtol=0)
    # Check the paper's projection WLS numerically against its code at identical
    # masks/quotas (patch ONLY sampler output; use actual author regression).
    lmod = importlib.import_module('leverageshap.estimators.leverage_shap')
    from unittest.mock import patch
    d = 10
    player = np.arange(d)
    b = np.zeros((1,d))
    a = np.ones(d)
    def f(z):
        return z @ (.05+player*.002) + .4*z[:,1]*z[:,3]*z[:,5] - z[:,0]*z[:,1]*.06
    def game_values(z):
        return f(z.astype(float))
    class AuthorGame:
        def value(self, zz): return game_values(zz)
        def edge_cases(self): return f(b)[0], f(a[None])[0]
    class FrozenSampler:
        def __init__(self, *a, **kw): pass
        def sample(self, q):
            masks, w = leverage_request(d, q, 3231)
            self._sampled_coalitions_matrix = design(masks, d)
            k = self._sampled_coalitions_matrix[2:].sum(1)
            weight = np.array([1/(comb(d,int(s))*s*(d-s)) for s in k])
            self._sampled_coalitions_probability = np.r_[1,1,weight/w]
    diff = []
    for p in PAIRS:
        q = cap(d,p)
        with patch.object(lmod, 'CoalitionSampler', FrozenSampler):
            their = LeverageSHAP(d, AuthorGame()).shap_values(q)
        ours, rank, _ = leverage(Game(f,a,b), q, 3231)
        diff.append(float(np.max(np.abs(their-ours))))
        assert rank == d-1
    assert max(diff) < 1e-10
    # Tie-free finite normal cases to test the matched magnitude membership rule;
    # variance passed directly to authors. No reproduction of their datasets.
    rng = np.random.default_rng(190991)
    abs_err, pass_counts = [], [0, 0]
    for k in range(600):
        d = int(rng.choice([10,20]))
        phi = rng.normal(0,.10,d)
        if k % 5 == 0:
            phi[:3] += np.array([.5,-.5,.55])
        se = rng.uniform(.09,.16,d)
        their = test_top_k_set(phi, se**2, K=3, alpha=ALPHA, value_vars=se**2)
        order = reason(phi)[2]
        our, our_p = gh_membership(phi, se, order)
        assert our == (their == 'reject')
        pass_counts[int(our)] += 1
        # Wrapper short-circuits at first failed selected i. Compare OUR full
        # max to their primitive at every crossing, not their truncated max.
        abs_phi = np.abs(phi)
        all_p = []
        for i in order[:3]:
            idx = np.r_[i, order[3:]]
            for j in range(1,len(idx)):
                _, pv = test_for_max(abs_phi[idx], se[idx]**2, j, ALPHA, return_p_val=True)
                all_p.append(pv)
        abs_err.append(abs(our_p-max(all_p)))
    assert min(pass_counts) > 0 and max(abs_err) < 1e-10
    return {'authors_checked': {'gh_commit': GH_REV, 'leverage_commit': LEV_REV},
            'leverage_quotas': quota_report, 'leverage_regression_max_coordinate_difference': max(diff),
            'gh_agreement_fixtures': 600, 'gh_agreement_pass_counts_false_true': pass_counts,
            'gh_max_p_value_abs_difference': max(abs_err)}


def run(gh, lev):
    fixture()
    d = 6
    case = np.ones(d)
    bg = np.zeros((32,d))
    def f(z):
        return z @ np.array([.07,.03,0,.44,.80,.70])+np.prod(z[:,:3],axis=1)
    v = f(design(np.arange(1 << d), d).astype(float))
    target = exact_from_values(v)
    full_pair_setting = 24  # package cap Q exceeds all 64 masks in this 6-field stress fixture
    vals = {}
    for method in ('kernel_default', 'kernel_wls'):
        phi, _, z = explain(f, case, bg, method, full_pair_setting, 923389)
        np.testing.assert_allclose(phi,target,atol=1e-10,rtol=0)
        assert z['unique_masks'] == 64 and z['predictor_rows'] == 32*63+1
        vals[method] = float(np.max(np.abs(phi-target)))
    # Random synthetic pair draws, including sign and covariance (no test cases).
    rng = np.random.default_rng(12309)
    p2 = 0
    for i in range(4096):
        pp = rng.normal(size=(2, 10))
        if i % 16 == 0:
            pp = .02*pp + np.array([1.,-.7,.4,0,0,0,0,0,0,0])
        sc = gate_scores(pp.mean(axis=0), pp)
        if sc['contrast'] > 1 or sc['max_se'] > 1:
            assert sc['split_half']
            p2 += 1
    assert p2 > 0
    return {'passed': True, 'analytic_and_grouped_missing_fixtures': True,
            'kernel_fixture_max_coordinate_difference': vals, 'p2_strict_gate_implies_split_fixtures': p2,
            **check_authors(gh, lev)}


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--gh', type=Path, required=True)
    ap.add_argument('--lev', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    a = ap.parse_args()
    dump(run(a.gh, a.lev), a.output)
