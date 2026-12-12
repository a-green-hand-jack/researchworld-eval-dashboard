#!/usr/bin/env python3
"""Arithmetic fixture for the proposal's matched Hellinger-radius construction.

Not the development pilot or scientific generator. No production RNG IDs.
"""
import numpy as np


def main():
    rng = np.random.default_rng(28861)
    n, d = 5000, 10
    correction_count = 0
    h_error, sum_error, min_y = 0., 0., 1.
    for _ in range(n):
        h, j, k = rng.integers(2), rng.integers(d), rng.integers(1, d)
        a = (.65, .37)[h]
        p = (1 - a) * (.5 / d + .5 * rng.dirichlet(np.full(d, 8.)))
        p[j] += a
        rem = np.flatnonzero(np.arange(d) != j)
        mask = np.concatenate([[j], rng.choice(rem, k - 1, replace=False, p=p[rem] / p[rem].sum())])
        b = np.zeros(d)
        b[mask] = rng.dirichlet((120, 35)[h] * p[mask] / p[mask].sum())
        u = np.sqrt(p)
        c = u @ np.sqrt(b)
        v = np.sqrt(rng.dirichlet(np.ones(d)))
        r = u @ v
        if r >= c:
            correction_count += 1
            jj = rng.choice(np.flatnonzero(u < c))
            w = min(.5, (c - u[jj])**2 / 16)
            z = w * rng.dirichlet(np.ones(d))
            z[jj] += 1 - w
            v = np.sqrt(z)
            r = u @ v
        assert r < c
        root = c * u + np.sqrt((1 - c*c) / (1 - r*r)) * (v - r*u)
        assert np.all(root > 0)
        y = root**2
        min_y = min(min_y, np.min(y))
        h_error = max(h_error, abs(np.linalg.norm(root - u) - np.linalg.norm(np.sqrt(b) - u)) / np.sqrt(2))
        sum_error = max(sum_error, abs(y.sum() - 1))
    assert h_error <= 1e-10 and sum_error <= 1e-10
    print(f'arithmetic fixture: {n=} {correction_count=} max_H_error={h_error:.3g} '
          f'max_sum_error={sum_error:.3g} min_coord={min_y:.3g}')


if __name__ == '__main__':
    main()
