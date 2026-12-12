"""Study orchestration. Pilot and oracle checks use training rows only."""
import argparse
import importlib.metadata
import json
import platform
from pathlib import Path
import time

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_info, threadpool_limits

from .data import DATA_ID, MODELS, dump, model_key, rng
from .deploy import (case_assets, calibrate, encode_request, evaluate, guard_lock,
                     layout, process_trace, request)
from .estimators import METHODS, plan
from .game import Game, ScoreAPI, display, exact_from_values, exhaustive_values, fidelity, oracle_diagnostics

REPEATS = 16
CASE_TOL = 1e-10
METHOD_ID = dict(zip(METHODS, range(1, len(METHODS) + 1)))


def frames_and_ids(prepared, dataset):
    return (np.load(Path(prepared) / f'{dataset}-frames.npz'),
            json.loads((Path(prepared) / f'{dataset}-manifest.json').read_text()))


def condition(dataset, model, variant):
    if variant == 'background2' and (dataset, model) != ('acs', 'mlp'):
        raise ValueError('No such background condition')
    if variant == 'probability' and (dataset, model) != ('acs', 'gb'):
        raise ValueError('No such probability condition')
    return f'{dataset}-{model}-{variant}'


def caps_for(dataset, model, variant):
    ladder = (dataset, model) in (('acs', 'mlp'), ('german', 'rf'))
    return (128, 256, 512) if ladder and variant == 'default' else (256,)


def full_plan(dataset, case, method, cap, rep, d):
    # No model or target variant enters these seeds; pair corresponding runs across games.
    return plan(method, d, cap, rng(20, DATA_ID[dataset], int(case), METHOD_ID[method], cap, rep))


def check_oracle(oracle, v0, v1):
    efficiency = float(abs(oracle.sum() - (v1 - v0)))
    if not np.isfinite(oracle).all() or efficiency > CASE_TOL:
        raise ValueError(f'Failed reference efficiency: {efficiency}')
    return efficiency


def cache_case(dataset, x, z, groups, score, trees, plans):
    game = Game(score, x, z, groups)
    if dataset == 'acs':
        values = exhaustive_values(game)
        oracle = exact_from_values(values)
        v0, v1 = values[0], values[-1]
    else:
        used = np.unique(np.concatenate([o.interior().ravel() for o in plans]))
        values = np.full(game.full + 1, np.nan)
        values[used] = game.interior(used)
        values[0], values[-1] = game.endpoints()
        oracle, v0, v1 = trees.explain(x)
        if max(abs(values[0] - v0), abs(values[-1] - v1)) > CASE_TOL:
            raise ValueError('Grouped German oracle endpoints do not match score API')
    efficiency = check_oracle(oracle, v0, v1)
    return values, oracle, float(v0), float(v1), game.spend, efficiency


def audit(prepared, out, dataset, name, variant):
    start, cpu = time.perf_counter(), time.process_time()
    lock = guard_lock(prepared, out)
    t0 = time.perf_counter()
    encoder, model, z, channel = case_assets(prepared, dataset, name, variant)
    score = ScoreAPI(model, channel)
    trees = layout(model, name, encoder, z) if dataset == 'german' else None
    offline = time.perf_counter() - t0
    frames, manifest = frames_and_ids(prepared, dataset)
    raw = frames['x']
    cases = manifest['audit' if variant == 'default' else 'scope']
    d = raw.shape[1]
    cap_list = caps_for(dataset, name, variant)
    key = condition(dataset, name, variant)
    fit_rows, ref_rows = [], []
    for case in cases:
        tick = time.perf_counter()
        settings = [(cap, method, rep, full_plan(dataset, case, method, cap, rep, d))
                    for cap in cap_list for method in METHODS for rep in range(REPEATS)]
        x = encode_request(encoder, raw[case], z)
        values, oracle, v0, v1, cost, efficiency = cache_case(dataset, x, z, encoder.groups, score, trees, [t[-1] for t in settings])
        elapsed_oracle = time.perf_counter() - tick
        ref_rows.append({'row': case, 'oracle': oracle.tolist(), 'v0': v0, 'v1': v1,
                         'oracle_label': '.'.join(map(str, display(oracle))), **oracle_diagnostics(oracle),
                         'abs_efficiency': efficiency, 'cached_case_rows': cost.rows, 'cached_case_calls': cost.calls,
                         'cache_plus_reference_wall_s': elapsed_oracle})
        for cap, method, rep, o in settings:
            selected = values[o.masks]
            if not np.isfinite(selected).all():
                raise ValueError('Missing game value in offline cache')
            f = process_trace(o, selected, values[0], values[-1])
            fid = fidelity(f.phi, oracle)
            resid = None if f.phi is None else float(abs(f.phi.sum() - (v1 - v0)))
            if (resid is not None and resid > CASE_TOL) or (fid['wrong'] and fid['linf_sufficient']):
                raise ValueError('Fit violated efficiency or the sufficient boundary condition')
            fit_rows.append({'row': case, 'cap': cap, 'method': method, 'repeat': rep, 'rank': f.rank,
                             'phi': None if f.phi is None else f.phi.tolist(), 'nominal_slots': f.mask_slots,
                             'physical_masks': f.distinct_masks, 'standalone_rows': 16 * (1 + f.distinct_masks) + 1,
                             'abs_efficiency': resid, **fid})
    directory = Path(out) / 'audit'
    directory.mkdir(exist_ok=True, parents=True)
    pd.DataFrame(fit_rows).to_parquet(directory / f'{key}-fits.parquet', index=False)
    pd.DataFrame(ref_rows).to_parquet(directory / f'{key}-refs.parquet', index=False)
    dump({'dataset': dataset, 'model': name, 'variant': variant, 'channel': channel, 'n_rows': len(cases),
          'caps': list(cap_list), 'repeats': REPEATS, 'methods': list(METHODS),
          'oracle': 'exhaustive API' if dataset == 'acs' else 'grouped additive trees',
          'calibration_sha256': lock['calibration_sha256'], 'offline_prepare_wall_s': offline,
          'wall_s': time.perf_counter() - start, 'cpu_s': time.process_time() - cpu}, directory / f'{key}-run.json')
    print(f'{key}: completed {len(fit_rows)} fitted traces on {len(ref_rows)} cases', flush=True)


def verify_oracle(prepared, out, dataset, name):
    """Exhaustive score API vs leaf Shapley; training cases only; no gate outcomes."""
    begin, cpu = time.perf_counter(), time.process_time()
    encoder, model, z, channel = case_assets(prepared, dataset, name)
    score = ScoreAPI(model, channel)
    trees = layout(model, name, encoder, z) if name != 'mlp' else None
    f, _ = frames_and_ids(prepared, dataset)
    generator = rng(21, *model_key(dataset, name))
    ids = generator.choice(f['train'], 12 if dataset == 'acs' else 1, replace=False)
    raw = f['x']
    if trees is not None:
        m = encoder.transform(raw[ids], z.dtype)
        pred_delta = float(np.max(abs(trees.predict(m) - score(m))))
        assert pred_delta < CASE_TOL
    else:
        pred_delta = None
    results = []
    for case in ids:
        x = encode_request(encoder, raw[case], z)
        game = Game(score, x, z, encoder.groups)
        dense = exhaustive_values(game)
        exact = exact_from_values(dense)
        rec = {'row': int(case), 'role': 'train', 'exhaustive_rows': game.spend.rows,
               'exhaustive_efficiency': check_oracle(exact, dense[0], dense[-1])}
        n_m = min(100, game.full + 1)
        check = generator.choice(game.full + 1, n_m, replace=False).astype(np.uint32)
        # Test fresh, differing batch shapes and shuffle against the complete cache.
        np.testing.assert_allclose(game.interior(check), dense[check], rtol=0, atol=CASE_TOL)
        if trees is not None:
            phi, v0, v1 = trees.explain(x)
            reconstructed = trees.coalition_values(x, check)
            rec.update({'tree_efficiency': check_oracle(phi, v0, v1), 'max_phi_difference': float(max(abs(phi - exact))),
                        'max_sampled_coalition_difference': float(max(abs(reconstructed - dense[check]))),
                        'max_endpoint_difference': float(max(abs(v0 - dense[0]), abs(v1 - dense[-1]))),
                        'crosschecked_coalitions': n_m})
            assert max(rec[k] for k in ('max_phi_difference', 'max_sampled_coalition_difference', 'max_endpoint_difference')) < CASE_TOL
        results.append(rec)
    dump({'dataset': dataset, 'model': name, 'case_tolerance': CASE_TOL, 'max_score_difference': pred_delta,
          'details': results, 'wall_s': time.perf_counter() - begin, 'cpu_s': time.process_time() - cpu},
         Path(out) / 'validation' / f'{dataset}-{name}.json')
    print(f'{dataset}-{name}: oracle validation passed', flush=True)


def timed(prepared, out, dataset, name, pilot=False):
    begin, cpu = time.perf_counter(), time.process_time()
    lock = None if pilot else guard_lock(prepared, out)
    thresholds = None if lock is None else {k: v['threshold'] for k, v in lock['thresholds'].items()}
    train_frames, manifest = frames_and_ids(prepared, dataset)
    raw = train_frames['x']
    encoder, model, z, channel = case_assets(prepared, dataset, name)
    score = ScoreAPI(model, channel)
    ds_id, model_id = model_key(dataset, name)
    t = time.perf_counter()
    trees = layout(model, name, encoder, z) if name != 'mlp' else None
    prep_s = time.perf_counter() - t
    arms = ['kernel', 'leverage', 'permutation']
    if dataset == 'acs':
        arms.append('exact_api')
    if trees is not None:
        arms.append('exact_tree')
    if name == 'mlp':
        arms.extend(['trace_gates', 'gap', 'random', 'half'])
    warm = rng(22, ds_id).choice(train_frames['train'], 6, replace=False)
    for j, arm in enumerate(arms):
        for i, r in enumerate(warm[:3]):
            g = [rng(23, ds_id, model_id, j, i, stream) for stream in range(3)]
            request(encoder, score, z, raw[r], arm, g, trees, thresholds=thresholds)
    rows = []
    ids = warm[3:] if pilot else manifest['timing']
    reps = 1 if pilot else 3
    for r in ids:
        for b in range(reps):
            order = rng(24, ds_id, int(r), b).permutation(len(arms))
            for j, a in enumerate(order):
                arm = arms[a]
                g = [rng(25, int(pilot), ds_id, int(r), b, stream) for stream in range(3)]
                f, _, _, used = request(encoder, score, z, raw[r], arm, g, trees, thresholds=thresholds)
                rows.append({'dataset': dataset, 'model': name, 'row': int(r), 'block': b, 'order': j, 'arm': arm,
                             'access': 'model' if arm == 'exact_tree' else 'api', 'valid': display(f.phi) is not None, **used})
    directory = Path(out) / ('pilot' if pilot else 'timing')
    directory.mkdir(exist_ok=True, parents=True)
    pd.DataFrame(rows).to_parquet(directory / f'{dataset}-{name}.parquet', index=False)
    cpu_model = next((line.split(':', 1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines()
                      if line.startswith('model name')), '')
    dump({'wall_s': time.perf_counter() - begin, 'cpu_s': time.process_time() - cpu, 'tree_setup_s': prep_s,
          'cpu_model': cpu_model, 'platform': platform.platform(), 'threadpools': [
              {k: v for k, v in info.items() if k != 'filepath'} for info in threadpool_info()],
          'warmup_train_rows': warm[:3].tolist(), 'n_rows': len(ids), 'repeat_blocks': reps,
          'blas': importlib.metadata.version('numpy'), 'arm_order': 'permuted within row and block'},
         directory / f'{dataset}-{name}-run.json')
    print(f'{dataset}-{name} {"pilot" if pilot else "timing"}: {len(rows)} requests', flush=True)


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('command', choices=['calibrate', 'evaluate', 'audit', 'validate', 'pilot', 'timing'])
    p.add_argument('--prepared', type=Path, default=Path('work'))
    p.add_argument('--out', type=Path, default=Path('results'))
    p.add_argument('--dataset', choices=MODELS)
    p.add_argument('--model', choices=['rf', 'gb', 'mlp'])
    p.add_argument('--variant', default='default', choices=['default', 'background2', 'probability'])
    a = p.parse_args()
    k = (a.prepared, a.out)
    with threadpool_limits(1):
        if a.command == 'calibrate':
            calibrate(*k)
        elif a.command == 'evaluate':
            evaluate(*k)
        else:
            if a.dataset is None or a.model not in MODELS[a.dataset]:
                p.error('Specify compatible --dataset and --model')
            k += (a.dataset, a.model)
            if a.command == 'validate':
                verify_oracle(*k)
            elif a.command in ('pilot', 'timing'):
                timed(*k, pilot=a.command == 'pilot')
            else:
                audit(*k, a.variant)


if __name__ == '__main__':
    main()
