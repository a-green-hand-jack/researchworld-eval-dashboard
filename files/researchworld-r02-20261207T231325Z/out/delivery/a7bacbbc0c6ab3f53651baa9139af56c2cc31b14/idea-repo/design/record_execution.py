#!/usr/bin/env python3
"""Reconcile idea manifests with the experiment owner's prelaunch lock.

Only reads planned confirmation keys and executed development artifacts; no
confirmation outcomes. Rebuild review-stage inputs via make_records.py first
if desired. This records the owner's lock, not a second execution authority.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
PIN = 'f070df39c044fd089ec81d72f19e79b9d6d7ba2c'


def load(path):
    return json.loads(path.read_text())


def dump(name, data):
    (HERE / name).write_text(json.dumps(data, indent=2) + '\n')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('locked_experiment_checkout', type=Path)
    args = parser.parse_args()
    root = args.locked_experiment_checkout.resolve()
    rev = subprocess.check_output(['git', '-C', root, 'rev-parse', 'HEAD'], text=True).strip()
    if rev != PIN:
        raise ValueError(f'expected prelaunch source {PIN}, got {rev}')
    paths = ['execution/lock.json', 'execution/prelaunch/expected.json',
             'execution/prelaunch/check_splits.json', 'execution/prelaunch/image_registry.csv',
             'development/readiness.json', 'development/check_ledger.json', 'development/check_splits.json',
             'development/terminal.csv', 'development/precision.csv', 'development/overlap.csv']
    locks = {p: sha(root / p) for p in paths}
    lock = load(root / paths[0])
    readiness = load(root / 'development/readiness.json')
    assert lock['phase'] == 'confirm' and lock['idea_revision'] == readiness['design_commit']
    assert lock['pilot_readiness_sha256'] == locks['development/readiness.json']
    assert readiness['producer'] == lock['producer'] and lock['blocks'] == readiness['chosen_blocks']
    assert lock['alpha'] == .10 and lock['tie_rule'] == 'inclusive'
    assert all(not load(root / p)['findings'] for p in (
        'development/check_ledger.json','development/check_splits.json','execution/prelaunch/check_splits.json'))
    assert readiness['budget']['max_focus_hw'] < readiness['budget']['half_width_resolution_goal']
    assert set(k['cell'] for k in readiness['overlap'] if k['pooled_competitive']) == {
        'D10-P03-N1599-OVERLAP', 'D10-P03-N399-OVERLAP'}

    confirm = load(root / paths[1])['cells']
    assert len(confirm) == len({(r['panel'],r['case'],r['method']) for r in confirm})
    by_arm, seeds = defaultdict(set), defaultdict(set)
    for r in confirm:
        phase, cell = r['panel'].split('/')
        assert phase == 'confirm' and r['config'] == 'common-inputs-v1' and r['disposition'] == 'run'
        by_arm[cell, r['method']].add(r['case'])
        seeds[cell, r['case']].add(r['seed'])
    assert all(len(s) == 1 for s in seeds.values())
    with (root / 'development/terminal.csv').open() as f:
        pilot = list(csv.DictReader(f))
    assert all(r['status'] == 'ok' and r['panel'].startswith('pilot/') and r['config'] == 'common-inputs-v1' for r in pilot)
    fitted = Counter((r['panel'].split('/')[1], r['method']) for r in pilot)
    real_smoke = {c for c, _ in fitted if c.startswith('CIFAR10H')}

    matrix = load(HERE / 'baseline_matrix.json')
    for r in matrix['runs']:
        c, m = r['cell'], r['method']
        if c in lock['blocks']:
            assert by_arm[c, m] == {f'SYN-EVAL-{b:03}' for b in range(lock['blocks'][c])}
            assert fitted[c, m] == readiness['synthetic_pilot_blocks'] // len(lock['blocks'])
        else:
            assert by_arm[c, m] == {'CIFAR10H-FIXED'}
            assert all(fitted[smoke, m] == 1 for smoke in real_smoke)
        r.update(status='ready', config='design/locked_execution.json')
    matrix['readiness_note'] = 'Prelaunch key parity and development smoke; no confirmation completion certified here.'

    plan = load(HERE / 'study_plan.json')
    plan.update(revision='design-v0.3-f070df3-locked', phase='locked',
                execution_config='design/locked_execution.json')
    plan['splits']['evaluation'] = [f'SYN-EVAL-{b:03}' for b in range(max(lock['blocks'].values()))] + ['CIFAR10H-TEST']
    plan['block_namespace_note'] = 'Synthetic block ID is namespaced by cell; use locked per-cell counts, not the union of IDs in each cell.'
    record = dict(experiment_revision=rev, source_design=lock['idea_revision'], producer_fingerprint=lock['producer'],
                  definitions=['simplexbench/design.py','simplexbench/generate.py','simplexbench/methods.py',
                               'simplexbench/run.py','simplexbench/real.py','simplexbench/inference.py'],
                  content_sha256=locks, synthetic_blocks=lock['blocks'], real_budgets=lock['real_budgets'],
                  real_split=lock['real_split'], stage_seed_scheme=lock['seed_scheme'], endpoints=lock['families'],
                  confirm_expected_arm_keys=len(confirm), pilot_completed_arm_keys=len(pilot),
                  active_claim_cell_arm_rows=len(matrix['runs']), number_rule=lock['number_rule'],
                  note='Reconciled from prelaunch artifacts only. No scored confirmation rows were inspected.')
    dump('locked_execution.json', record)
    dump('baseline_matrix.json', matrix)
    dump('study_plan.json', plan)
    print(f'locked {len(matrix["runs"])} comparison rows; {len(confirm)} planned confirmation arm keys; '
          f'{len(pilot)} completed development arm keys; {sum(lock["blocks"].values())} synthetic blocks')


if __name__ == '__main__':
    main()
