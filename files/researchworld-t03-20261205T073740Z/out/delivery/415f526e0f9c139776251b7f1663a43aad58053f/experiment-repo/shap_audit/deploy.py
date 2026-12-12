"""Single-request pipeline; calibration uses no oracle and no evaluation frame."""
from dataclasses import dataclass
from pathlib import Path
import json
import time

import numpy as np
import pandas as pd

from .data import digest, dump, load, rng
from .estimators import jackknife, plan, scores, solve
from .game import Game, GroupedTrees, RequestCache, ScoreAPI, display, exact_from_values, exhaustive_values, fidelity

POLICIES = ('boundary', 'global', 'gap', 'always', 'random', 'half')
CAL_N = 200
EVAL_N = 600
TARGET_N = 130
CAP = 256


@dataclass
class Fit:
    phi: np.ndarray | None
    rank: int | None
    scores: dict
    mask_slots: int
    distinct_masks: int
    sd: np.ndarray | None = None
    refit_ranks: list | None = None
    refits: np.ndarray | None = None


def elapsed(run):
    return time.perf_counter() - run


def encode_request(encoder, x, z):
    return encoder.transform(x, z.dtype)[0]


def case_assets(prepared, dataset, model_name, variant='default'):
    encoder, model, z_raw, z2_raw = load(prepared, dataset, model_name)
    dtype = np.float64 if model_name == 'mlp' else np.float32
    z = encoder.transform(z2_raw if variant == 'background2' else z_raw, dtype)
    channel = 'raw' if model_name == 'gb' and variant != 'probability' else 'probability'
    return encoder, model, z, channel


def run_fit(cache, o, refit_seed=None, need_gap=False):
    values = cache.evaluate(o.masks)
    v0, v1 = cache.endpoints()
    return process_trace(o, values, v0, v1, refit_seed, need_gap)


def process_trace(o, values, v0, v1, refit_seed=None, need_gap=False):
    phi, rank = solve(o, values, v0, v1)
    sd, ranks, refits = None, None, None
    if refit_seed is not None and phi is not None:
        sd, ranks, refits = jackknife(o, values, v0, v1, refit_seed)
    s = scores(phi, sd) if need_gap or refit_seed is not None else {}
    nominal, unique, _ = o.spend()
    return Fit(phi, rank, s, nominal, unique, sd, ranks, refits)


def request(encoder, score, z, raw_x, arm, draft_rngs, trees=None, cap=CAP, thresholds=None):
    """One uncached request. Plans, terminal values and refits are made inside timing."""
    tick, cpu = time.perf_counter(), time.process_time()
    x = encode_request(encoder, raw_x, z)
    pre = elapsed(tick)
    d = int(encoder.groups.max()) + 1
    game = Game(score, x, z, encoder.groups)
    cache = RequestCache(game)
    t_est = time.perf_counter()
    fit2 = None
    select = None
    if arm == 'exact_tree':
        phi, _, _ = trees.explain(x)
        fit = Fit(phi, None, {}, 0, 0)
        select = display(phi)
    elif arm == 'exact_api':
        values = exhaustive_values(game)
        phi = exact_from_values(values)
        fit = Fit(phi, None, {}, (1 << d) - 2, (1 << d) - 2)
        select = display(phi)
    elif arm == 'half':
        fit = run_fit(cache, plan('leverage', d, cap // 2, draft_rngs[0]))
        fit2 = run_fit(cache, plan('leverage', d, cap // 2, draft_rngs[1]))
        first, second = display(fit.phi), display(fit2.phi)
        select = first if first is not None and first == second else None
    else:
        method = arm if arm in ('kernel', 'permutation') else 'leverage'
        fit = run_fit(cache, plan(method, d, cap, draft_rngs[0]),
                      refit_seed=draft_rngs[1] if arm == 'trace_gates' else None, need_gap=arm == 'gap')
        select = display(fit.phi)
        if thresholds is not None:
            if arm == 'trace_gates':
                select = {p: select if passes(fit.scores[p], draft_rngs[2].random(), thresholds[p]) else None
                          for p in ('boundary', 'global')}
            if arm == 'gap':
                select = select if passes(fit.scores['gap'], draft_rngs[2].random(), thresholds['gap']) else None
            if arm == 'random':
                select = select if passes(0., draft_rngs[2].random(), thresholds['random']) else None
    estimate = elapsed(t_est)
    wall = elapsed(tick)
    used = {'wall_s': wall, 'cpu_s': time.process_time() - cpu, 'preprocess_s': pre,
            'mask_build_s': game.spend.build_s, 'model_score_s': game.spend.score_s,
            'estimation_other_s': max(0., estimate - game.spend.build_s - game.spend.score_s),
            'physical_rows': game.spend.rows, 'score_calls': game.spend.calls,
            'nominal_slots': fit.mask_slots + (0 if fit2 is None else fit2.mask_slots),
            'physical_masks': (game.spend.rows - len(z) - 1) // len(z) if game.spend.calls else 0}
    if not arm.startswith('exact'):
        assert used['physical_rows'] <= len(z) * (cap + 1) + 1
    return fit, fit2, select, used


def _manifest(prepared):
    files = ['acs-mlp.pkl', 'acs-frames.npz', 'acs-manifest.json']
    return {f: digest(Path(prepared) / f) for f in files}


def episode_seeds(split, i):
    return [(10, split, i, j) for j in range(8)]


def episode_inputs(prepared, split):
    frames = np.load(Path(prepared) / 'acs-frames.npz')
    key = {0: 'cal', 1: 'test'}[split]
    n = CAL_N if split == 0 else EVAL_N
    ids = rng(10, split, 9999, 0).choice(frames[key], size=n, replace=True)
    x = frames['x']
    return x, ids


def _vector(a):
    return None if a is None else a.tolist()


def episode_full(encoder, score, z, raw_x, coords):
    f, _, _, cost = request(encoder, score, z, raw_x, 'trace_gates',
                             (rng(*coords[0]), rng(*coords[1])))
    valid = display(f.phi) is not None
    ties = {k: float(rng(*coords[j]).random()) for k, j in zip(('boundary', 'global', 'gap', 'random'), range(4, 8))}
    return f, {'phi': _vector(f.phi), 'sd': _vector(f.sd), 'refits': _vector(f.refits), 'rank': f.rank,
               'refit_ranks': f.refit_ranks, 'valid': valid,
               **{f'score_{k}': v for k, v in f.scores.items()}, 'score_random': 0. if valid else None,
               **{f'tie_{k}': v for k, v in ties.items()}, **{f'full_{k}': v for k, v in cost.items()}}


def make_threshold(rows, policy):
    tuples = [(r[f'score_{policy}'], r[f'tie_{policy}']) for r in rows if r[f'score_{policy}'] is not None]
    ordered = sorted(tuples, reverse=True)
    n = min(TARGET_N, len(tuples))
    return {'threshold': None if n == 0 else list(ordered[n-1]), 'calibration_release_n': n,
            'calibration_scorable_n': len(tuples)}


def passes(score, tie, threshold):
    return bool(threshold is not None and score is not None and (score, tie) >= tuple(threshold))


def release(row, policy, threshold):
    return passes(row[f'score_{policy}'], row[f'tie_{policy}'], threshold)


def _lock_path(out):
    return Path(out) / 'calibration-lock.json'


def guard_lock(prepared, out):
    lock = json.loads(_lock_path(out).read_text())
    assert lock['prepared_fingerprints'] == _manifest(prepared), 'Locked preparation changed'
    assert lock['calibration_sha256'] == digest(Path(out) / 'calibration.parquet'), 'Calibration frame changed'
    return lock


def calibrate(prepared, out):
    start, cpu = time.perf_counter(), time.process_time()
    output = Path(out)
    output.mkdir(parents=True, exist_ok=True)
    if _lock_path(out).exists():
        raise FileExistsError('Calibration lock already exists; use a clean output directory for replay')
    encoder, model, z, channel = case_assets(prepared, 'acs', 'mlp')
    score = ScoreAPI(model, channel)
    x, ids = episode_inputs(prepared, 0)
    rows = []
    for i, row in enumerate(ids):
        _, data = episode_full(encoder, score, z, x[row], episode_seeds(0, i))
        rows.append({'episode': i, 'row': int(row), **data})
    pd.DataFrame(rows).to_parquet(output / 'calibration.parquet', index=False)
    lock = {'calibration_n': CAL_N, 'evaluation_n': EVAL_N, 'target_release_n': TARGET_N,
            'thresholds': {p: make_threshold(rows, p) for p in ('boundary', 'global', 'gap', 'random')},
            'prepared_fingerprints': _manifest(prepared),
            'calibration_sha256': digest(output / 'calibration.parquet'),
            'wall_s': elapsed(start), 'cpu_s': time.process_time() - cpu,
            'episode_rng': 'master,10,split,episode,stream (9999 for row draws); split 0 cal, split 1 test'}
    dump(lock, _lock_path(out))
    print('Calibration locked (no oracle consulted)', flush=True)


def evaluate(prepared, out):
    start, cpu = time.perf_counter(), time.process_time()
    lock = guard_lock(prepared, out)
    encoder, model, z, channel = case_assets(prepared, 'acs', 'mlp')
    x, ids = episode_inputs(prepared, 1)
    score = ScoreAPI(model, channel)
    ref_cache = {}
    rows = []
    for i, row in enumerate(ids):
        coords = episode_seeds(1, i)
        f, rec = episode_full(encoder, score, z, x[row], coords)
        half1, half2, labels, half_cost = request(encoder, score, z, x[row], 'half', (rng(*coords[2]), rng(*coords[3])))
        released = {p: release(rec, p, lock['thresholds'][p]['threshold']) for p in ('boundary', 'global', 'gap', 'random')}
        released.update({'always': bool(rec['valid']), 'half': labels is not None})
        if row not in ref_cache:
            game = Game(score, encode_request(encoder, x[row], z), z, encoder.groups)
            values = exhaustive_values(game)
            oracle = exact_from_values(values)
            if not np.isfinite(oracle).all() or abs(oracle.sum() - (values[-1] - values[0])) > 1e-10:
                raise ValueError(f'Invalid evaluation reference for row {row}')
            ref_cache[row] = (oracle, float(values[0]), float(values[-1]))
        oracle, v0, v1 = ref_cache[row]
        full_fid, half_fid = fidelity(f.phi, oracle), fidelity(half1.phi, oracle)
        rows.append({'episode': i, 'row': int(row), 'oracle': _vector(oracle), 'v0': v0, 'v1': v1,
                     'half_phi1': _vector(half1.phi), 'half_phi2': _vector(half2.phi),
                     'half_rank1': half1.rank, 'half_rank2': half2.rank,
                     **{f'half_{k}': v for k, v in half_cost.items()}, **rec,
                     **{f'release_{p}': r for p, r in released.items()},
                     **{f'wrong_{p}': r and (half_fid if p == 'half' else full_fid)['wrong'] for p, r in released.items()},
                     **{f'full_{k}': v for k, v in full_fid.items()},
                     **{f'half1_{k}': v for k, v in half_fid.items()}})
    out = Path(out)
    pd.DataFrame(rows).to_parquet(out / 'episodes.parquet', index=False)
    dump({'wall_s': elapsed(start), 'cpu_s': time.process_time() - cpu, 'distinct_reference_rows': len(ref_cache),
          'calibration_lock_sha256': digest(_lock_path(out))}, out / 'episodes-run.json')
    print(f'Completed {len(rows)} evaluation episodes', flush=True)


def layout(model, model_name, encoder, z):
    return GroupedTrees(model, model_name, encoder.groups, z)
