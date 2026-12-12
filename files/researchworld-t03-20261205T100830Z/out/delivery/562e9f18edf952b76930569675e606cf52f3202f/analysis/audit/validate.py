"""Pre-test fixtures and independent scoring parity on disjoint pilot inputs."""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import shap
from shap.utils._exceptions import InvalidModelError
from threadpoolctl import threadpool_limits

from audit.config import CAP_MULTIPLES, CHECK_TOL, rng
from audit.estimators import OfflineKernel, RankCheckedKernel, kernel, leverage, permutation, live_eval
from audit.game import LibraryTree, Scorer, TreeGame, direct, powers, shap_from_values
from audit.study import get_state, run_seed


def fixtures():
    d = 4
    # Additive + a symmetric positive AND on two features + one dummy.
    Z = (np.arange(1 << d)[:, None] & powers(d)) != 0
    v = 9 + 2 * Z[:, 0] + 3 * (Z[:, 1] & Z[:, 2])
    expected = np.array([2, 1.5, 1.5, 0])
    assert np.allclose(shap_from_values(v, d), expected, atol=1e-13, rtol=0)
    bg, x = np.zeros((32, d)), np.ones(d)
    e = kernel(OfflineKernel(v, bg), x, len(v) - 2, np.arange(4))
    assert e.status == 'ok' and np.allclose(e.phi, expected, atol=1e-13, rtol=0)
    l = leverage(lambda ids: v[ids], v[0], v[-1], d, len(v) - 2, 0)
    assert l.status == 'ok' and np.allclose(l.phi, expected, atol=1e-13, rtol=0)
    p, a, b = permutation(lambda ids: v[ids], v[0], v[-1], d, 12, 0)
    # For two-way interaction, each reverse pair divides the interaction exactly.
    assert np.array_equal(p.phi, expected) and np.array_equal((a.phi + b.phi) / 2, p.phi)
    # Actual KernelSHAP invariant-group shortcut: one varying column, then none.
    bg = np.zeros((32, d))
    scorer = lambda X: np.asarray(X).dot(np.arange(d) + 1.)
    exp = RankCheckedKernel(scorer, bg, link='identity')
    one = kernel(exp, np.array([0, 1, 0, 0]), 12, 5)
    zero = kernel(exp, np.zeros(d), 12, 5)
    assert one.d_active == 1 and not len(one.masks) and np.array_equal(one.phi, [0, 2, 0, 0])
    assert zero.d_active == 0 and not len(zero.masks) and np.array_equal(zero.phi, [0, 0, 0, 0])


def validate_one(fits, cell):
    D, model, kind = get_state(fits, cell)
    bg = D['X'][D['bg']]
    x = D['X'][D['pilot'][0]]
    raw = int(D['raw_ids'][D['pilot'][0]])
    # One score per mask from the actual model for ACS; German offline tree
    # cache is also checked against independent full direct enumeration separately.
    if kind == 'mlp':
        v = direct(Scorer(model, kind), x, bg, np.arange(1 << len(x)))
    else:
        v = TreeGame(model, kind)(x, bg)
    ordinary_dev = []
    library_limitation = None
    if kind != 'mlp':
        try:
            library = LibraryTree(model, kind, bg)
        except InvalidModelError as err:
            # The pinned SHAP backend does not accept sklearn GB's zero-init sentinel.
            library_limitation = str(err)
        else:
            for row in D['pilot'][:5]:
                xi = D['X'][row]
                vc = TreeGame(model, kind)(xi, bg)
                ordinary_dev.append(float(np.max(np.abs(library(xi) - shap_from_values(vc, len(xi))))))
    parity = []
    for k_mul in CAP_MULTIPLES:
        k = k_mul * (len(x) - 1)
        for method in ('kernel', 'leverage', 'permutation'):
            seed = run_seed('pilot', cell, raw, k, method, 0, 'full')
            scor = Scorer(model, kind, row_cap=len(bg) * (k + 1) + 1)
            live = live_eval(scor, x, bg, method, k, seed)
            if method == 'kernel':
                cached = kernel(OfflineKernel(v, bg), x, k, seed)
                np.random.seed(seed)
                unmodified = shap.KernelExplainer(Scorer(model, kind), bg, link='identity').shap_values(
                    x, nsamples=k, l1_reg=0, silent=True)
                library_dev = float(np.max(np.abs(live.phi - unmodified))) if live.status == 'ok' else None
                assert library_dev is None or library_dev < CHECK_TOL
            elif method == 'leverage':
                cached = leverage(lambda ids: v[ids], v[0], v[-1], len(x), k, seed)
                library_dev = None
            else:
                cached = permutation(lambda ids: v[ids], v[0], v[-1], len(x), k, seed)[0]
                library_dev = None
            assert np.array_equal(live.masks, cached.masks) and live.status == cached.status
            assert scor.rows == len(bg) * (len(live.masks) + 1) + 1
            discrepancy = float(np.max(np.abs(live.phi - cached.phi))) if live.status == 'ok' else None
            assert discrepancy is None or discrepancy < CHECK_TOL
            parity.append(dict(k=k, method=method, rows=scor.rows, status=live.status,
                               max_abs_offline_live_diff=discrepancy, unmodified_kernel_diff=library_dev))
    return dict(cell=cell, pilot_raw_id=raw, library_tree_max_abs_diff=ordinary_dev,
                library_tree_limitation=library_limitation, parity=parity)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fits', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('cells', nargs='+')
    a = p.parse_args()
    start = time.perf_counter(), time.process_time()
    with threadpool_limits(1):
        fixtures()
        parity = [validate_one(a.fits, cell) for cell in a.cells]
    a.out.write_text(json.dumps(dict(fixtures='passed', cells=parity,
                                    wall_s=time.perf_counter() - start[0],
                                    cpu_s=time.process_time() - start[1]), indent=2) + '\n')
    print('All engineering fixtures and live/offline parity passed.')


if __name__ == '__main__':
    main()
