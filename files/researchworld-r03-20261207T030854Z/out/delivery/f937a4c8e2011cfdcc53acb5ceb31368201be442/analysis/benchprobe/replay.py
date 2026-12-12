"""Plan, run, and validate atomic whole-probe replays (one shard per suite/fold)."""
from collections import Counter
import argparse
import csv
import gzip
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import platform
import resource
from time import perf_counter

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import scipy

from .binding import verify as verify_binding
from .decoders import Gaussian
from .extract import dump, read
from .fetch import ASSETS, sha256
from .policies import Engine, Panel, METHODS, MTEB_DRAWS
from .splits import token

REGIMES = ('deploy', 'sparse', 'coarse', 'thin-intact', 'thin-uniform', 'thin-category',
           'siblings-without', 'siblings-with', 'resolved-deploy', 'resolved-refit')
FIELDS = ('panel', 'case', 'method', 'config', 'seed', 'fingerprint', 'status', 'value', 'reason')
RUN_VERSION = 'score-replay-v2'

SCHEMA = pa.schema([
    ('suite', pa.string()), ('fold', pa.int8()), ('regime', pa.string()),
    ('method', pa.string()), ('actual_method', pa.string()), ('k', pa.int8()), ('draw', pa.int16()),
    ('row', pa.int32()), ('status', pa.string()), ('probes', pa.list_(pa.int8())),
    ('targets', pa.list_(pa.int8())), ('observed', pa.list_(pa.bool_())),
    ('forecast', pa.list_(pa.float64())), ('se', pa.list_(pa.float64())), ('ae', pa.list_(pa.float64())),
    ('raw_se', pa.list_(pa.float64())), ('nominal', pa.list_(pa.float64())), ('mean_se', pa.list_(pa.float64())),
    ('mean_se_B', pa.float64()), ('mse_lower', pa.float64()), ('mse_upper', pa.float64()),
])


def canonical(o):
    return json.dumps(o, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()


def record_gzip(p, obj):
    with p.open('wb') as raw:
        with gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as f:
            f.write(canonical(obj))


def read_gzip(p):
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        return json.load(f)


def identity(design, phase):
    verify_binding(design)
    codebase = Path(__file__).parent
    deps = {'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__,
            'pyarrow': pa.__version__, 'float_precision': 'binary64', 'threads': 1}
    meta = {'version': RUN_VERSION, 'phase': phase, 'dependencies': deps,
            'raw_assets': {k: v[1] for k, v in ASSETS.items()},
            'source': {p.name: sha256(p) for p in sorted(codebase.glob('*.py')) if p.name in
                       {'binding.py', 'replay.py', 'policies.py', 'decoders.py', 'splits.py', 'extract.py', 'lineage.py', 'fetch.py'}},
            'binding': sha256(design/'binding.json'),
            'splits': {n: sha256(design / f'{n}_splits.json') for n in ('mteb', 'oll')},
            'preregistered_config': {n.name: sha256(n) for n in sorted(design.glob('*.md'))}}
    return hashlib.sha256(canonical(meta)).hexdigest(), meta


def region_idx(d, f):
    result = {'deploy': (f['complete_test'], len(d['tasks']), d['max_k']),
              'coarse': (f['coarse_complete_test'], len(d['tasks']), d['max_k'])}
    for i, v in enumerate(d['audit_targets']):
        n = len(d['tasks']) - len(v)
        result[f'audit-{i}'] = (f['complete_test'], n, min(d['max_k'], n))
    if d['suite'] == 'mteb':
        result['sparse'] = ([i for i in f['test'] if i not in set(f['complete_test'])], len(d['tasks']), d['max_k'])
        for mode in ('thin-intact', 'thin-uniform', 'thin-category'):
            result[mode] = result['deploy']
        for mode in ('siblings-without', 'siblings-with'):
            result[mode] = (f['siblings']['test'], len(d['tasks']), d['max_k'])
    else:
        for mode in ('resolved-deploy', 'resolved-refit'):
            result[mode] = (f['resolved_test'], len(d['tasks']), d['primary_k'])
    return result


def roster(d, f):
    """Score-independent all-attempt keys. Derive cardinalities before any fitting."""
    fo, suite = str(f['fold']), d['suite']
    for reg, (rows, nc, kmax) in region_idx(d, f).items():
        p = f'{suite}/{reg}'
        for m in ('MEAN', *METHODS):
            budgets = (0,) if m == 'MEAN' else (kmax,) if reg.startswith('resolved-') else range(kmax+1)
            for k in budgets:
                if m != 'RANDOM-GAUSS' or k == 0:
                    draws = 1
                elif suite == 'oll':
                    draws = math.comb(nc, k)
                else:
                    draws = MTEB_DRAWS
                for q in range(draws):
                    yield (p, fo, m, str(k), str(q), 'run' if rows else 'exclude', rows)
    for tag, comp in [('joint-trainref', 'TRAIN-REF'), ('joint-aopt', 'AOPT-GAUSS')]:
        for m in ('XF-RISK', comp):
            yield (f'{suite}/{tag}', fo, m, str(d['primary_k']), '0', 'run', f['complete_test'])


def write_plan(design, out, phase):
    out.mkdir(parents=True, exist_ok=True)
    fp, meta = identity(design, phase)
    plan = []
    for s in ('mteb', 'oll'):
        d = read(design / f'{s}_splits.json')
        for f in d['folds']:
            for p, c, m, k, a, disp, _ in roster(d, f):
                plan.append(dict(panel=p, case=c, method=m, config=k, seed=a, disposition=disp))
    dump(out / 'expected.json', {'fingerprint': fp, 'cells': plan})
    dump(out / 'producer.json', {'fingerprint': fp, **meta})


class Ledger:
    def __init__(self, ids, groups):
        self.ids = ids
        self.groups = dict(zip(ids, groups))
        self.nodes = {}
        self.lookups = {}
        self.reads = {}

    def declare(self, scope, parent, h, t, isolation):
        tr, te = set(h), set(t)
        if tr & te or not tr or not te or isolation not in {'group', 'row'}:
            raise ValueError(f'unauthorized overlap or empty role in {scope}')
        if isolation == 'group' and ({self.groups[i] for i in tr} & {self.groups[i] for i in te}):
            raise ValueError(f'group crosses roles at {scope}')
        if parent and not (tr | te).issubset(self.lookups[parent]['fit']):
            raise ValueError(f'child {scope} accesses rows outside {parent} training')
        node = {'scope': scope, 'parent': parent or '', 'history': list(h), 'test': list(t), 'isolation': isolation}
        if scope in self.nodes and self.nodes[scope] != node:
            raise ValueError(f'changed split: {scope}')
        self.nodes[scope] = node
        self.lookups[scope] = {'fit': tr, 'score': te}

    def access(self, scope, role, ids):
        if not set(ids).issubset(self.lookups[scope][role]):
            raise ValueError(f'unauthorized score access at {scope}: {role}')
        self.reads.setdefault((scope, role), set()).update(ids)

    def artifact(self):
        return {'groups': self.groups, 'splits': self.nodes,
                'operations': [{'split': s, 'operation': r, 'rows': sorted(v)} for (s,r),v in sorted(self.reads.items())]}


def schedule(d, f):
    results = [(f['scope'], f['history'], f['test'], 'deploy', 'group')]
    if d['suite'] == 'mteb':
        for mode in ('intact', 'uniform', 'category'):
            results.append((f'{f["scope"]}/thin-{mode}', f['history'], f['complete_test'], f'thin-{mode}', 'group'))
        for mode in ('without', 'with'):
            if f['siblings']['test']:
                results.append((f'{f["scope"]}/siblings-{mode}', f['siblings'][mode], f['siblings']['test'],
                                'siblings-' + mode, 'row' if mode == 'with' else 'group'))
    else:
        results.append((f'{f["scope"]}/resolved-refit', f['resolved_history'], f['resolved_test'],
                        'resolved-refit', 'group'))
    results.append((f'{f["scope"]}/coarse', f['coarse_history'], f['coarse_test'], 'coarse', 'group'))
    return results


def load_scores(d, local, phase):
    mask = np.asarray(d['mask'], dtype=bool)
    if phase == 'smoke':
        # Full-shape run on the real observed-mask roster, no vendor score reads.
        g = np.random.default_rng(token('full-shape-smoke', d['suite']))
        f = np.unique(d['lineage'], return_inverse=True)[1]
        latent = g.normal(0, 0.7, size=(int(np.max(f))+1, 4))[f] + g.normal(0, .35, size=(len(f), 4))
        centered = latent @ g.normal(0., .1, size=(4, mask.shape[1]))
        sx = np.clip(.5 + centered + g.normal(0, .06, size=mask.shape), 0., 1.)
        return np.where(mask, sx, np.nan)
    with np.load(local / (d['suite'] + '_candidates.npz'), allow_pickle=False) as ar:
        row = {str(v): i for i, v in enumerate(ar['row_id'])}
        ts = {str(v): i for i, v in enumerate(ar['task'])}
        sx = ar['score'][np.ix_([row[v] for v in d['row_ids']], [ts[v] for v in d['tasks']])]
    if not np.array_equal(np.isfinite(sx), mask) or np.any((sx[mask]<0) | (sx[mask]>1)):
        raise ValueError('actual replay input does not agree with frozen roster and ranges')
    return sx


def score_rows(x, ids, ledger, scope, panel, regime, suite, fold, k, draw, subset, targets):
    r = np.asarray(ids, dtype=int)
    ledger.access(scope, 'score', [ledger.ids[i] for i in r])
    s, t = list(subset), list(targets)
    obs = x[np.ix_(r, t)]
    recorded = np.isfinite(obs)
    acquired = x[np.ix_(r, s)]
    available = np.isfinite(acquired).all(1)
    mu = panel.nominal.mu
    fm = (obs - mu[t])**2
    mean_all_errs = (x[r] - mu)**2
    mean_all = np.divide(np.nansum(mean_all_errs, axis=1), np.isfinite(x[r]).sum(1))
    forecast, raw = np.full(obs.shape, np.nan), np.full(obs.shape, np.nan)
    nominal = panel.nominal.conditional(s).diagonal()[t] if isinstance(panel.decoder, Gaussian) else None
    if len(t) and available.any():
        raw[available] = panel.decoder.predict(s, acquired[available])[:, t]
        forecast[available] = np.clip(raw[available], 0., 1.)
    se = (obs - forecast)**2
    raw_se = (obs - raw)**2
    ae = np.abs(obs - forecast)
    bounds = np.maximum(forecast**2, (1-forecast)**2)
    for j, i in enumerate(ids):
        ok = bool(available[j])
        status = ('empty_targets' if not len(t) else 'missing_probe' if not ok else
                  'no_observed_target' if not recorded[j].any() else 'ok')
        lo = hi = None
        if ok and len(t):
            lo = np.nansum(se[j]) / len(t)
            hi = lo + np.sum(bounds[j, ~recorded[j]]) / len(t)
        yield dict(suite=suite, fold=fold, regime=regime, k=k, draw=draw, row=i, status=status,
                   probes=s, targets=t, observed=recorded[j].tolist(), forecast=forecast[j].tolist(),
                   se=se[j].tolist(), ae=ae[j].tolist(), raw_se=raw_se[j].tolist(),
                   nominal=nominal.tolist() if nominal is not None else [None]*len(t),
                   mean_se=fm[j].tolist(), mean_se_B=mean_all[j], mse_lower=lo, mse_upper=hi,
                   actual_method=panel.method)


def score_plan(x, ids, ledger, scope, policies, winner, regime, suite, fold, fixed_targets):
    all_t = np.arange(x.shape[1], dtype=int)
    for m, p in sorted(policies.items()):
        for k, trials in enumerate(p.subsets):
            for q, subset in enumerate(trials):
                target = tuple(map(int, all_t[~np.isin(all_t, subset)])) if fixed_targets is None else fixed_targets
                for r in score_rows(x, ids, ledger, scope, p, regime, suite, fold, k, q, subset, target):
                    r['method'] = m
                    yield r


def materialize_policies(engine, h, scope, fixed, kmax, winner):
    plans = engine.plan(h, scope, scope, fixed, kmax, True)
    ga = plans['AOPT-GAUSS'].nominal
    return {**plans, 'MEAN': Panel('MEAN', [[()]], ga, ga), 'TRAIN-REF': plans[winner]}


def collect(d, f, x, out):
    suite, fold = d['suite'], f['fold']
    root = Ledger(d['row_ids'], d['lineage'])
    coarse = Ledger(d['row_ids'], d['coarse_lineage'])
    task_idx = {a: i for i, a in enumerate(d['tasks'])}
    histories = {}
    started = perf_counter()
    with pq.ParquetWriter(out/'cases.parquet', SCHEMA, compression='zstd', use_dictionary=True) as writer:
        for scope, hist, test, reg, isolation in schedule(d, f):
            st = perf_counter()
            ledger = coarse if reg == 'coarse' else root
            ledger.declare(scope, '', [d['row_ids'][i] for i in hist], [d['row_ids'][i] for i in test], isolation)
            xm = x[hist].copy()
            validation = None
            if reg.startswith('thin'):
                th = f['thinning'][reg[5:]]
                validation = {d['row_ids'][i] for i in th['kept_anchors']}
                local = {i: j for j, i in enumerate(hist)}
                for i, ts in th['removed']:
                    xm[local[i], ts] = np.nan
            groups = d['coarse_lineage'] if reg == 'coarse' else d['lineage']
            engine = Engine(scope, suite, [d['row_ids'][i] for i in hist], xm, [groups[i] for i in hist],
                            d['primary_k'], ledger, validation_ids=validation)
            h = np.arange(len(hist))
            winner = engine.select_reference(h, scope, scope)
            p = materialize_policies(engine, h, scope, None, region_idx(d, f)[reg][2], winner)
            ids = region_idx(d, f)[reg][0]
            cases = [r for r in score_plan(x, ids, ledger, scope, p, winner, reg, suite, fold, None)
                     if reg != 'resolved-refit' or r['k'] == d['primary_k'] or r['method'] == 'MEAN']
            if reg == 'deploy':
                if suite == 'mteb':
                    sparse_ids = region_idx(d, f)['sparse'][0]
                    cases.extend(score_plan(x, sparse_ids, ledger, scope, p, winner, 'sparse', suite, fold, None))
                k = d['primary_k']
                at_k = [r for r in cases if r['regime'] == 'deploy' and r['k'] == k]
                if suite == 'oll':
                    named = set(f['resolved_test'])
                    cases.extend(dict(r, regime='resolved-deploy') for r in cases.copy()
                                 if r['regime'] == 'deploy' and r['row'] in named and (r['k'] == k or r['method'] == 'MEAN'))
                for tag, m in [('joint-trainref', 'TRAIN-REF'), ('joint-aopt', 'AOPT-GAUSS')]:
                    a, b = p['XF-RISK'].subsets[k][0], p[m].subsets[k][0]
                    j = [t for t in range(x.shape[1]) if t not in (set(a) | set(b))]
                    for r in at_k:
                        if r['method'] not in {'XF-RISK', m}:
                            continue
                        ix = [r['targets'].index(t) for t in j]
                        sl = {name: [r[name][t] for t in ix] for name in
                              ('observed','forecast','se','ae','raw_se','nominal','mean_se')}
                        val = float(np.mean(sl['se'])) if ix else None
                        cases.append(dict(r, **sl, regime=tag, targets=j, mse_lower=val, mse_upper=val,
                                          status='ok' if ix else 'empty_targets'))
            writer.write_table(pa.Table.from_pylist(cases, schema=SCHEMA))
            if reg == 'deploy':
                for a, ts in enumerate(d['audit_targets']):
                    target = tuple(task_idx[t] for t in ts)
                    ap = materialize_policies(engine, h, scope, target, d['max_k'], winner)
                    cases = list(score_plan(x, ids, ledger, scope, ap, winner, f'audit-{a}', suite, fold, target))
                    writer.write_table(pa.Table.from_pylist(cases, schema=SCHEMA))
            histories[reg] = {**engine.log, 'elapsed_sec': perf_counter() - st}
            del engine, cases
            print(f'{suite}/{fold}/{reg} {histories[reg]["elapsed_sec"]:.3f} s', flush=True)
    record_gzip(out/'fits.json.gz', histories)
    record_gzip(out/'access.json.gz', {'primary': root.artifact(), 'coarse': coarse.artifact()})
    return {'wall_sec': perf_counter() - started, 'cpu_sec': resource.getrusage(resource.RUSAGE_SELF).ru_utime,
            'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}


def checker(d, f, out, fingerprint, terminal=True):
    """Reconcile exact keys, nested subset ledger, scoreability, and unchanged forecasts."""
    keys = {}
    for p,c,m,k,a,disp,rows in roster(d,f):
        keys[(p,c,m,k,a)] = (disp, set(rows))
    seen, byrow, totals, err_sum, status_count = set(), {}, Counter(), Counter(), Counter()
    region = {}
    mask = np.asarray(d['mask'], dtype=bool)
    task_idx = {a: i for i, a in enumerate(d['tasks'])}
    for batch in pq.ParquetFile(out/'cases.parquet').iter_batches(batch_size=8192):
        for r in batch.to_pylist():
            reg, arm, k, q, row = r['regime'], r['method'], r['k'], r['draw'], r['row']
            p,c = f'{r["suite"]}/{reg}', str(r['fold'])
            key = (p,c,arm,str(k),str(q))
            if (key,row) in seen or key not in keys or row not in keys[key][1]:
                raise ValueError(f'duplicate, extra, or unauthorized row {key, row}')
            seen.add((key,row))
            status_count[r['status']] += 1
            totals[key] += 1
            sub, tar = r['probes'], r['targets']
            pre = region.setdefault(key, (tuple(sub), tuple(tar)))
            if pre != (tuple(sub), tuple(tar)):
                raise ValueError(f'adaptive selection/targets within fold cell {key}')
            if (len(sub) != k or len(set(sub)) != k or len(tar) != len(set(tar)) or
                    any(t in tar for t in sub) or any(not 0 <= t < len(d['tasks']) for t in sub + tar)):
                raise ValueError(f'invalid subset or target set for {key}')
            if reg.startswith('audit-'):
                want = sorted(task_idx[t] for t in d['audit_targets'][int(reg[6:])])
            elif not reg.startswith('joint-'):
                want = [t for t in range(len(d['tasks'])) if t not in sub]
            else:
                want = tar
            if sorted(tar) != want or r['observed'] != mask[row, tar].tolist():
                raise ValueError(f'target set or observed mask mismatch {key}')
            got = 'empty_targets' if not tar else 'missing_probe' if not mask[row, sub].all() else 'ok' if mask[row, tar].any() else 'no_observed_target'
            if r['status'] != got or len(r['se']) != len(tar) or len(r['ae']) != len(tar):
                raise ValueError(f'wrong status or scores shape {key}')
            if got == 'ok':
                z = np.asarray(r['se'])[mask[row, tar]]
                ae = np.asarray(r['ae'])[mask[row, tar]]
                if not np.all(np.isfinite(z) & (z >= 0) & (z <= 1)) or not np.allclose(z, ae**2, rtol=2e-15):
                    raise ValueError(f'illegal squared/absolute error {key}')
                err_sum[key] += z.mean()
                byrow[(key,row)] = (tar, r['forecast'], r['se']) if (k == d['primary_k'] and arm in {'XF-RISK', 'TRAIN-REF', 'AOPT-GAUSS'} and reg in {'deploy', 'joint-trainref', 'joint-aopt'}) else None
    for (p,c,m,k,q), (disp, rows) in keys.items():
        if totals[p,c,m,k,q] != len(rows):
            raise ValueError(f'missing planned rows {(p,c,m,k,q)}')
    for (p,c,m,k,q), row in byrow:
        if not p.split('/')[1].startswith('joint'):
            continue
        a = (f'{d["suite"]}/deploy', c, m, k, q)
        other = (f'{d["suite"]}/deploy', c, 'XF-RISK' if m != 'XF-RISK' else
                 'TRAIN-REF' if p.endswith('trainref') else 'AOPT-GAUSS', k, q)
        use = sorted(set(region[a][1]) & set(region[other][1]))
        t, pred, loss = byrow[(p,c,m,k,q), row]
        ta, pa_, se = byrow[a,row]
        if t != use or not np.allclose([pa_[ta.index(v)] for v in t], pred, atol=5e-15, rtol=0) or not np.allclose([se[ta.index(v)] for v in t], loss, atol=5e-15, rtol=0):
            raise ValueError('joint forecast or targets drifted from unchanged deployment')
    if terminal:
        with (out/'terminal.csv').open('w', newline='') as f_:
            w = csv.writer(f_)
            w.writerow(FIELDS)
            for key,(disp, rows) in sorted(keys.items()):
                # Portable value is the number of attempted atomic rows, *not* a loss
                # or a measure of successful/scorable rows. Row statuses are separate.
                if disp == 'exclude':
                    w.writerow([*key, fingerprint, 'excluded', '', 'score_blind_empty_eligible_cohort'])
                else:
                    w.writerow([*key, fingerprint, 'ok', str(totals[key]), ''])
    return {'cells': len(keys), 'case_rows': len(seen), 'status': dict(status_count)}


def run(a):
    fp, _ = identity(a.design, a.phase)
    d = read(a.design / (a.suite + '_splits.json'))
    f = d['folds'][a.fold]
    main_path = a.out / f'{a.suite}-{a.fold}'
    if (main_path / 'done.json').exists():
        done = read(main_path / 'done.json')
        if done['fingerprint'] != fp:
            raise ValueError(f'cannot reuse stale shard {main_path}; use new output namespace')
        if any(sha256(main_path / p) != digest for p,digest in done['files'].items()):
            raise ValueError(f'shard {main_path} artifacts are corrupt, quarantine before retry')
        print(f'verified complete shard {main_path}')
        return
    a.out.mkdir(parents=True, exist_ok=True)
    if main_path.exists():
        raise ValueError(f'cannot overwrite uncommitted destination {main_path}')
    temp = a.out / (main_path.name + f'.{os.getpid()}.part')
    temp.mkdir()
    x = load_scores(d, a.local, a.phase)
    resource_stats = collect(d, f, x, temp)
    coverage = checker(d, f, temp, fp)
    done = {'fingerprint': fp, 'suite': a.suite, 'fold': a.fold, **coverage, **resource_stats,
            'files': {p.name: sha256(p) for p in sorted(temp.iterdir())}}
    dump(temp/'done.json', done)
    temp.rename(main_path)
    print(f'HUTIAN_WAKE: {a.phase} {a.suite}/{a.fold} committed {coverage["case_rows"]} cases', flush=True)


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('action', choices=['plan','run'])
    p.add_argument('--suite', choices=['mteb','oll'])
    p.add_argument('--fold', type=int, choices=range(5))
    p.add_argument('--phase', choices=['smoke','production'], required=True)
    p.add_argument('--design', type=Path, default=Path('data/design'))
    p.add_argument('--local', type=Path, default=Path('data/local'))
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    if a.action == 'plan':
        write_plan(a.design, a.out, a.phase)
    elif a.suite is None or a.fold is None:
        p.error('run requires --suite and --fold')
    else:
        run(a)


if __name__ == '__main__':
    main()
