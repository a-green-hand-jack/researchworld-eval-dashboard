"""Staged pilot/calibration/test runner. No test-scoring command in the pilot phase."""
import os
# Threading is part of the workload definition, not whatever BLAS default happens to be.
for variable in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[variable] = '1'
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
from time import perf_counter, process_time

import joblib
import numpy as np
import pandas as pd
from scipy.special import expit
from threadpoolctl import threadpool_limits

from data import load, seed
from estimators import METHODS, PAIRS, PRECISION, cap, explain, fraction, quantize, reason, timed_double
from models import FIT_SEED, MODELS, train
from oracle import Game, TreeTable, design, exact_from_values, exhaustive, fixture

PILOT_REPEATS = 2
PROXY_SEEDS = tuple(range(8))
EVAL_SEEDS = tuple(range(8, 16))
CAL_SEED = 20
FOCAL = ('acs', 'boost', 8, 'antithetic')
TOLS = (.01, .05)
ORACLE_ATOL = 1e-10  # failure gate; used alongside much tighter observed errors


def dump(obj, p):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix('.partial')
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False, default=convert)+'\n')
    tmp.replace(p)


def convert(o):
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def atomic_table(rows, p):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix('.partial')
    pd.DataFrame(rows).to_parquet(tmp, index=False, compression='zstd')
    tmp.replace(p)


def context(dataset, model, source, n_acs, probability=False, fit_cache=None, load_fit=False):
    x, y, ids, units, idx, info = load(dataset, source, n_acs)
    if load_fit:
        f, model_info = joblib.load(fit_cache)
    else:
        f, model_info = train(dataset, model, x[idx['fit']], y[idx['fit']])
        if fit_cache is not None:
            fit_cache.parent.mkdir(parents=True, exist_ok=True)
            partial = fit_cache.with_suffix('.partial')
            joblib.dump((f, model_info), partial, compress=3)
            partial.replace(fit_cache)
    if probability:
        assert model == 'boost' and dataset == 'acs'
        f = replace(f, scale_name='probability')
        model_info.update(f.setup(x[idx['fit']], y[idx['fit']]))
    t0 = perf_counter()
    table = TreeTable.from_predictor(f) if model in ('rf', 'boost') and not probability else None
    model_info['oracle_structure_setup_seconds'] = perf_counter()-t0
    return x, y, ids, units, idx, info, f, model_info, table


def score_seed(dataset, case, method, p, repeat):
    # When comparing two score scales or the two Kernel solvers, hold mask RNG fixed.
    return seed('sampler-v1', dataset, str(case), 'kernel' if method.startswith('kernel_') else method, p, repeat)


def checks(f, tree, x, bg, dataset):
    if tree is None:
        if f.model_name == 'boost':
            err = np.max(np.abs(f(x[:8]) - f.model.predict_proba(f.encoder(x[:8]))[:, 1]))
        else:
            err = np.max(np.abs(expit(f(x[:8])) - f.model.predict_proba(f.encoder(x[:8]))[:, 1]))
        assert err < ORACLE_ATOL
        # Compare all coordinates to a direct factorial-weighted subset sum.
        errors = []
        for a in x[:4]:
            g = Game(f, a, bg)
            ms = np.arange(1 << g.d)
            vals = g.evaluate(ms)
            phi = exact_from_values(vals)
            # Exact linear combination of v(S) with sign depending on membership.
            from math import comb
            z = design(ms, g.d)
            size = z.sum(1)
            w = np.array([1/(g.d*comb(g.d-1, k)) for k in range(g.d)])
            in_weight = w[np.maximum(size-1, 0)]
            out_weight = w[np.minimum(size, g.d-1)]
            other = (np.where(z, in_weight[:, None], -out_weight[:, None]).T @ vals)
            errors.append(np.max(np.abs(other-phi)))
        assert max(errors) < ORACLE_ATOL
        return {'predictor_prob_reconstruction_max_abs': float(err), 'enumeration_coordinate_cases': 4,
                'enumeration_coordinate_max_abs': max(errors)}
    rng = np.random.default_rng(seed('oracle-real-check', dataset))
    errors = {'foreground': [], 'background': [], 'hybrid_row': [], 'coalition_mean': [], 'coordinates': [], 'local_accuracy': []}
    checks_n = 8
    d = len(x[0])
    for i, a in enumerate(x[:checks_n]):
        # 'German reduced' holds omitted x/b fields at foreground, so their exact
        # contributions are zero. ACS uses all 10 original fields, unmodified B.
        dim = d if dataset == 'acs' else 8
        active = np.arange(d) if dim == d else np.sort(rng.choice(d, dim, replace=False))
        keep = np.setdiff1d(np.arange(d), active)
        b = bg.copy()
        b[:, keep] = a[keep]
        aa = f.encoder(a.reshape(1, -1))
        bb = f.encoder(b)
        np.testing.assert_array_equal(aa, f.encoder.transformer.transform(a.reshape(1, -1)))
        m = design(np.arange(1 << dim), dim)
        v, oracle_v = [], []
        for lo in range(0, len(m), 64):
            masks = np.zeros((len(m[lo:lo+64]), d), dtype=np.bool_)
            masks[:, active] = m[lo:lo+64]
            h = np.where(masks[:, None, :], a[None, None, :], b[None, :, :]).reshape(-1, d)
            henc = f.encoder(h)
            hrec = np.where(masks[:, None, f.encoder.group], aa[None, :, :], bb[None, :, :]).reshape(henc.shape)
            np.testing.assert_array_equal(henc, hrec)  # commutes for field-local preprocessing
            if i == 0:
                np.testing.assert_array_equal(henc, f.encoder.transformer.transform(h))
            official = f.score_encoded(henc)
            reconstructed = tree.reconstruct(hrec)
            errors['hybrid_row'].append(np.max(np.abs(official-reconstructed)))
            v.extend(official.reshape(-1, len(b)).mean(1))
            oracle_v.extend(reconstructed.reshape(-1, len(b)).mean(1))
        v, oracle_v = np.array(v), np.array(oracle_v)
        errors['coalition_mean'].append(np.max(np.abs(v-oracle_v)))
        errors['foreground'].append(np.max(np.abs(f(a.reshape(1, -1)) - tree.reconstruct(aa))))
        errors['background'].append(np.max(np.abs(f(bg) - tree.reconstruct(f.encoder(bg)))))
        want = np.zeros(d)
        want[active] = exact_from_values(v)
        got = tree.exact_encoded(aa[0], bb)
        errors['coordinates'].append(np.max(np.abs(want-got)))
        phi, v0, v1, _ = tree.exact(f, a, bg)
        errors['local_accuracy'].append(abs(phi.sum()-(v1-v0)))
    errors = {k: float(max(v)) for k, v in errors.items()}
    assert max(errors.values()) <= ORACLE_ATOL, errors
    return {'enumeration_coordinate_cases': checks_n, 'enumeration_varying_fields': dim,
            'hybrid_rows_per_case': (1 << dim)*len(bg), 'max_abs': errors, 'all_pass_atol': ORACLE_ATOL}


def reference(f, tree, a, bg):
    start, cpu = perf_counter(), process_time()
    if tree is not None:
        exact, v0, v1, rows = tree.exact(f, a, bg)
        route = 'grouped_leaf'
    else:
        exact, v0, v1, rows = exhaustive(f, a, bg)
        route = 'exhaustive'
    z = {'reference_route': route, 'wall_ms': 1e3*(perf_counter()-start), 'cpu_ms': 1e3*(process_time()-cpu),
         'predictor_rows': rows, 'reference': exact.tolist(), 'v0': float(v0), 'v1': float(v1),
         'additivity_abs': float(abs(exact.sum()-(v1-v0)))}
    assert z['additivity_abs'] <= ORACLE_ATOL
    return exact, z


def performance_sample(f, tree, a, bg, ds, case):
    # Warm each API and method before any request timings (imports, numba, etc.).
    reference(f, tree, a, bg)
    for method in METHODS:
        for p in PAIRS:
            ph, _, z = explain(f, a, bg, method, p, score_seed(ds, case, method, p, -1))
            assert ph is not None, (method, z)


def pilot(args):
    dataset, model = args.dataset, args.model
    stem = f'{dataset}_{model}' + ('_probability' if args.probability else '')
    x, y, ids, units, idx, info, f, mi, tree = context(dataset, model, args.source, args.n_acs, args.probability)
    pi, bg = x[idx['pilot']], x[idx['background']]
    fixture()
    cc = checks(f, tree, pi, bg, dataset)
    performance_sample(f, tree, pi[0], bg, dataset, ids[idx['pilot'][0]])
    if tree is not None and dataset == 'acs':
        # Although the main oracle uses the fast grouped-tree route, time the
        # equivalent model-agnostic exhaustive route separately on pilot cases.
        alt = []
        for a in pi[:8]:
            _, z = reference(f, None, a, bg)
            alt.append(z['wall_ms'])
        cc['exhaustive_exact_alternative_ms'] = alt
    rows, exact_timing, doubles = [], [], []
    for j in idx['pilot']:
        _, rr = reference(f, tree, x[j], bg)
        exact_timing.append({'case': ids[j], **rr})
        all_settings = [(m, p) for m in METHODS for p in PAIRS]
        if args.probability:
            all_settings = [('antithetic', 8)]
        for r in range(PILOT_REPEATS):
            rng = np.random.default_rng(seed('pilot-timing-order', dataset, ids[j], r))
            for i in rng.permutation(len(all_settings)):
                method, p = all_settings[i]
                _, _, z = explain(f, x[j], bg, method, p, score_seed(dataset, ids[j], method, p, -2-r))
                row = dict(dataset=dataset, model=model, case=str(ids[j]), repeat=r, method=method, p=p, **z)
                rows.append(row)
        if not args.probability:
            for p in PAIRS:
                pair = tuple(score_seed(dataset, ids[j], 'antithetic', p, -20-r) for r in range(2))
                for reuse in (False, True):
                    q, rs, millis, _ = timed_double(f, x[j], bg, p, pair, reuse)
                    doubles.append(dict(case=str(ids[j]), p=p, endpoints_shared=reuse, booked_masks=q,
                                        predictor_rows=rs, wall_ms=millis))
    print(stem, {k: int(v) for k, v in info['counts'].items()}, cc, flush=True)
    dump({'study_cell': stem, 'stage': 'pilot', 'created_utc': datetime.now(timezone.utc).isoformat(),
          'data': info, 'background_ids': ids[idx['background']], 'train_metrics': f.metrics(x[idx['fit']], y[idx['fit']]),
          'model': mi, 'checks': cc, 'timing': rows, 'timing_exact': exact_timing, 'timing_double': doubles},
         args.output / 'pilot' / f'{stem}.json')


def endpoint(phi, ref):
    target, target_unsigned, _ = reason(ref)
    loss = {'failure_to_deliver': phi is None, 'wrong_signed': False, 'wrong_unsigned': False,
            'right_tol_01': False, 'right_tol_05': False, 'signed': None, 'unsigned': None}
    if phi is None:
        return loss | {'failure_to_deliver': True}
    signed, unsigned, order = reason(phi)
    diff = np.abs(phi-ref)
    return loss | {'signed': signed, 'unsigned': unsigned, 'wrong_signed': signed != target,
                   'wrong_unsigned': unsigned != target_unsigned, 'failure_to_deliver': signed != target,
                   'top1_signed_correct': (order[0] == reason(ref)[2][0] and
                                            np.sign(quantize(phi[order[0]])) == np.sign(quantize(ref[order[0]]))),
                   'l1': float(diff.sum()), 'linf': float(diff.max()), 'vector_l2': float(np.linalg.norm(diff)),
                   'norm_l1': float(diff.sum()/np.abs(ref).sum()) if np.abs(ref).sum() > PRECISION else None,
                   'estimate_boundary_tie': bool(np.abs(quantize(phi[order[2]])) == np.abs(quantize(phi[order[3]]))),
                   'estimate_selected_zero': bool(np.any(quantize(phi[order[:3]]) == 0))}


def run(args):
    dataset, model, stage = args.dataset, args.model, args.stage
    stem = f'{dataset}_{model}' + ('_probability' if args.probability else '')
    lock = json.loads(args.lock.read_text())
    assert lock['authority'] == 'pre-test-development-only' and lock['version'] == 1
    assert lock['pilot_checks_passed'] and lock['nstudy_acs'] == args.n_acs
    assert tuple(lock['proxy_seeds']) == PROXY_SEEDS and tuple(lock['eval_seeds']) == EVAL_SEEDS
    calibration_path = args.output / 'calibration_lock.json'
    if stage == 'test':
        calibration = json.loads(calibration_path.read_text())
        expected = hashlib.sha256(args.lock.read_bytes()).hexdigest()
        assert calibration['experiment_lock_sha256'] == expected
    fit_cache = args.output / 'fit' / f'{dataset}_{model}.joblib'
    if stage == 'test':
        assert calibration['fit_sha256'][f'{dataset}_{model}'] == hashlib.sha256(fit_cache.read_bytes()).hexdigest()
    x, y, ids, units, idx, info, f, mi, tree = context(dataset, model, args.source, args.n_acs, args.probability,
                                                     fit_cache, load_fit=stage=='test')
    bg = x[idx['background']]
    performance_sample(f, tree, x[idx['pilot'][0]], bg, dataset, ids[idx['pilot'][0]])
    requested = idx[stage]
    if args.probability:
        if stage != 'test':
            raise ValueError('score-scale sensitivity is only run in test')
        requested = sorted(requested, key=lambda j: seed('score-scale-test', dataset, str(units[j])))[:128]
    reps = (CAL_SEED,) if stage == 'cal' else PROXY_SEEDS + EVAL_SEEDS
    all_settings = [('antithetic', p) for p in PAIRS] if stage == 'cal' else [(m, p) for m in METHODS for p in PAIRS]
    if args.probability:
        all_settings = [('antithetic', 8)]
    outcomes, case_rows, pairs_rows, double_rows = [], [], [], []
    wall, cpu = perf_counter(), process_time()
    mine = list(enumerate(requested))[args.shard_index::args.shards]
    for local_i, (i, j) in enumerate(mine):
        case, unit = str(ids[j]), str(units[j])
        a = x[j]
        exact, z = reference(f, None if dataset == 'acs' else tree, a, bg)
        if dataset == 'acs' and tree is not None:
            group_exact, group_info = reference(f, tree, a, bg)
            err = float(np.max(np.abs(group_exact-exact)))
            assert err <= ORACLE_ATOL, (case, err)
            z.update(grouped_leaf_ms=group_info['wall_ms'], grouped_leaf_cpu_ms=group_info['cpu_ms'],
                     grouped_leaf_coordinate_max_abs=err)
        target, target_unsigned, order = reason(exact)
        a3, a4 = np.abs(exact[order[2:4]])
        just = quantize(exact)
        case_rows.append({'case': case, 'unit': unit, 'dataset': dataset, 'model': model, 'scale': f.scale_name,
                          'y': y[j], 'exact_signed': target, 'exact_unsigned': target_unsigned,
                          'boundary_mag_gap': float(a3-a4), 'true_margin': float(max(0., min((a3-a4)/2, a3))),
                          'textbook_tie_abs_1e12': np.abs(just[order[2]]) == np.abs(just[order[3]]),
                          'binary_float_exact_tie': a3 == a4, 'selected_zero': bool(np.any(just[order[:3]] == 0)),
                          'exact_selected_min_mag': a3, 'sqrt_phi_norm': np.linalg.norm(exact),
                          'tol_scale': mi['tolerance_scale'], **z})
        for r in reps:
            rng = np.random.default_rng(seed('main-timing-order', dataset, case, r))
            for k in rng.permutation(len(all_settings)):
                method, p = all_settings[k]
                ss = score_seed(dataset, case, method, p, r)
                phi, pair, z = explain(f, a, bg, method, p, ss)
                meta = dict(dataset=dataset, model=model, scale=f.scale_name, case=case, unit=unit,
                            method=method, p=p, repeat=r, seed=str(ss))
                v = endpoint(phi, exact)
                if phi is not None:
                    for tol, label in zip(TOLS, ('right_tol_01', 'right_tol_05')):
                        v[label] = fraction(v['signed'], v['unsigned'], target, target_unsigned, exact, tol*mi['tolerance_scale'])
                outcomes.append({**meta, **z, **v, 'emittable': phi is not None,
                                 'phi': phi.tolist() if phi is not None else None})
                if pair is not None:
                    # Preserve all independent draws so gates and variances can be audited.
                    pairs_rows.append(meta | {'pairs': pair.astype(np.float64).tolist()})
        if stage == 'test' and not args.probability and i < 32:
            for p in PAIRS:
                ss = tuple(score_seed(dataset, case, 'antithetic', p, r) for r in EVAL_SEEDS[:2])
                for shared in (False, True):
                    q, rs, ms, agree = timed_double(f, a, bg, p, ss, shared)
                    double_rows.append(dict(case=case, p=p, endpoints_shared=shared, booked_masks=q,
                                            predictor_rows=rs, wall_ms=ms, agrees=agree))
        if (local_i+1) % 25 == 0:
            print(f'{stem} {stage} {args.shard_index}/{args.shards}: {local_i+1}/{len(mine)} wall {perf_counter()-wall:.1f}s', flush=True)
    dst = args.output / stage
    if args.shards > 1:
        dst = dst / 'shards' / str(args.shard_index)
    atomic_table(outcomes, dst / f'{stem}_runs.parquet')
    atomic_table(case_rows, dst / f'{stem}_case.parquet')
    atomic_table(pairs_rows, dst / f'{stem}_pair_vectors.parquet')
    if double_rows:
        atomic_table(double_rows, dst / f'{stem}_double_timing.parquet')
    timings = {'wall_seconds_compute_and_io': perf_counter()-wall, 'cpu_seconds_compute_and_io': process_time()-cpu}
    dump({'cell': stem, 'data': info, 'model': mi, 'performance': f.metrics(x[requested], y[requested]),
          'requested_cases': len(requested), 'shard_cases': len(mine), 'total_requests': len(outcomes),
          'shard_count': args.shards, 'shard_index': args.shard_index, 'study_run_seconds': timings,
          'background_ids': ids[idx['background']], 'study_lock_sha256': hashlib.sha256(args.lock.read_bytes()).hexdigest(),
          'fit_sha256': hashlib.sha256(fit_cache.read_bytes()).hexdigest()},
         dst / f'{stem}_model.json')
    if not args.probability:
        # ID/split membership and background position sufficient to independently rebuild all cases.
        for k, vv in idx.items():
            if stage == 'cal' and k == 'test':
                continue
            if model == 'rf' and args.shard_index == 0:
                atomic_table([dict(case=str(ids[jj]), unit=str(units[jj]), source_eligible_index=int(jj),
                                   position=rank, split=k) for rank, jj in enumerate(vv)],
                             dst / f'{dataset}_{k}_membership.parquet')
    print(stem, stage, timings, flush=True)


def cli():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('stage', choices=['pilot', 'cal', 'test'])
    ap.add_argument('dataset', choices=MODELS)
    ap.add_argument('model', choices=FIT_SEED)
    ap.add_argument('--source', required=True, type=Path)
    ap.add_argument('--output', required=True, type=Path)
    ap.add_argument('--lock', type=Path)
    ap.add_argument('--n-acs', type=int, default=640)
    ap.add_argument('--probability', action='store_true')
    ap.add_argument('--shards', type=int, default=1)
    ap.add_argument('--shard-index', type=int, default=0)
    args = ap.parse_args()
    assert 0 <= args.shard_index < args.shards and (args.stage == 'test' or args.shards == 1)
    assert args.model in MODELS[args.dataset]
    assert args.stage == 'pilot' or args.lock is not None
    with threadpool_limits(1):
        pilot(args) if args.stage == 'pilot' else run(args)


if __name__ == '__main__':
    cli()
