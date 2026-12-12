"""Rational finite-law validation, independent direct PPI, and clean-scaling check."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
import json
from math import comb, prod, log, sqrt
from pathlib import Path
import time

import numpy as np
from scipy.stats import hypergeom

from betting import betting_one
from counts import bonferroni, clean_cutoffs, disagreement, hg_invert, hg_table, max_missed, solve_batch
from design import ALPHA, PUBLIC, cohort


CONDITIONAL = ['priority', 'half_priority', 'equal_tail', 'centered', 'bonferroni']
MARGINAL = ['gold_only', 'disagreement']


def hits(M, m, k, x):
    if 0 <= x <= k and 0 <= m-x <= M-k:
        return comb(k, x)*comb(M-k, m-x)
    return 0


def rational_case(M0, M1, m0, m1):
    """All outcomes/allocations, *not* optimization, shared integer probability denominator.

    Independently derive score ties with Fractions, profile q* by literal enumeration,
    and build entire acceptance sets before hulling, both strict and with p ties admitted.
    """
    xs = list(product(range(m0+1), range(m1+1)))
    ks = list(product(range(M0+1), range(M1+1)))
    i_clean = xs.index((0, m1))
    mass = [[hits(M0, m0, k0, x0)*hits(M1, m1, k1, x1)
             for x0, x1 in xs] for k0, k1 in ks]
    den = comb(M0, m0)*comb(M1, m1)
    q = [row[i_clean] for row in mass]
    q_profile = [0]*(M0+M1+1)
    for (k0, k1), g in zip(ks, q):
        q_profile[k0+k1] = max(q_profile[k0+k1], g)
    scores = [sum(Fraction(M*x, m) for x, M, m in zip((x0,x1), (M0,M1), (m0,m1)) if m)
              for x0,x1 in xs]
    clean_floor = [i for i, g in enumerate(q_profile) if 20*g > den]
    half_floor = [i for i, g in enumerate(q_profile) if 40*g > den]
    supports = [[set() for _ in range(4)] for _ in xs]
    plus_ties = [[set() for _ in range(4)] for _ in xs]
    for (k0,k1), p, qi in zip(ks, mass, q):
        t = k0+k1
        max_q = q_profile[t]
        means = sum(Fraction(k) for k, m in zip((k0, k1), (m0, m1)) if m)
        # M_g*X_g/m_g has mean K_g when m_g is nonzero.
        dists = [abs(w-means) for w in scores]
        for j, pi in enumerate(p):
            if pi == 0:
                continue
            l = sum(px for s, px in zip(scores, p) if s <= scores[j])
            u = sum(px for s, px in zip(scores, p) if s >= scores[j])
            center = sum(px for d, px in zip(dists, p) if d >= dists[j])
            for mode, gamma_inv in enumerate((20, 40)):
                if j == i_clean:
                    strictly = accepts_tie = gamma_inv*max_q > den
                else:
                    ld = l - (qi if scores[i_clean] <= scores[j] else 0)
                    ud = u - (qi if scores[i_clean] >= scores[j] else 0)
                    residual_times20 = den - (20*qi if gamma_inv*max_q <= den else 0)
                    left = 40*min(ld, ud)
                    strictly, accepts_tie = left > residual_times20, left >= residual_times20
                if strictly:
                    supports[j][mode].add(t)
                if accepts_tie:
                    plus_ties[j][mode].add(t)
            for mode, value in ((2, 40*min(l,u)), (3, 20*center)):
                if value > den:
                    supports[j][mode].add(t)
                if value >= den:
                    plus_ties[j][mode].add(t)
    if list(sorted(supports[i_clean][0])) != clean_floor or list(sorted(supports[i_clean][1])) != half_floor:
        raise AssertionError('clean rational support is not the sharp contiguous floor')
    return xs, ks, mass, den, clean_floor, half_floor, supports, plus_ties


def check_rational():
    counters = Counter()
    conditional_min = {method: Fraction(1) for method in CONDITIONAL}
    projected_min = {method: Fraction(1) for method in CONDITIONAL[:4]}
    marginal_min = {method: Fraction(1) for method in MARGINAL}
    witness = []
    designs = [(M0, M-M0) for M in range(1, 13) for M0 in range(M+1)] + [(2, 11)]
    rng = np.random.Generator(np.random.PCG64(20261209))
    extra = [(20, 0, 1, 0), (0, 20, 0, 1), (20, 20, 1, 1)]
    for i in range(24):
        M0, M1 = rng.integers(8, 35, size=2).tolist()
        m0, m1 = rng.integers(0, 6, size=2).tolist()
        extra.append((M0, M1, m0, m1))
    all_cases = [(M0, M1, m0, m1) for M0, M1 in designs for m0 in range(M0+1)
                 for m1 in range(M1+1)] + extra
    marginal_bad_numerators = defaultdict(lambda: [0, 0])
    bn, dn = defaultdict(int), defaultdict(int)
    for M0, M1, m0, m1 in all_cases:
        M, n = M0+M1, m0+m1
        xs, ks, mass, den, floor, half_floor, exact, ties = rational_case(M0, M1, m0, m1)
        observed = np.array(xs, dtype=np.int64)
        cutoffs = clean_cutoffs(M0,M1,m0,m1)
        assert cutoffs.tolist() == [[min(floor), max(floor)], [min(half_floor), max(half_floor)]]
        ends, fallback = solve_batch(hg_table(M0,m0), hg_table(M1,m1), observed, cutoffs, ALPHA)
        bonf = [bonferroni(M0,M1,m0,m1,x0,x1) for x0,x1 in xs]
        gold = [hg_invert(M,n,x0+x1,40) for x0,x1 in xs]
        dis = [disagreement(M0,M1,m0,m1,x0,x1) for x0,x1 in xs]
        counters['conditional_designs'] += 1
        counters['outcomes'] += len(xs)
        counters['allocation_laws'] += len(ks)
        for j, (x0,x1) in enumerate(xs):
            for mode, method in enumerate(CONDITIONAL[:4]):
                strict, liberal = exact[j][mode], ties[j][mode]
                if strict and len(strict) != max(strict)-min(strict)+1:
                    counters[f'hull_fills_{method}'] += 1
                if not strict:
                    counters[f'empty_strict_{method}'] += 1
                logical = (x0+x1, x0+x1+M-n)
                strict_hull = (min(strict), max(strict)) if strict else logical
                liberal_hull = (min(liberal), max(liberal)) if liberal else logical
                fast_hull = tuple(ends[j, mode])
                if strict_hull != liberal_hull:
                    counters['hulls_changed_by_probability_ties'] += 1
                if fast_hull != strict_hull:
                    counters[f'conservative_tie_hull_{method}'] += 1
                assert fast_hull == liberal_hull, (M0,M1,m0,m1,x0,x1,method,fast_hull,liberal_hull)
                assert bool(fallback[j, mode]) == (not liberal)
                assert logical[0] <= fast_hull[0] <= fast_hull[1] <= logical[1]
                counters['hull_comparisons'] += 1
        for (k0,k1), p in zip(ks, mass):
            total = k0+k1
            for mode, method in enumerate(CONDITIONAL):
                ci = ends[:,mode] if mode < 4 else bonf
                num = den - sum(px for px, (lo, hi) in zip(p, ci) if not lo <= total <= hi)
                prob = Fraction(num, den)
                conditional_min[method] = min(conditional_min[method], prob)
                assert prob >= Fraction(19, 20), (M0,M1,m0,m1,k0,k1,method,prob)
                if mode < 4:
                    raw_num = sum(px for px, acc in zip(p, exact) if total in acc[mode])
                    raw_prob = Fraction(raw_num, den)
                    projected_min[method] = min(projected_min[method], raw_prob)
                    assert raw_prob >= Fraction(19, 20), (M0,M1,m0,m1,k0,k1,method,raw_prob)
            if (M0,M1) in designs:
                key = M0,M1,n,k0,k1
                for i, ci in enumerate((gold,dis)):
                    marginal_bad_numerators[key][i] += sum(px for px, (lo,hi) in zip(p,ci)
                                                            if not lo <= total <= hi)
        if (M0,M1,n) == (2,11,6) and (M0,M1) in designs:
            j = xs.index((0,0))
            # Unavoidable witness under all-negative cohort: independent atom certificates.
            forced = [5,4,6][m0]
            assert floor[0] > forced
            # k0=0, k1=forced when m0=2; other m0 use allocations identified by atom mass.
            assert any(sum(k) == forced and 20*(p[j]+p[xs.index((0,m1))]) > den
                       for k,p in zip(ks,mass))
            cent = max(exact[j][3])
            assert cent == [5,4,5][m0]
            assert ends[j,3].tolist() == [0,cent]
            bn[n] += den*forced
            dn[n] += den*cent
            witness.append(dict(m0=m0, stratum_count_probability=str(Fraction(den,comb(13,6))),
                                forced_upper=forced, centered_upper=cent, implemented_upper=int(ends[j,0,1])))
    for (M0,M1,n,k0,k1), values in marginal_bad_numerators.items():
        den = comb(M0+M1,n)
        for method,num in zip(MARGINAL,values):
            coverage = 1-Fraction(num,den)
            assert coverage >= Fraction(19,20)
            marginal_min[method] = min(marginal_min[method], coverage)
    witness_gap = Fraction(bn[6]-dn[6], 13*comb(13,6))
    assert witness_gap == Fraction(330,13*1716)
    return dict(counters=dict(counters), conditional_min_coverage={k:str(v) for k,v in conditional_min.items()},
                exact_pre_hull_conditional_min_coverage={k:str(v) for k,v in projected_min.items()},
                marginal_checks=len(marginal_bad_numerators),
                marginal_min_coverage={k:str(v) for k,v in marginal_min.items()}, witness=witness,
                witness_sharp_width_at_least=str(Fraction(bn[6],13*comb(13,6))),
                witness_centered_width=str(Fraction(dn[6],13*comb(13,6))),
                witness_gap=str(witness_gap))


def direct_betting(M, y, f, full_score_sum):
    z = ((1+y-f)/2).tolist()
    n = len(z)
    prefix = [z[:j] for j in range(n)]
    prior = [sum(p) for p in prefix]
    sm = [(0.5+s)/(j+1) for j,s in enumerate(prior)]
    variance = [(0.25+sum((v-u)**2 for v in p))/(j+1) for j,(p,u) in enumerate(zip(prefix,sm))]
    lam = [sqrt(2*log(2/ALPHA)/(n*v)) for v in variance]
    lo, hi = int(y.sum()), int(y.sum())+M-n
    accepted = []
    for t in range(lo,hi+1):
        total = (t+M-full_score_sum)/2
        r = [max(0.,min(1.,(total-s)/(M-j))) for j,s in enumerate(prior)]
        plus = [1+min(a, 0.5/m if m else float('inf'))*(v-m) for a,m,v in zip(lam,r,z)]
        minus = [1-min(a, 0.5/(1-m) if m < 1 else float('inf'))*(v-m) for a,m,v in zip(lam,r,z)]
        if all(max(prod(plus[:j]),prod(minus[:j])) < 2/ALPHA for j in range(1,n+1)):
            accepted.append(t)
    if not accepted:
        return lo,hi,True
    assert accepted == list(range(min(accepted),max(accepted)+1))
    return min(accepted),max(accepted),False


def check_betting():
    rng = np.random.Generator(np.random.PCG64(20261205))
    for i in range(250):
        M = int(rng.integers(8,120))
        n = int(rng.integers(1,M+1))
        f = rng.uniform(size=M) if i % 2 else rng.integers(0,2,size=M).astype(float)
        y = rng.binomial(1,f) if i % 3 else rng.integers(0,2,size=M)
        audit = rng.permutation(M)[:n]
        s = float(f.sum())
        direct = direct_betting(M,y[audit],f[audit],s)
        fast = betting_one(M,s,y[audit],f[audit],ALPHA)
        assert fast == direct, (M,n,direct,fast)
    # Exact marginal law by enumerate every distinct ordered label sequence. Scores are fixed.
    exact_examples = []
    for M, k, n, score in ((14,2,10,0.31), (14,7,10,0.31), (16,3,12,0.02), (16,13,12,0.98)):
        den = prod(range(M-n+1,M+1))
        miss, excluded, sequences, used = 0, 0, 0, 0
        for labels in product((0,1),repeat=n):
            x = sum(labels)
            if x > k or n-x > M-k:
                continue
            mass_num = prod(range(k-x+1,k+1))*prod(range(M-k-(n-x)+1,M-k+1))
            y = np.array(labels)
            f = np.full(n,score)
            l,u,fail = betting_one(M,score*M,y,f,ALPHA)
            assert not fail
            miss += (not l <= k <= u)*mass_num
            excluded += (u-l != M-n)
            sequences += 1
            used += mass_num
        assert used == den
        coverage = 1-Fraction(miss,den)
        assert coverage >= Fraction(19,20)
        exact_examples.append(dict(M=M,K=k,n=n,score=score,sequences=sequences,
                                   nonlogical_width_sequences=excluded, coverage=str(coverage)))
    return dict(direct_grid_crosschecks=250, exact_order_laws=exact_examples)


def check_tables(data):
    """Spot check the positive recurrence against a separate Boost implementation."""
    rng = np.random.Generator(np.random.PCG64(20261206))
    cases = [(0,0),(20,10),(67,66),(1024,128)]
    if data is not None:
        for name in PUBLIC:
            _,_,f = cohort(name,data)
            for M in [int((f < .5).sum()),int((f >= .5).sum())]:
                cases += [(M,m) for m in (1,16,64,128) if m <= M]
    err = np.zeros(3)
    checks = 0
    for M,m in cases:
        if not M:
            assert np.array_equal(hg_table(0,0),np.ones((3,1,1)))
            continue
        h = hg_table(M,m)
        for k in np.unique(np.r_[0,M,M//2,rng.integers(0,M+1,40)]):
            i = np.arange(m+1)
            other = np.array([hypergeom.pmf(i,M,k,m), hypergeom.cdf(i,M,k,m), hypergeom.sf(i-1,M,k,m)])
            err = np.maximum(err,np.max(np.abs(h[:,k]-other),axis=1))
            checks += 3*len(i)
    assert err.max() < 1e-12
    return dict(entries=checks,max_absolute_error=err.tolist())


def scaling():
    data = []
    for n in (16, 32, 64, 128, 256, 512, 1024):
        M = n*n
        D = max_missed(M//2,n//2,20)
        U = max_missed(M,n,20)
        assert 20*comb(M//2-D,n//2) > comb(M//2,n//2)
        assert 20*comb(M//2-D-1,n//2) <= comb(M//2,n//2)
        assert U <= (M-n)//2
        data.append(dict(M=M,n=n,sample_fraction=n/M, priority_width=2*D/M,
                         disagreement_width=2*U/M, priority_n_width=n*2*D/M,
                         disagreement_n_width=n*2*U/M))
    return dict(leading_constant=2*log(20),sequence=data)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    start = time.perf_counter()
    result = dict(rational=check_rational(), betting=check_betting(), tables=check_tables(args.data),
                  scaling=scaling())
    result['seconds'] = time.perf_counter()-start
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+'\n')
    print(result,flush=True)
