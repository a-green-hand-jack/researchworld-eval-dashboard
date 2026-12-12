"""Prespecified data laws, design grid, and analytic references (never passed to estimators)."""
from dataclasses import dataclass, asdict

import numpy as np
from numpy.polynomial.legendre import legvander, leggauss
from scipy.optimize import brentq

from acquire import pool

F = 5
BATCH = 64
ALPHA = .05
MAIN_SEED = 74015729
PILOT_SEED = 81690453
KNOTS = (.2, .4, .6, .8)
STRATA = (.25, .5, .75)
T_GRID = np.linspace(0, 1, 5)


@dataclass(frozen=True)
class Cell:
    stream: int
    lane: str
    law: str
    n: int
    N: int
    repeats: int
    primary: bool = False
    q: int = 0
    beta: float = 0.
    delta: float = 0.
    delta_star: float | None = None
    theta: float = .5  # Controlled Bernoulli intercept; other laws use their own truth.

    @property
    def id(self):
        suffix = f'_q{self.q}' if self.lane == 'controlled' else ''
        return f'{self.lane}_{self.law}_n{self.n}_N{self.N}{suffix}'

    def record(self):
        d = asdict(self)
        d['controlled_intercept'] = d.pop('theta') if self.lane=='controlled' else None
        d.pop('theta', None)
        return dict(id=self.id, **d)


def legendre(x, q):
    j = np.arange(1, q + 2)
    return legvander(x, q + 1)[..., 1:] * np.sqrt(2*j + 1)


def b_c(q, beta, delta):
    nodes, w = leggauss(20)
    phi = legendre(nodes, q)
    b = np.zeros(q+1)
    b[:2] = beta, delta
    C = (phi.T * (w/2 * (phi @ b))) @ phi
    return b, C


def threshold(n, N, q, beta):
    ell, rho = n * (F-1) // F, N/(n+N)

    def excess(delta):
        _, C = b_c(q, beta, delta)
        return (ell+1)*delta**2 - q/4 - rho*((C[1:, 1:]**2).sum() + 2*(C[0, 1:]**2).sum())

    return brentq(excess, 0, .4, xtol=1e-15)


def grid():
    for q in (1, 4):
        for n in (50, 200):
            ds = threshold(n, 5*n, q, 0.)
            for order, (tag, factor) in enumerate((('below', .75), ('above', 1.25))):
                yield Cell(100+q*10+n//50*2+order, 'controlled', tag, n, 5*n, 65536,
                           q=q, delta=factor*ds, delta_star=ds)
    yield Cell(190, 'controlled', 'null_c0', 50, 250, 65536, q=4)
    ds = threshold(200, 1000, 4, .06)
    yield Cell(191, 'controlled', 'above_affine', 200, 1000, 65536,
               q=4, beta=.06, delta=1.25*ds, delta_star=ds)
    yield Cell(192, 'controlled', 'rare_c', 50, 250, 65536, q=4, theta=.05)
    for j, law in enumerate(('null', 'affine', 'weak', 'step', 'binary', 'rare')):
        for k, n in enumerate((50, 200, 800)):
            primary = law == 'step' and n == 200
            yield Cell(200+10*j+k, 'synthetic', law, n, 5*n, 32768 if primary else 5120, primary)
    yield Cell(299, 'synthetic', 'step', 200, 200, 5120)
    for j, law in enumerate(('galaxies', 'census_healthcare', 'forest')):
        for k, n in enumerate((50, 200, 800)):
            primary = law == 'galaxies' and n == 200
            yield Cell(300+10*j+k, 'real', law, n, 5*n, 32768 if primary else 5120, primary)


SYN_THETA = {'null': .5, 'affine': .5, 'weak': .5, 'step': .5, 'binary': .5, 'rare': .027}


def mean_law(law, x):
    if law == 'null':
        return np.full_like(x, .5)
    if law == 'affine':
        return .5 + .35*x
    if law == 'weak':
        return .5 + .04 * np.sqrt(5) * (3*x*x-1)/2
    if law == 'step':
        return .15 + .70*(np.abs(x) > .5)
    if law == 'binary':
        return .5 + .35*x
    if law == 'rare':
        return .012 + .05*(np.abs(x) > .7)
    raise ValueError(law)


def draw(cell, start, size, seed, real_pool=None):
    """Draw arrays in fixed-order stream chunks; scores returned to fitters on [0,1]."""
    rng = np.random.default_rng(np.random.SeedSequence([seed, cell.stream, start]))
    # Draw full blocks even for a short final block so an ID does not depend on total repeats.
    if cell.lane == 'real':
        y, s = real_pool
        li = rng.integers(len(y), size=(BATCH, cell.n))[:size]
        ui = rng.integers(len(y), size=(BATCH, cell.N))[:size]
        return y[li], s[li], s[ui]
    x = rng.uniform(-1, 1, size=(BATCH, cell.n))[:size]
    u = rng.uniform(-1, 1, size=(BATCH, cell.N))[:size]
    if cell.law == 'binary':
        x, u = np.where(x < 0, -1., 1.), np.where(u < 0, -1., 1.)
    if cell.lane == 'controlled':
        m = cell.theta + legendre(x, 1) @ np.array([cell.beta, cell.delta])
    else:
        m = mean_law(cell.law, x)
    if np.any((m < 0) | (m > 1)):
        raise ValueError(f'Invalid conditional mean in {cell.id}')
    y = (rng.random((BATCH, cell.n))[:size] < m).astype(float)
    return y, (x+1)/2, (u+1)/2


def references(cell, data=None, real_pool=None):
    """Oracle for synthetic laws; descriptive predeclared dictionary only for real row laws."""
    if cell.lane == 'controlled':
        b, _ = b_c(cell.q, cell.beta, cell.delta)
        return headroom(cell.theta, cell.n, cell.N, b[0]**2, np.sum(b*b), np.sum(b*b))
    if cell.lane == 'real':
        if real_pool is None:
            real_pool = pool(cell.law, data)
        y, s = real_pool
        w = np.full(len(y), 1/len(y))
        knots = np.quantile(s, KNOTS)
        theta, sig = y.mean(), None
    elif cell.law == 'binary':
        s = np.array([0.,1.]); w = np.array([.5,.5]); y = mean_law(cell.law, 2*s-1)
        knots = np.quantile(s, KNOTS)
        theta, sig = SYN_THETA[cell.law], float(w @ (y-y.mean())**2)
    else:
        knots = np.array(KNOTS)
        breakpoints = sorted({0., 1., *knots, .15, .25, .75, .85})
        nodes, w0 = leggauss(12)
        s = np.concatenate([a+(b-a)*(nodes+1)/2 for a,b in zip(breakpoints[:-1],breakpoints[1:])])
        w = np.concatenate([(b-a)*w0/2 for a,b in zip(breakpoints[:-1],breakpoints[1:])])
        y = mean_law(cell.law, 2*s-1)
        theta, sig = SYN_THETA[cell.law], float(w @ (y-SYN_THETA[cell.law])**2)
    raw = np.column_stack([s, np.maximum(s[:, None]-knots, 0.)])
    x = np.sqrt(w[:, None]) * (raw - w @ raw)
    z = np.sqrt(w) * (y-theta)
    proj_signal = []
    for cols in (1, raw.shape[1]):
        U, d, _ = np.linalg.svd(x[:, :cols], full_matrices=False)
        proj_signal.append(float(np.sum((U[:, d>max(1e-12, d[0]*1e-9)].T @ z)**2)))
    return headroom(theta, cell.n, cell.N, *proj_signal, sig)


def headroom(theta, n, N, affine_signal, dictionary_signal, score_signal):
    v = theta*(1-theta)/n
    rho = N/(n+N)
    va = v-rho/n*affine_signal
    vd = v-rho/n*dictionary_signal
    vs = None if score_signal is None else v-rho/n*score_signal
    return dict(truth=theta, v_labeled=v, v_affine=va, v_dictionary=vd, v_score=vs,
                dictionary_headroom=1-np.sqrt(vd/va),
                score_headroom=None if vs is None else 1-np.sqrt(vs/va))
