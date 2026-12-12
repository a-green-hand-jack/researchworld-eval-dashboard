#!/usr/bin/env python3
"""Join the protected comparison matrix against a pinned paper checkout.

Requires pyarrow and hydrated Git LFS files named in `delivery_audit.json`.
This checks the delivered reduction and arm identities, not raw-score replay.
It does not estimate new scientific results or change the execution lock.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import subprocess

import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
KEY = ('panel', 'case', 'method', 'config', 'seed')
COMMON = {'C_all', 'V_I', 'V_B'}
REAL = COMMON | {'C_g1', 'C_g23', 'C_g4plus'}
SYNTHETIC = COMMON | {'C_I', 'C_B', 'D_mix'}


def read_json(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    with path.open(newline='') as stream:
        yield from csv.DictReader(stream)


def keys(row, columns):
    return tuple(row[k] for k in columns)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paper_checkout', type=Path)
    parser.add_argument('--write', action='store_true', help='update audit and comparison matrix')
    cfg = parser.parse_args()
    root = cfg.paper_checkout.resolve()
    revision = subprocess.check_output(['git', '-C', root, 'rev-parse', 'HEAD'], text=True).strip()
    root /= 'reproduction'
    locked = read_json(HERE / 'locked_execution.json')
    matrix = read_json(HERE / 'baseline_matrix.json')
    evidence = ('execution/lock.json', 'execution/prelaunch/expected.json',
                'results/expected.json', 'results/terminal.csv', 'results/inventory.csv',
                'results/block_metrics.parquet', 'results/estimates.csv', 'results/reduction.json',
                'results/audit/ledger.json', 'results/choices.csv', 'results/primary_decisions.csv',
                'execution/recovery.json', 'execution/full-replay.json')
    hashes = {p: digest(root / p) for p in evidence}
    for p in evidence[:2]:
        assert hashes[p] == locked['content_sha256'][p], p
    assert hashes['results/expected.json'] == hashes['execution/prelaunch/expected.json']
    reduction = read_json(root / 'results/reduction.json')
    assert reduction['phase'] == 'confirm' and reduction['incomplete_shards'] == 0
    assert reduction['producer'] == locked['producer_fingerprint']
    for f in ('block_metrics.parquet', 'estimates.csv', 'inventory.csv'):
        assert hashes[f'results/{f}'] == reduction['stable_files'][f]['sha256']

    expected = read_json(root / 'results/expected.json')
    target = {keys(r, KEY) for r in expected['cells'] if r['disposition'] == 'run'}
    assert len(target) == len(expected['cells']) == locked['confirm_expected_arm_keys']
    terminal = list(rows(root / 'results/terminal.csv'))
    assert len(terminal) == len(target) and {keys(r, KEY) for r in terminal} == target
    assert all(r['fingerprint'] == expected['fingerprint'] and r['status'] == 'ok' for r in terminal)
    ledger = read_json(root / 'results/audit/ledger.json')
    assert not ledger['findings'] and ledger['summary']['status_counts']['ok'] == len(target)
    shards = {(p.removeprefix('confirm/'), b) for p, b, _, _, _ in target}
    inventory = list(rows(root / 'results/inventory.csv'))
    assert all(r['phase'] == 'confirm' and int(r['bytes']) > 0 for r in inventory)
    assert len(shards) == len(inventory) == reduction['shards']
    assert {keys(r, ('cell', 'block')) for r in inventory} == shards
    assert all(p.startswith('confirm/') and cfg == 'common-inputs-v1' for p, _, _, cfg, _ in target)

    cases = defaultdict(set)
    for p, b, m, _, _ in target:
        cases[p.removeprefix('confirm/'), m].add(b)
    endpoints = REAL | SYNTHETIC
    block = pq.read_table(root / 'results/block_metrics.parquet',
                          filters=[('endpoint', 'in', sorted(endpoints))],
                          columns=['phase','cell','method','block','endpoint','point','denominator'])
    scores, denominators = {}, {}
    for r in block.to_pylist():
        assert r['phase'] == 'confirm'
        c, m, b, e = keys(r, ('cell', 'method', 'block', 'endpoint'))
        key = (c, m, b, e)
        assert key not in scores and b in cases[c,m], key
        scores[key] = r['point'] is not None and math.isfinite(r['point'])
        if scores[key]:
            d = denominators.setdefault((c,b,e), r['denominator'])
            assert d == r['denominator'] and (d is None or d > 0), key

    estimates = {}
    for r in rows(root / 'results/estimates.csv'):
        assert r['phase'] == 'confirm'
        k = keys(r, ('cell', 'family', 'endpoint', 'method', 'reference'))
        assert k not in estimates, k
        estimates[k] = r
    choice = [r for k,r in estimates.items() if k[1] == 'C-CHOICE']
    primary = [r for k,r in estimates.items() if k[1] in {'C-BLIND','C-COVER'}]
    shrink = [r for k,r in estimates.items() if k[1] == 'C-SHRINK']
    for count, sample in ((22,choice), (2,primary), (8,shrink)):
        assert len(sample) == count
        assert all(r['point'] and int(r['n_used']) == locked['synthetic_blocks'][r['cell']] for r in sample)

    coverage = []
    for r in matrix['runs']:
        c, m, family = r['cell'], r['method'], r['claim']
        want = set(REAL if family == 'C-REAL' else COMMON | {'C_I'})
        if family != 'C-REAL' and '-P00-' not in c:
            want.add('C_B')
        if family == 'C-TRANSPORT':
            want.add('D_mix')
        bs = cases[c,m]
        n = locked['synthetic_blocks'].get(c, 1)
        assert len(bs) == n, (c,m)
        assert all(scores.get((c,m,b,e), False) for b in bs for e in want), (c,m,want)
        coverage.append({'claim':family,'cell':c,'method':m,'planned':n,'attempted':len(bs),
                         'completed':len(bs),'scored':len(bs),'checked_endpoints':sorted(want)})
        r.update(status='completed', artifact='design/delivery_audit.json')
    assert {(r['cell'], r['method']) for r in coverage} == set(cases)
    replay = read_json(root / 'execution/full-replay.json')
    assert replay['replay']['membership_hashes_equal'] == len(shards)
    assert replay['replay']['estimate_rows_equal'] == len(estimates)
    assert len(replay['registered_components']) == len(primary) + len(choice)
    recovery = read_json(root / 'execution/recovery.json')
    assert recovery['producer'] == locked['producer_fingerprint']
    assert all(r['repair'] == 'same-key regeneration' and (r['cell'],r['block']) in shards
               for r in recovery['repaired'])
    audit = dict(paper_revision=revision, evidence_root='reproduction/', input_sha256=hashes,
                 arm_keys=len(target), shards=len(shards), cells=len({c for c,_ in cases}),
                 unique_cell_method_pairs=len(cases), same_key_repairs=len(recovery['repaired']),
                 completed_by_claim=dict(Counter(r['claim'] for r in coverage)),
                 registered_interval_components={'primary':len(primary),'choice':len(choice)},
                 descriptive_shrinkage_components=len(shrink), coverage=coverage,
                 note='Attempted counts are unique arm keys, not scheduler attempts. Same-key recovery retains all keys. '
                      'A finite scored point does not imply a nondegenerate interval or a favorable result. '
                      'Undefined outcomes outside endpoint eligibility are not zero. Raw replay belongs to the analysis owner.')
    if cfg.write:
        matrix['readiness_note'] = ('Completed by independent planned/terminal/scored join; see the pinned '
                                    'analysis-owner artifacts indexed by design/delivery_audit.json.')
        for name, data in [('delivery_audit.json', audit), ('baseline_matrix.json', matrix)]:
            (HERE / name).write_text(json.dumps(data, indent=2) + '\n')
    print(json.dumps({k:v for k,v in audit.items() if k not in {'coverage','input_sha256'}}, indent=2))


if __name__ == '__main__':
    main()
