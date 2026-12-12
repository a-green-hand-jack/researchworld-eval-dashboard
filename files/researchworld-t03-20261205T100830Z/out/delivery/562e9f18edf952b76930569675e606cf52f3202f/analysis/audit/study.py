"""Independent held-out explanation episodes, with case/seed-level checkpoints."""

import argparse
import json
import os
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import joblib
import numpy as np
from threadpoolctl import threadpool_limits

from audit.config import (CAP_MULTIPLES, CHECK_TOL, METHODS, MODELS, REPEATS,
                          kernel_seeds, rng, seed_words, seedseq)
from audit.estimators import OfflineKernel, kernel, leverage, permutation, summarize_cost
from audit.game import ExactTree, Scorer, TreeGame, direct, enumerate_scores, shap_from_values

STATUS = ('ok', 'rank_deficient', 'nonfinite', 'endpoint_mismatch')


def run_seed(stage, cell, case, k, method, rep, block):
    key = ('call', stage, cell, case, k, method, rep, block)
    return kernel_seeds(*key) if method == 'kernel' else seedseq(*key)


def get_state(fits, cell):
    dataset, kind = cell.split('-')
    D = dict(np.load(fits / f'{dataset}.npz'))
    model = joblib.load(fits / f'{cell}.joblib')
    return D, model, kind


def reference(model, kind, x, bg, cell, stage, raw_id, warm_tree=None, tree_game=None,
              exhaustive_check=False):
    f = Scorer(model, kind)
    d = len(x)
    if kind == 'mlp':
        v = enumerate_scores(f, x, bg)
        true = shap_from_values(v, d)
        verification = np.nan  # no tree path applicable
        expected = v[0]
    else:
        v = tree_game(x, bg)
        enum = shap_from_values(v, d)
        path_phi = warm_tree(x)
        true = path_phi if cell.startswith('german') else enum
        expected = warm_tree.baseline
        verification = float(np.max(np.abs(path_phi - enum)))
        if verification > CHECK_TOL:
            raise ArithmeticError(f'Exact pivotal paths vs subset-difference enumeration: {cell}/{raw_id}, {verification}')
    limit = (1 << d) - 1
    pick = rng('reference_checks', stage, cell, raw_id).choice(np.arange(1, limit),
                                                               size=64, replace=False)
    audited = np.r_[0, pick, limit]
    target = np.r_[direct(f, x, bg, audited[:-1]), f(x[None])[0]]
    score_resid = float(np.max(np.abs(target - v[audited])))
    additivity = float(abs(np.sum(true) + target[0] - target[-1]))
    base_resid = float(abs(expected - target[0]))
    if max(score_resid, additivity, base_resid) > CHECK_TOL:
        raise ArithmeticError(f'{cell}/{raw_id}, direct/cache or efficiency check: {score_resid}, {additivity}, {base_resid}')
    direct_v_resid = np.nan
    direct_phi_resid = np.nan
    if exhaustive_check:
        all_direct = enumerate_scores(f, x, bg)
        direct_v_resid = float(np.max(np.abs(all_direct - v)))
        direct_phi_resid = float(np.max(np.abs(shap_from_values(all_direct, d) - true)))
        if max(direct_v_resid, direct_phi_resid) > CHECK_TOL:
            raise ArithmeticError(f'{cell}/{raw_id}, full direct enumeration {direct_v_resid}, {direct_phi_resid}')
    return v, true, np.array([score_resid, additivity, base_resid, verification,
                               direct_v_resid, direct_phi_resid]), f.rows


_WORKER = {}


def init_worker(fits, cell, stage, folder, repeats, only_reference):
    # Keep the returned guard live for the process lifetime.
    _WORKER.update(guard=threadpool_limits(1), state=get_state(fits, cell), cell=cell,
                   stage=stage, folder=folder, repeats=repeats, only_reference=only_reference)
    D, model, kind = _WORKER['state']
    B = D['X'][D['bg']]
    _WORKER['bg'] = B
    _WORKER['tree_game'] = TreeGame(model, kind) if kind != 'mlp' else None
    _WORKER['exact_tree'] = ExactTree(model, kind, B, _WORKER['tree_game']) if kind != 'mlp' else None


def run_case(pos):
    W = _WORKER
    stage, cell, R = W['stage'], W['cell'], W['repeats']
    D, model, kind = W['state']
    row = D['pilot' if stage == 'pilot' else 'test'][pos]
    x, bg, raw_id = D['X'][row], W['bg'], int(D['raw_ids'][row])
    d, b = len(x), len(bg)
    wall, cpu = time.perf_counter(), time.process_time()
    v, true, check, direct_rows = reference(model, kind, x, bg, cell, stage, raw_id,
                                            W['exact_tree'], W['tree_game'],
                                            exhaustive_check=W['only_reference'])
    ref_time = (time.perf_counter() - wall, time.process_time() - cpu)
    if W['only_reference']:
        np.savez(W['folder'] / f'{pos:04}.npz', exact=true, xraw=raw_id, check=check,
                 ref_time=ref_time, ref_direct_rows=direct_rows, baseline=v[0], score=v[-1])
        return pos
    caps = np.array(CAP_MULTIPLES) * (d - 1)
    shape = (len(METHODS), len(caps), R, 3)  # full, independent half-A and half-B
    phi = np.full((*shape, d), np.nan)
    # Layout: delivered interior slots, unique masks, logical cold rows if alone,
    # effective allocated interior cap, active d, rank, status code.
    counts = np.zeros((*shape, 7), dtype=np.int32)
    seeds = np.zeros((*shape, 4), dtype=np.uint32)
    split_unique = np.zeros(shape[:3], dtype=np.int32)
    select_key = np.empty(shape[:3], dtype=np.uint64)
    kernel_cached = OfflineKernel(v, bg)
    evaluate = lambda ii: v[ii]
    for mi, method in enumerate(METHODS):
        for ki, K in enumerate(caps):
            k = int(K)
            for rep in range(R):
                def run(k_block, block, seed):
                    if method == 'kernel':
                        return kernel(kernel_cached, x, k_block, seed)
                    return leverage(evaluate, v[0], v[-1], d, k_block, seed)

                stream_block = ('full', 'half_a', 'half_b')
                seed = [run_seed(stage, cell, raw_id, k, method, rep, s) for s in stream_block]
                if method == 'permutation':
                    # No separate half RNGs: two disjoint sequences of independent whole pairs.
                    ests = permutation(evaluate, v[0], v[-1], d, k, seed[0])
                else:
                    ests = [run(k if bi == 0 else k // 2, s, seed[bi]) for bi, s in enumerate(stream_block)]
                for bi, est in enumerate(ests):
                    if bi == 0 or method != 'permutation':
                        seeds[mi, ki, rep, bi] = seed_words('call', stage, cell, raw_id, k, method,
                                                           rep, stream_block[bi])
                    c = summarize_cost(est, b)
                    budget = k if bi == 0 else k // 2
                    if (c[0] > budget or (method != 'permutation' and c[0] != c[1]) or
                            np.any(est.masks == 0) or np.any(est.masks == len(v) - 1)):
                        raise AssertionError(f'budget, uniqueness, or interior-mask violation {cell}/{raw_id}/{mi}/{ki}/{bi}')
                    phi[mi, ki, rep, bi] = est.phi
                    counts[mi, ki, rep, bi] = (*c, est.effective_k, est.d_active, est.rank,
                                               STATUS.index(est.status))
                split_unique[mi, ki, rep] = len(np.union1d(ests[1].masks, ests[2].masks))
                select_key[mi, ki, rep] = rng('tie', stage, cell, raw_id, k, method, rep).bit_generator.random_raw()
                if method == 'permutation' and not np.array_equal(ests[0].phi, (ests[1].phi + ests[2].phi) / 2):
                    raise AssertionError('same-work permutation output differs from split aggregate')
    temp = W['folder'] / f'{pos:04}.tmp.npz'
    np.savez_compressed(temp, xraw=raw_id, group_id=D['groups'][row], exact=true, check=check,
                        ref_time=ref_time, ref_direct_rows=direct_rows, score=v[-1], baseline=v[0], caps=caps,
                        phi=phi, counts=counts, seed_words=seeds, split_unique=split_unique, tie_key=select_key,
                        case_time=np.array([time.perf_counter() - wall, time.process_time() - cpu]))
    temp.replace(W['folder'] / f'{pos:04}.npz')
    return pos


def cpu_model():
    if Path('/proc/cpuinfo').exists():
        for line in Path('/proc/cpuinfo').read_text().splitlines():
            if line.startswith('model name'):
                return line.split(':', 1)[1].strip()
    return platform.processor()


def execute(a):
    if a.mode == 'test' and (a.limit is not None or a.repeats is not None or not a.protocol.is_file()):
        raise ValueError('test requires frozen full R/cases and protocol file; use pilot for slices')
    if not (a.fits / 'COMPLETE').exists():
        raise ValueError('fit stage not marked COMPLETE')
    D = np.load(a.fits / f"{a.cell.split('-')[0]}.npz")
    total = len(D['pilot' if a.mode == 'pilot' else 'test'])
    max_n = a.limit if a.limit is not None else total
    positions = list(range(max_n))[a.shard::a.shards]
    reps = a.repeats if a.repeats is not None else REPEATS
    a.out.mkdir(parents=True, exist_ok=False)
    info = dict(mode=a.mode, cell=a.cell, repeats=reps, workers=a.workers,
                positions=positions, shard=a.shard, shards=a.shards, threads_per_worker=1,
                reference_check_only=a.only_reference, processor=cpu_model(),
                affinity=sorted(os.sched_getaffinity(0)), memory_allocation_mb=a.memory_mb,
                python=sys.version.split()[0], command=sys.argv)
    (a.out / 'run.json').write_text(json.dumps(info, indent=2) + '\n')
    start = time.perf_counter()
    args = (a.fits, a.cell, a.mode, a.out, reps, a.only_reference)
    if a.workers == 1:
        init_worker(*args)
        completed = list(map(run_case, positions))
    else:
        with ProcessPoolExecutor(a.workers, initializer=init_worker, initargs=args) as pool:
            completed = []
            for pos in pool.map(run_case, positions):
                completed.append(pos)
                if len(completed) % 25 == 0:
                    print(f'{a.cell}: {len(completed)}/{len(positions)} cases completed', flush=True)
    done = dict(completed=completed, wall_s=time.perf_counter() - start,
                retained_case_bytes=sum(p.stat().st_size for p in a.out.glob('*.npz')))
    (a.out / 'complete.json').write_text(json.dumps(done, indent=2) + '\n')
    print(done | dict(completed=len(completed)), flush=True)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fits', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--mode', choices=('pilot', 'test'), required=True)
    p.add_argument('--cell', choices=MODELS, required=True)
    p.add_argument('--workers', type=int, default=1)
    p.add_argument('--memory-mb', type=int)
    p.add_argument('--shard', type=int, default=0)
    p.add_argument('--shards', type=int, default=1)
    p.add_argument('--limit', type=int)
    p.add_argument('--repeats', type=int)
    p.add_argument('--only-reference', action='store_true')
    p.add_argument('--protocol', type=Path, default=Path('PROTOCOL.md'))
    return p


if __name__ == '__main__':
    execute(parser().parse_args())
