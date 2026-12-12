"""Vectorized independent generative stages and normalized simplex probe laws."""
import functools
import itertools
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class X:
    p: np.ndarray
    h: np.ndarray
    j: np.ndarray


def feature(rng, n, d):
    a = np.array([.65, .37])
    h = rng.integers(2, size=n)
    j = rng.integers(d, size=n)
    r = .5 / d + .5 * rng.dirichlet(np.full(d, 8.), n)
    p = (1 - a[h, None]) * r
    p[np.arange(n), j] += a[h]
    return X(p, h, j)


def valid(y, support=None):
    if not (np.isfinite(y).all() and (y >= 0).all() and
            np.all(np.abs(y.sum(-1) - 1) <= 1e-10)):
        raise AssertionError('not normalized finite nonnegative compositions')
    s = np.count_nonzero(y, axis=-1)
    if support is not None and not np.all(s == support):
        raise AssertionError('wrong exact support')
    return s


def gamma_rows(rng, a):
    # NumPy's independent Gamma variates, normalized rowwise; zeros are structural.
    z = rng.gamma(a)
    return z / z.sum(-1, keepdims=True)


def boundary(rng, p, h, j, near):
    n, d = p.shape
    k = rng.integers(1, d, size=n)
    # Exponential races implement sequential sampling without replacement ∝ p.
    clock = rng.standard_exponential(p.shape) / p
    clock[np.arange(n), j] = -np.inf if near else np.inf
    supp = clock.argsort(axis=1).argsort(axis=1) < k[:, None]
    if not np.array_equal(supp[np.arange(n), j], np.full(n, near)):
        raise AssertionError('wrong dominant-coordinate geometry')
    cen = p * supp
    a = np.array([120., 35.])[h, None] * (cen / cen.sum(axis=1, keepdims=True))
    y = gamma_rows(rng, a)
    valid(y, k)
    return y


def hellinger(p, y):
    v = np.sqrt(p) - np.sqrt(y)
    return np.sqrt(.5 * np.sum(v * v, axis=-1))


def overlap_interior(rng, p, b):
    n, d = p.shape
    u = np.sqrt(p)
    c = np.sum(u * np.sqrt(b), axis=1)
    z = rng.dirichlet(np.ones(d), n)
    v = np.sqrt(z)
    r = np.sum(u * v, axis=1)
    bad = r >= c
    if np.any(bad):
        u0, c0 = u[bad], c[bad]
        admissible = u0 < c0[:, None]
        if not admissible.any(axis=1).all():
            raise AssertionError('no eligible endpoint vertex')
        draw = np.where(admissible, rng.random(u0.shape), -1.)
        j = draw.argmax(axis=1)
        i = np.arange(len(j))
        w = np.minimum(.5, (c0 - u0[i, j])**2 / 16.)
        z = w[:, None] * rng.dirichlet(np.ones(d), len(j))
        z[i, j] += 1 - w
        v[bad] = np.sqrt(z)
        r[bad] = np.sum(u0 * v[bad], axis=1)
    if not np.all(r < c):
        raise AssertionError('matched-radius arc endpoint construction failed')
    root = c[:, None] * u + np.sqrt((1 - c*c) / (1 - r*r))[:, None] * (v - r[:, None] * u)
    if not np.all(root > 0):
        raise AssertionError('interior arc has nonpositive entry')
    y = root * root
    valid(y, d)
    e = np.max(np.abs(hellinger(p, y) - hellinger(p, b)), initial=0.)
    if e > 1e-10:
        raise AssertionError('matched radius error')
    return y, (int(bad.sum()), n, float(e), float(y.min(initial=1.)))


def responses(rng, n, d, geom, pi=None, group=None):
    x = feature(rng, n, d)
    if group is None:
        is_b = rng.random(n) < pi
    else:
        is_b = np.full(n, group == 1)
    if geom == 'INT' and is_b.any():
        raise ValueError('P00 control has no boundary outcome law')
    y = np.zeros_like(x.p)
    diagnostics = (0, 0, 0., 1.)
    if geom == 'OVERLAP':
        z = boundary(rng, x.p, x.h, x.j, True)
        y[is_b] = z[is_b]
        if (~is_b).any():
            y[~is_b], diagnostics = overlap_interior(rng, x.p[~is_b], z[~is_b])
    else:
        if is_b.any():
            y[is_b] = boundary(rng, x.p[is_b], x.h[is_b], x.j[is_b], geom == 'NEAR')
        if (~is_b).any():
            y[~is_b] = gamma_rows(rng, np.array([120., 35.])[x.h[~is_b], None] * x.p[~is_b])
    if not np.array_equal(valid(y) < d, is_b):
        raise AssertionError('non-faithful synthetic group')
    return x, y, diagnostics


@functools.cache
def supports(d, k):
    return np.array(list(itertools.combinations(range(d), k)), dtype=np.intp)


def probe(rng, n_x, n_draw, k, d):
    if k == d:
        y = rng.standard_exponential((n_x, n_draw, d))
        # The exact reference is continuous and has full support. If a discrete
        # PRNG returns exact zero, reject that draw rather than change the stratum.
        while (zero := y == 0).any():
            y[zero] = rng.standard_exponential(int(zero.sum()))
        y /= y.sum(axis=-1, keepdims=True)
    else:
        s = supports(d, k)
        cols = s[rng.integers(len(s), size=(n_x, n_draw))]
        z = rng.standard_exponential((n_x, n_draw, k)) if k > 1 else np.ones((n_x, n_draw, k))
        while (zero := z == 0).any():
            z[zero] = rng.standard_exponential(int(zero.sum()))
        z /= z.sum(axis=-1, keepdims=True)
        y = np.zeros((n_x, n_draw, d))
        np.put_along_axis(y, cols, z, axis=-1)
    valid(y, k)
    return y
