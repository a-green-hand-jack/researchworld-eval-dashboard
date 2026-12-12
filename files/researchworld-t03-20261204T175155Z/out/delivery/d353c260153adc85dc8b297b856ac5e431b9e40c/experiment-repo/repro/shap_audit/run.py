"""Run an audit cell; emit full case, reference, seed and timing arrays."""
from __future__ import annotations

import argparse
import json
import platform
import time
import warnings
from pathlib import Path

import numpy as np
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, brier_score_loss,
                             log_loss, roc_auc_score)
from threadpoolctl import threadpool_limits

from .data import PANEL_SIZES, PANELS_N, SOURCES, classifier, prepare
from .estimate import METHODS, PATH_PAIRS, REPEATS, build_plan, fit_plan, stream
from .game import ForestReference, coalition_values, exact_network_pairs, probabilities

TIMING_CASES = 12
TIMING_REPEATS = 3
MODELS = ('forest', 'mlp')


def endpoints(model, x, b):
    return probabilities(model, np.vstack((b, x)))


def active_groups(x, b, group):
    return np.unique(group[np.any(b != x, axis=0)])


def case_audit(model, x, b, group, d, caps, case_i, end, timing):
    active = active_groups(x, b, group)
    plans = [[[build_plan(method, active, int(cap), stream(case_i, k, j, r))
               for r in range(REPEATS)] for j, method in enumerate(METHODS)]
             for k, cap in enumerate(caps)]
    # Cache model calls across audit repetitions only. Each plan and its estimate
    # is identical to a standalone run with its own stream, up to floating point.
    all_masks = np.unique(np.concatenate([p.masks for row in plans for method in row for p in method]))
    vv = coalition_values(model, x, b, group, all_masks)
    shape = (len(caps), len(METHODS), REPEATS)
    phi = np.empty((*shape, d), dtype=np.float64)
    rank, n_masks, n_unique, exact = (np.empty(shape, dtype=dtype) for dtype in
                                     (np.int16, np.int16, np.int16, np.bool_))
    for k, row in enumerate(plans):
        for j, method in enumerate(row):
            for r, p in enumerate(method):
                v = vv[np.searchsorted(all_masks, p.masks)]
                phi[k, j, r], rank[k, j, r] = fit_plan(p, v, end, d)
                n_masks[k, j, r] = len(p.masks)
                n_unique[k, j, r] = len(np.unique(p.masks))
                exact[k, j, r] = p.method == 'exact'
    if np.max(np.abs(phi.sum(axis=-1) - (end[1] - end[0]))) > 5e-9:
        raise AssertionError('Efficiency check failed for approximate values')
    out = dict(phi=phi, rank=rank, n_masks=n_masks, n_unique=n_unique, exact_fallback=exact,
               n_active=len(active), audit_unique_masks=len(all_masks))
    if timing:
        shape = (len(caps), len(METHODS), TIMING_REPEATS)
        cpu_ms, wall_ms = (np.empty(shape, dtype=np.float64) for _ in range(2))
        rows = np.empty(shape, dtype=np.int32)
        timing_order = stream(case_i, 0, 0, 999, True).permutation(np.prod(shape))
        for i in timing_order:
            k, j, r = np.unravel_index(i, shape)
            cpu0, wall0 = time.process_time_ns(), time.perf_counter_ns()
            v0f = endpoints(model, x, b)
            end0 = (v0f[:-1].mean(), v0f[-1])
            p = build_plan(METHODS[j], active_groups(x, b, group), int(caps[k]),
                           stream(case_i, k, j, r, True))
            u, lookup = np.unique(p.masks, return_inverse=True)
            v = coalition_values(model, x, b, group, u)
            a, _ = fit_plan(p, v[lookup], end0, d)
            wall_ms[k, j, r] = (time.perf_counter_ns() - wall0) / 1e6
            cpu_ms[k, j, r] = (time.process_time_ns() - cpu0) / 1e6
            rows[k, j, r] = len(b) * (1 + len(u)) + 1
            # Verify a real standalone direct prediction and the one-run cache path.
            direct = coalition_values(model, x, b, group, p.masks)
            u_phi, _ = fit_plan(p, direct, end, d)
            if np.max(np.abs(a - u_phi)) > 5e-9:
                raise AssertionError('Timing fixture and direct-mask values differ')
        out.update(cpu_ms=cpu_ms, wall_ms=wall_ms, timing_rows=rows)
    return out


def metrics(y, pred):
    return dict(roc_auc=float(roc_auc_score(y, pred)),
                brier=float(brier_score_loss(y, pred)), log_loss=float(log_loss(y, pred)),
                accuracy=float(accuracy_score(y, pred >= .5)),
                balanced_accuracy=float(balanced_accuracy_score(y, pred >= .5)))


def run(dataset, model_name, raw, output, pilot=False):
    start = time.process_time()
    wall = time.perf_counter()
    data = prepare(raw, dataset)
    te, tr, group = data['te'], data['tr'], data['group']
    d = len(data['feature'])
    caps = 2 * (d - 1) * PATH_PAIRS
    b = data['b']
    panels = data['panels']
    pool = np.unique(np.concatenate([b, panels.ravel()]))
    b_pos = np.searchsorted(pool, b)
    panel_pos = np.searchsorted(pool, panels)
    output.mkdir(exist_ok=True, parents=True)
    target = output / f'{dataset}_{model_name}.npz'
    audit = data['audit'][:2] if pilot else data['audit']
    model = classifier(model_name)
    train_start = time.process_time()
    train_wall = time.perf_counter()
    with warnings.catch_warnings(record=True) as warn:
        warnings.simplefilter('always')
        model.fit(tr, data['y_fit'])
    fit_warn = [str(w.message) for w in warn]
    fit_sec = time.process_time() - train_start
    train_wall_sec = time.perf_counter() - train_wall
    if model_name == 'mlp':
        # Frozen fitted coefficients; evaluate the probability in float64 to
        # keep exhaustive and batched subsets numerically comparable.
        model.coefs_ = [a.astype(np.float64) for a in model.coefs_]
        model.intercepts_ = [a.astype(np.float64) for a in model.intercepts_]
        tr, te = tr.astype(np.float64), te.astype(np.float64)
    pred = probabilities(model, te)
    score = metrics(data['y_test'], pred)
    bg = tr[b]
    bp = tr[pool]
    exact_setup_start = time.process_time()
    forest = ForestReference(model, group, d, bp) if model_name == 'forest' else None
    exact_setup_sec = time.process_time() - exact_setup_start
    print(dataset, model_name, 'trained', score, 'fit CPU s', round(fit_sec, 3), 'warnings', fit_warn, flush=True)
    main = {}
    timing = {}
    reference = []
    panel_ref = []
    panel_base = []
    base = []
    ref_cpu_sec = []
    pool_prob = probabilities(model, bp)
    for i, idx in enumerate(audit):
        case_wall = time.perf_counter()
        x = te[idx]
        audit_panels = i < PANELS_N if not pilot else i == 0
        end = (pool_prob[b_pos].mean(), pred[idx])
        base.append(end[0])
        ref_start = time.process_time()
        loc = None if audit_panels else b_pos
        pairs = (forest.pairs(x, loc) if forest is not None else
                 exact_network_pairs(model, x, bp if audit_panels else bg, group, d))
        ref = (pairs[b_pos] if audit_panels else pairs).mean(axis=0)
        if abs(ref.sum() - (end[1] - end[0])) > 5e-9:
            raise AssertionError((dataset, model_name, 'reference efficiency', idx, ref.sum(), end))
        if audit_panels:
            refp = np.array([pairs[panel_pos[:, :s]].mean(axis=1) for s in PANEL_SIZES])
            bpv = np.array([pool_prob[panel_pos[:, :s]].mean(axis=1) for s in PANEL_SIZES])
            if np.max(np.abs(refp.sum(axis=-1) - (end[1] - bpv))) > 5e-9:
                raise AssertionError('Panel reference efficiency')
            panel_ref.append(refp)
            panel_base.append(bpv)
        reference.append(ref)
        ref_cpu_sec.append(time.process_time() - ref_start)
        with_timing = i < TIMING_CASES
        a = case_audit(model, x, bg, group, d, caps, i, end, with_timing)
        if with_timing:
            # Exact baseline on the same primary B (not the larger panel pool).
            c0, w0 = time.process_time_ns(), time.perf_counter_ns()
            _ = endpoints(model, x, bg)
            ref_timed = (forest.pairs(x, b_pos) if forest is not None else
                         exact_network_pairs(model, x, bg, group, d)).mean(axis=0)
            timing.setdefault('exact_wall_ms', []).append((time.perf_counter_ns() - w0) / 1e6)
            timing.setdefault('exact_cpu_ms', []).append((time.process_time_ns() - c0) / 1e6)
            if np.max(np.abs(ref_timed - ref)) > 5e-9:
                raise AssertionError('Exact timing path disagrees with reference')
        for key, val in a.items():
            (timing if key in ('wall_ms', 'cpu_ms', 'timing_rows') else main).setdefault(key, []).append(val)
        if i == 0 or (i + 1) % 16 == 0 or i + 1 == len(audit):
            print(dataset, model_name, 'case', i + 1, '/', len(audit), 'last wall s',
                  round(time.perf_counter() - case_wall, 3), 'job CPU s', round(time.process_time() - start, 3),
                  flush=True)
    meta = {k: v for k, v in data.items() if k.startswith(('n_', 'p_'))}
    meta.update(dataset=dataset, model=model_name, pilot=pilot, python=platform.python_version(),
                platform=platform.platform(), n_encoded=tr.shape[1], b_size=len(bg), n_audit=len(audit),
                model_parameters=model.get_params(), fit_warnings=fit_warn, model_metrics=score,
                train_cpu_sec=fit_sec, train_wall_sec=train_wall_sec, exact_setup_cpu_sec=exact_setup_sec,
                mlp_iterations=getattr(model, 'n_iter_', None),
                run_cpu_sec=time.process_time() - start, run_wall_sec=time.perf_counter() - wall)
    payload = dict(**{k: np.asarray(v) for k, v in {**main, **timing}.items()},
                   phi_ref=np.asarray(reference), phi_panel=np.asarray(panel_ref), base_panel=np.asarray(panel_base),
                   base=np.asarray(base), fx=pred[audit], y=data['y_test'][audit], row_id=data['test_id'][audit],
                   ref_cpu_sec=np.asarray(ref_cpu_sec), test_score=pred, test_y=data['y_test'],
                   test_row_id=data['test_id'], b_row_id=data['fit_id'][b],
                   fit_row_id=data['fit_id'], panel_row_id=data['fit_id'][panels], panel_sizes=PANEL_SIZES,
                   methods=np.array(METHODS), feature=data['feature'], caps=caps, pairs=PATH_PAIRS,
                   meta=json.dumps(meta, sort_keys=True))
    temp = target.with_suffix('.tmp.npz')
    np.savez_compressed(temp, **payload)
    temp.replace(target)
    print('Saved', target, 'run CPU s', round(meta['run_cpu_sec'], 3), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--dataset', choices=SOURCES, required=True)
    parser.add_argument('--model', choices=MODELS, required=True)
    parser.add_argument('--pilot', action='store_true', help='Two cases for profiling; never used by analysis.')
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        run(args.dataset, args.model, args.raw, args.out, args.pilot)


if __name__ == '__main__':
    main()
