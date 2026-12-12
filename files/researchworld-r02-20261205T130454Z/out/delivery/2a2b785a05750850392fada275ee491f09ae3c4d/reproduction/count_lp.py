"""Conservative count-CDF envelope LP, with integer-arithmetic certificates.

Float LP used only to find candidate multipliers and detect numerical failures.
Cells whose left edge is below .35 are outside, with a half-open right edge
(including the last outside cell). The edge .35 is owned by an inside cell.
Envelopes evaluated on cell closures even if an edge is not owned.
"""
from fractions import Fraction as F
from functools import lru_cache
from math import isqrt
import warnings

import numpy as np
from scipy.optimize import OptimizeWarning, linprog

S = 1 << 42  # scale for exact outward CDF and DKW bounds
D = 1 << 36  # scale of nonnegative dual multipliers chosen after the solve
GAP_TOL = 5e-7


def ceil_div(a, b):
    return -(-a // b)


def cdf_nums(m, i, cells):
    """CDF numerators at u=i/cells, with denominator cells**m, k=0,...,m−1."""
    if not i:
        return [cells**m] * m
    if i == cells:
        return [0] * m
    j = cells - i
    term = j**m
    out = [term]
    for k in range(1, m):
        term, remainder = divmod(term * (m+1-k) * i, k*j)
        assert not remainder
        out.append(out[-1]+term)
    return out


def log_bound(x, n=40):
    """Exact upper bound for log((1+x)/(1-x)), x in (0,1)."""
    return (2 * sum(x**(2*k+1)/ (2*k+1) for k in range(n))
            + 2*x**(2*n+1) / ((2*n+1)*(1-x*x)))


@lru_cache(maxsize=None)
def eps_units(n, eta=.05):
    # log(2/eta) = 5 log(2) + log(5/4) at .05, 6 log(2) + log(5/4) at .025.
    k = {.05: 5, .025: 6}[eta]
    sq = (k*log_bound(F(1,3)) + log_bound(F(1,9))) * S*S / (2*n)
    return isqrt(ceil_div(sq.numerator, sq.denominator))+1


def empirical_band(hist, eta=.05):
    n = int(sum(hist))
    j = np.cumsum(hist, dtype=np.int64)[:-1]
    # Do multiplications in Python ints, preserving exact outward rounding.
    e = eps_units(n, eta)
    lo = [max(0, int(x)*S//n-e) for x in j]
    hi = [min(S, ceil_div(int(x)*S,n)+e) for x in j]
    return np.array(hi + [-v for v in lo], dtype=np.int64)


def integer_cert(ai, bi, c, q):
    """Lower bound for min c'z, for any integer q>=0 (multipliers q/D).

    c is binary membership or its negative. Returns the exact numerator over S*D.
    Multiplier sign follows A z <= b. Any nonnegative q gives a valid certificate.
    """
    v = np.array(c, dtype=object) * S * D
    rhs = 0
    for j, lam in q:
        assert lam >= 0
        v += ai[j].astype(object) * lam
        rhs += int(bi[j]) * lam
    return int(v.min()) - rhs


def outward(p, upper=False):
    """Convert rational endpoint to float rounded away from feasible interior."""
    if p <= 0:
        return 0.
    if p >= S*D:
        return 1.
    return float(np.nextafter(p / (S*D), np.inf if upper else -np.inf))


class CountLP:
    def __init__(self, m, cells):
        assert cells*7 % 20 == 0
        self.cells = cells
        den = cells**m
        vals = [cdf_nums(m, j, cells) for j in range(cells+1)]
        # A positive row is lower feature envelope <= band upper endpoint.
        # A negative row is minus the upper feature envelope <= -band lower endpoint.
        l = np.array([[x*S//den for x in v] for v in vals[1:]], dtype=np.int64).T
        u = np.array([[ceil_div(x*S,den) for x in v] for v in vals[:-1]], dtype=np.int64).T
        self.ai = np.concatenate((l, -u), axis=0)
        self.amax = self.ai.max(axis=1)
        self.af = self.ai.astype(float)/S
        self.c = (np.arange(cells) >= cells*7//20).astype(np.int8)
        self.eq = np.ones((1,cells))

    def solve(self, hist, eta=.05):
        bi = empirical_band(hist, eta)
        keep = np.flatnonzero(self.amax > bi)  # provably vacuous rows only
        a, b = self.af[keep], bi[keep]/S
        diag = {'lp_cells': self.cells}
        bounds = []
        for sign, name in ((1, 'min'),(-1,'negmax')):
            c = self.c * sign
            with warnings.catch_warnings():
                warnings.filterwarnings('ignore', message='Unrecognized options detected', category=OptimizeWarning)
                r = linprog(c, A_ub=a, b_ub=b, A_eq=self.eq, b_eq=[1.], method='highs-ds',
                            options={'threads':1, 'primal_feasibility_tolerance':1e-9,
                                     'dual_feasibility_tolerance':1e-9})
            cert, g, residual = '', '', ''
            status = str(r.status)
            if r.success and np.isfinite(r.fun) and np.all(np.isfinite(r.ineqlin.marginals)):
                q = [(int(i), round(-float(v)*D)) for i, v in zip(keep, r.ineqlin.marginals) if v < -0.5/D]
                p = integer_cert(self.ai, bi, c, q)
                g = float(r.fun - p/(S*D))
                residual = float(max(abs(r.x.sum()-1), -r.x.min(), np.max(a@r.x-b, initial=0)))
                cert = ';'.join(f'{i}:{v}' for i,v in q)
                if abs(g) <= GAP_TOL and residual <= GAP_TOL:
                    bounds.append(outward(p if sign>0 else -p, upper=(sign<0)))
                else:
                    status = 'cert_gap_or_residual'
            elif r.success:
                status = 'nonfinite'
            diag.update({f'{name}_status':status, f'{name}_dual':cert, f'{name}_gap':g, f'{name}_residual':residual})
        failed = len(bounds) != 2 or bounds[0] > bounds[1]
        if failed:
            return 0., 1., True, diag
        return float(bounds[0]), float(bounds[1]), False, diag


@lru_cache(maxsize=None)
def solver(m, cells=400):
    return CountLP(m, cells)


def planning_certificate(eta=.05):
    """Independent exact rational population-band calculation (not an audit)."""
    h = {.05: F('.0152'), .025: F('.0166')}[eta]
    from math import comb
    def cdf(k, x):
        return sum(comb(20,j) * x**j * (1-x)**(20-j) for j in range(k+1))
    q = [(1, F('.1346'), 1), (9, F('.4445'), 1), (5, F('1.4891'), -1), (14, F('.0387'), -1)]
    support = []
    for j in range(400):
        z = -int(j >= 140)
        for k, v, sign in q:
            z += sign*v*cdf(k, F(j + int(sign==1),400))
        support.append(z)
    rhs = F(0)
    for k,v,sign in q:
        pop = F('.85')*cdf(k,F('.70')) + F('.15')*cdf(k,F('.15'))
        rhs += v*(sign*pop + h)
    out = rhs - min(support)
    assert out < F('.90') and F(2*eps_units(32000,eta)+1,S) < h
    return out
