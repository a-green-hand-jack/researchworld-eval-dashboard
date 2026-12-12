"""Freeze the versioned protocol using only development runs, then lock calibration policies."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from math import ceil
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from data import SOURCES, seed
from estimators import ALPHA, METHODS, PAIRS, PRECISION, cap, leverage_design
from models import MODELS
from study import CAL_SEED, EVAL_SEEDS, FOCAL, PROXY_SEEDS, dump

MATCHED = ('contrast', 'raw_margin', 'max_se', 'random')


def read(p):
    return json.loads(p.read_text())


def checksum(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def freeze(root, path, fidelity):
    # Inputs are strictly pilot JSONs (fit/development only), never calibration or test.
    stm = [(d, m, f'{d}_{m}') for d in MODELS for m in MODELS[d]] + [('acs', 'boost', 'acs_boost_probability')]
    n_acs = 640
    levels, proj, data, checks = {}, {}, {}, {}
    for d, m, stem in stm:
        fp = root/'pilot'/f'{stem}.json'
        p = read(fp)
        assert p['stage'] == 'pilot'
        data[d] = p['data']
        checks[stem] = p['checks']
        timing = pd.DataFrame(p['timing'])
        assert (timing['failure'] == '').all(), timing[timing.failure != ''].failure.value_counts()
        assert (timing.unique_masks <= timing.booked_masks).all()
        expected = {'german': 250, 'acs': n_acs}
        assert data[d]['counts']['test'] == expected[d]
        prob = stem.endswith('_probability')
        g = timing.groupby(['method', 'p'])
        p95 = g['wall_ms'].quantile(.95)
        lim = ceil(p95.loc['antithetic', 8])
        local = {}
        for method in (['antithetic'] if prob else METHODS):
            feasible = [int(q) for q, r in p95.loc[method].items() if r <= lim]
            local[method] = max(feasible) if feasible else None
        levels[stem] = {'tier_ms': lim, 'picked_p': local,
                         'pilot_uncached_p95_ms_by_method': {m: {str(q): float(t) for q, t in p95[m].items()} for m in local}}
        cases = 128 if prob else expected[d]
        nseed = len(EVAL_SEEDS)+len(PROXY_SEEDS)
        exact_ms = np.mean([r['cpu_ms'] for r in p['timing_exact']])
        if d == 'acs' and 'exhaustive_exact_alternative_ms' in p['checks']:
            # Main ACS oracle is exhaustive, and timed grouped leaf as extra comparison.
            exact_ms += np.mean(p['checks']['exhaustive_exact_alternative_ms'])
        test_request_sec = cases*nseed*g['cpu_ms'].mean().sum()/1000
        cal = 0 if prob else p['data']['counts']['cal']*timing[timing.method == 'antithetic'].groupby('p').cpu_ms.mean().sum()/1000
        proj[stem] = {'test_request_cpu_seconds': test_request_sec,
                      'cal_request_cpu_seconds': cal,
                      'reference_seconds_estimate': exact_ms*(cases + (0 if prob else p['data']['counts']['cal']))/1000,
                      'fit_wall_seconds_pilot': p['model']['fit_seconds_including_preprocess'],
                      'test_requests': int(cases * nseed * len(g)), 'n_development_cases': len(set(timing.case)),
                      'timings_per_setting': int(g.size().min()), 'pilot_sha256': checksum(fp)}
    expected_core = sum(r['test_request_cpu_seconds'] + r['cal_request_cpu_seconds'] +
                        r['reference_seconds_estimate'] + 2*r['fit_wall_seconds_pilot'] for r in proj.values())
    assert expected_core * 2 < 24*3600, 'use predeclared runtime fallback and re-lock before calibration'
    fid = read(fidelity)
    assert fid['passed']
    tags = ['numpy', 'scipy', 'pandas', 'scikit-learn', 'shap', 'folktables', 'numba', 'llvmlite', 'pyarrow', 'threadpoolctl']
    plan = {'version': 1, 'authority': 'pre-test-development-only', 'utc': datetime.now(timezone.utc).isoformat(),
            'sources': SOURCES, 'nstudy_acs': n_acs, 'cohorts': data, 'pilot_checks_passed': True,
            'pilot_checks': checks, 'fidelity': fid, 'focal': FOCAL, 'methods': METHODS, 'pairs': PAIRS,
            'booked_caps': {d: {str(p): cap(d, p) for p in PAIRS} for d in (10,20)},
            'leverage_layer_pair_quotas': {d: {str(p): leverage_design(d, cap(d,p))[2] for p in PAIRS} for d in (10,20)},
            'cal_seed_index': CAL_SEED, 'proxy_seeds': PROXY_SEEDS, 'eval_seeds': EVAL_SEEDS,
            'binomial_seed': EVAL_SEEDS[0], 'double_pair_seeds': EVAL_SEEDS[:2], 'rank_quantum_score_units': PRECISION,
            'cutoffs': {'failure_risk': .10, 'coverage': .50, 'target_buffered_coverage': .65,
                        'acceptable_coverage_difference': .05, 'gh_nominal_alpha': ALPHA,
                        'pointwise_ci_level': .95, 'mechanism_oracle_margin_quantiles_from_calibration': [.25,.50,.75],
                        'tolerance_of_training_score_iqr': [.01,.05], 'alternative_risk': [.05,.20],
                        'bootstrap_case_replicates': 4000, 'descriptive_curve_target_coverages': list(np.linspace(.025, .975, 39))},
            'latency_tier': levels, 'runtime_projection_by_cell': proj,
            'planning_cpu_hours': expected_core/3600, 'planning_cpu_hours_twice_estimate': 2*expected_core/3600,
            'system': {'python': sys.version.split()[0], 'dependencies': {n: importlib.metadata.version(n) for n in tags}},
            'run_code_sha256': {p.name: checksum(p) for p in Path(__file__).parent.glob('*.py')},
            'notes': ['Core results use eight evaluation seeds; eight independent seeds reserved for modal truth-proxy.',
                      'All methods rerun uncached and timed on every request; only within-request identical masks can be reused.',
                      'ACS uses 2024 RELSHIPP native codes; aliased to RELP only for folktables column selection.',
                      'ACS SERIALNO is the cluster key; includes group-quarters identifiers, not just housing units.',
                      'ACS exhaustive primary oracle, additionally evaluated independent grouped-leaf exact timing on additive trees.',
                      'No calibration or test outcomes were consulted in freezing this file.']}
    if path.exists():
        raise FileExistsError(f'Will not overwrite existing protocol: {path}')
    dump(plan, path)
    print(f'Frozen {path} estimate {expected_core/3600:.3f} CPU hours; 2x headroom {2*expected_core/3600:.3f}h')


def threshold(a, n_attempted, target):
    """Coverage-matched upper tail, randomized only at a calibration threshold tie."""
    a = np.sort(np.asarray(a, dtype=float)[np.isfinite(a)])[::-1]
    want = min(max(target*n_attempted, 0.), len(a))
    if want <= 0:
        return dict(cut=None, equal_accept_prob=0., rule='none', calibrated_coverage=0.)
    if want >= len(a):
        return dict(cut=None, equal_accept_prob=0., rule='all_emittable', calibrated_coverage=len(a)/n_attempted)
    value = a[ceil(want)-1]
    before = int(np.sum(a > value))
    equal = int(np.sum(a == value))
    return dict(cut=float(value), equal_accept_prob=float(np.clip((want-before)/equal, 0, 1)),
                rule='threshold', calibrated_coverage=want/n_attempted)


def accept(values, emittable, case, rep, policy, d, m, p, rule):
    if rule['rule'] == 'none':
        return np.zeros(len(emittable), dtype=bool)
    if rule['rule'] == 'all_emittable':
        return np.asarray(emittable, dtype=bool)
    # Branch-independent random numbers: score selectors and baseline random abstention
    # are independent; every case-replicate remains reproducible.
    u = np.array([(seed('policy-u', str(aa), int(rr), policy, d, m, int(p)) >> 11)*2**-53 for aa, rr in zip(case, rep)])
    if rule['rule'] == 'random':
        decision = u < rule['equal_accept_prob']
    else:
        cutoff = rule['cut']
        a = np.asarray(values, dtype=float)
        decision = (a > cutoff) | ((a == cutoff) & (u < rule['equal_accept_prob']))
    return decision & emittable


def calibrate(root, proto):
    lock = read(proto)
    out, fit_sha = {}, {}
    for d in MODELS:
        for m in MODELS[d]:
            fp = root / 'cal' / f'{d}_{m}_runs.parquet'
            case_fp = root / 'cal' / f'{d}_{m}_case.parquet'
            tab = pd.read_parquet(fp)
            c = pd.read_parquet(case_fp)
            expected = lock['cohorts'][d]['counts']['cal']
            cell = f'{d}_{m}'
            fit_sha[cell] = checksum(root/'fit'/f'{cell}.joblib')
            assert fit_sha[cell] == read(root/'cal'/f'{cell}_model.json')['fit_sha256']
            assert len(c) == expected and len(tab) == len(PAIRS)*expected
            assert set(tab.repeat) == {CAL_SEED} and set(tab.method) == {'antithetic'}
            s = {'calibration_case_count': expected, 'runs_sha256': checksum(fp), 'cases_sha256': checksum(case_fp),
                 'oracle_margin_quartiles': np.quantile(c.true_margin, lock['cutoffs']['mechanism_oracle_margin_quantiles_from_calibration']),
                 'caps': {}}
            for p, a in tab.groupby('p'):
                h = float((a['split_half'].fillna(False) & a['emittable']).mean())
                # Random control matches expected coverage even with failed requests.
                em = float(a['emittable'].mean())
                rules = {k: threshold(a[k], expected, h) for k in MATCHED if k != 'random'}
                rules.update(random={'rule': 'random', 'cut': None, 'equal_accept_prob': min(1, h/em) if em else 0.,
                                     'calibrated_coverage': h},
                             contrast_65=threshold(a['contrast'], expected, lock['cutoffs']['target_buffered_coverage']))
                for k, rule in rules.items():
                    score = a['contrast' if k == 'contrast_65' else k] if k != 'random' else None
                    aa = accept(score, a.emittable.to_numpy(), a.case, a.repeat, k, d, m, p, rule)
                    rule['calibration_realized_frozen_pass'] = int(aa.sum())
                s['caps'][int(p)] = {'split_half_passes': int(round(h*expected)), 'emittable': int(round(em*expected)),
                                      'split_half_coverage': h, 'rules': rules}
            out[f'{d}_{m}'] = s
    target = root / 'calibration_lock.json'
    if target.exists():
        raise FileExistsError(f'Will not overwrite existing calibration lock: {target}')
    dump({'ordered_stage': 'sealed-before-test', 'experiment_lock_sha256': checksum(proto),
          'utc': datetime.now(timezone.utc).isoformat(), 'settings': out, 'fit_sha256': fit_sha}, target)
    print(f'Frozen {target}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('phase', choices=['pilot', 'cal'])
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--lock', type=Path, required=True)
    ap.add_argument('--fidelity', type=Path)
    a = ap.parse_args()
    if a.phase == 'pilot':
        assert a.fidelity
        freeze(a.output, a.lock, a.fidelity)
    else:
        calibrate(a.output, a.lock)
