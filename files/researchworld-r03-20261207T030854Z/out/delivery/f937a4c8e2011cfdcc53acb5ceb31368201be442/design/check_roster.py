"""Join protected comparison IDs to the numerical producer's score-free run plan.

The MEAN in a joint contrast is a per-target field on each prediction, not a
standalone roster arm. An empty match cohort is a planned exclusion, not a fit
or a loss. Counts here are keyed planned evaluation cells, never scored rows.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent

SCOPES = {
    'M-GROUP': ('mteb', ('deploy',)), 'O-GROUP': ('oll', ('deploy',)),
    'M-AUDIT': ('mteb', tuple(f'audit-{i}' for i in range(4))),
    'O-AUDIT': ('oll', tuple(f'audit-{i}' for i in range(6))),
    'M-JOINT': ('mteb', ('joint-trainref',)), 'O-JOINT': ('oll', ('joint-trainref',)),
    'M-JOINT-AOPT': ('mteb', ('joint-aopt',)), 'O-JOINT-AOPT': ('oll', ('joint-aopt',)),
    'M-SIBLINGS': ('mteb', ('siblings-without', 'siblings-with')),
    'M-THIN': ('mteb', ('thin-intact', 'thin-uniform', 'thin-category')),
    'O-RESOLVED': ('oll', ('resolved-deploy', 'resolved-refit')),
}


def read(path):
    return json.loads(path.read_text())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def budget(suite, stage, arm):
    if stage.startswith('joint-'):
        return {4 if suite == 'mteb' else 2}
    if arm == 'MEAN':
        return {0}
    if stage.startswith('resolved-'):
        return {2}
    return set(range(17 if suite == 'mteb' else 6))


def reconcile(matrix, expected, match_folds):
    counter = Counter()
    for c in expected['cells']:
        key = tuple(c[k] for k in ('panel', 'case', 'method', 'config', 'seed'))
        counter[key] += 1
        require(c['disposition'] in ('run', 'exclude'), f'no valid disposition: {key}')
    require(max(counter.values()) == 1, 'duplicate producer keys')
    by_arm = {}
    for c in expected['cells']:
        by_arm.setdefault((c['panel'], c['method']), []).append(c)
    checked = []
    for r in matrix['runs']:
        method = r['method']
        suite, stages = SCOPES[r['cell']]
        result = {k: r[k] for k in ('claim','cell','method')}
        result['scopes'] = []
        for stage in stages:
            anchor = method == 'MEAN' and stage.startswith('joint-')
            arm = 'XF-RISK' if anchor else method
            panel = f'{suite}/{stage}'
            hits = by_arm.get((panel, arm), [])
            folds = {str(f) for f in range(5)}
            requested = budget(suite, stage, arm)
            n_candidates = (5 if stage.startswith('audit-') else 6) if suite == 'oll' else 32
            def n_draws(k):
                if arm != 'RANDOM-GAUSS' or not k:
                    return 1
                return comb(n_candidates, k) if suite == 'oll' else 32
            wanted = {(f,k,q) for f in folds for k in requested for q in range(n_draws(k))}
            got = {(c['case'], int(c['config']), int(c['seed'])) for c in hits}
            require(wanted == got, f'{panel}/{arm}: wrong (fold,budget,draw) keys: {wanted ^ got}')
            for c in hits:
                disposition = 'exclude' if stage.startswith('siblings-') and c['case'] not in match_folds else 'run'
                require(c['disposition'] == disposition, f'{panel}/{arm}: unexpected preflight exclusion or inclusion')
            disposition = Counter(c['disposition'] for c in hits)
            result['scopes'].append(dict(panel=panel, producer_arm=arm,
                readout='mean_se' if anchor else 'se', planned_run_keys=disposition['run'],
                planned_exclusion_keys=disposition['exclude']))
        checked.append(result)
    return checked


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('plan', type=Path, help='Directory containing expected.json and producer.json')
    p.add_argument('--out', type=Path, default=ROOT/'roster_binding.json')
    a = p.parse_args()
    lock = read(ROOT/'implementation_lock.json')
    expected, meta = read(a.plan/'expected.json'), read(a.plan/'producer.json')
    require(expected['fingerprint'] == meta['fingerprint'] and meta['phase'] == 'production',
            'expected plan does not carry the production configuration identity')
    require(meta['binding'] == lock['current_producer_binding_sha256'], 'incorrect producer binding')
    for suite, rec in lock['suites'].items():
        require(meta['splits'][suite] == rec['executable_sha256'], f'{suite}: inconsistent split digest')
    frozen = read(ROOT/'inventory_lock.json')
    match_folds = {str(f['fold']) for f in frozen['suites']['mteb']['folds'] if f['sibling_test_rows']}
    checked = reconcile(read(ROOT/'baseline_matrix.json'), expected, match_folds)
    plan_key_json = json.dumps(expected['cells'], sort_keys=True, separators=(',', ':')).encode()
    a.out.write_text(json.dumps(dict(local_producer_fingerprint=meta['fingerprint'],
        expected_keys_sha256=sha256(plan_key_json).hexdigest(),
        expected_plan_sha256=sha256((a.plan/'expected.json').read_bytes()).hexdigest(),
        total_unique_expected_keys=len(expected['cells']), checked_comparison_keys=len(checked),
        scope='Score-free planned roster only. Per-scope counts are keyed cells; not scored rows or family support.',
        comparisons=checked),indent=2)+'\n')


if __name__ == '__main__':
    main()
