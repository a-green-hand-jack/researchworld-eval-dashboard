"""Independent rational validation of the same-floor conditional sensitivity."""
import argparse
from fractions import Fraction
from itertools import product
import json
from math import comb
from pathlib import Path
import time

from counts import clean_cutoffs
from followup import conditional_disagreement, low_tail_count, supported_errors
from validate import hits


def check():
    Mmax = 11
    designs = [(a,M-a) for M in range(1,Mmax+1) for a in range(M+1)] + [(2,11),(20,0),(0,20)]
    checks = laws = cases = clean_checks = 0
    min_cov = Fraction(1)
    for M0,M1 in designs:
        for m0,m1 in product(range(M0+1),range(M1+1)):
            laws += 1
            den = comb(M0,m0)*comb(M1,m1)
            ks = list(product(range(M0+1),range(M1+1)))
            xs = list(product(range(m0+1),range(m1+1)))
            row_mass = [[hits(M0,m0,k0,x0)*hits(M1,m1,k1,x1) for x0,x1 in xs] for k0,k1 in ks]
            D = [x0+m1-x1 for x0,x1 in xs]
            horizons = [list(accumulate_by_disagreement(p,D,m0+m1)) for p in row_mass]
            fast = []
            for i,(x0,x1) in enumerate(xs):
                best = {}
                for j,(k0,k1) in enumerate(ks):
                    if row_mass[j][i] != 0:
                        t = k0+k1
                        p = horizons[j][D[i]]
                        best[t] = max(best.get(t,0),p)
                # Directly check the analytic maximizing allocation on every supported total.
                for t,pmax in best.items():
                    A,B = supported_errors(M1,x0,m1,x1,t)
                    j = ks.index((A,M1-B))
                    assert row_mass[j][i] > 0
                    assert horizons[j][D[i]] == pmax == low_tail_count(M0,M1,m0,m1,A,B,D[i])
                    checks += 1
                t_set = sorted(t for t,pmax in best.items() if 20*pmax > den)
                observed_ci = conditional_disagreement(M0,M1,m0,m1,x0,x1)
                assert t_set == list(range(observed_ci[0],observed_ci[1]+1))
                if D[i] == 0:
                    assert observed_ci == tuple(clean_cutoffs(M0,M1,m0,m1)[0])
                    clean_checks += 1
                fast.append(observed_ci)
            for (k0,k1),mass in zip(ks,row_mass):
                t = k0+k1
                prob = Fraction(sum(p for (l,u),p in zip(fast,mass) if l <= t <= u),den)
                min_cov = min(min_cov,prob)
                assert prob >= Fraction(19,20)
                cases += 1
    return dict(fixed_audit_count_designs=laws,attained_minimum_exact_coverage=str(min_cov),
                allocation_laws=cases,supported_total_probability_checks=checks,clean_floor_checks=clean_checks)


def accumulate_by_disagreement(mass,D,n):
    weights = [0]*(n+1)
    for p,d in zip(mass,D):
        weights[d] += p
    s = 0
    for w in weights:
        s += w
        yield s


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    args = p.parse_args()
    st = time.perf_counter()
    out = check()
    out['seconds'] = time.perf_counter()-st
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(out,indent=2)+'\n')
    print(out,flush=True)
