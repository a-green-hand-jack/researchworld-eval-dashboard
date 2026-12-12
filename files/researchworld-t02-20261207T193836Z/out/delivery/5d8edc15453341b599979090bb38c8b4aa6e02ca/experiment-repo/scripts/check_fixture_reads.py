#!/usr/bin/env python3
"""Check the exact development fixture's per-checkpoint read contract."""

import argparse
import gzip
import json
from pathlib import Path


READS = {'fit': 'latest_executed_training_read', 'lock': 'checkpoint_snapshot',
         'evaluate': 'heldout_metric_read'}
EXPECTED_SIZES = {'fit': 39, 'select': 0, 'calibrate': 0, 'evaluate': 10}


def check(doc):
    scopes = doc['scopes']
    if len(scopes) != 134:
        raise ValueError(f'Expected 134 fixture checkpoint scopes, found {len(scopes)}')
    original = None
    evaluated = 0
    for i, scope in enumerate(scopes):
        label, members = scope['id'], scope['members']
        if label != f'fixture-score-{i:03}' or members.keys() != EXPECTED_SIZES.keys():
            raise ValueError(f'Unexpected scope identity or roles: {label}')
        assigned = {}
        for role, n in EXPECTED_SIZES.items():
            if not isinstance(members[role], list) or len(members[role]) != n:
                raise ValueError(f'{label}/{role}: expected {n} memberships')
            for record in members[role]:
                unit, group = record['unit'], record['group']
                if unit != group or unit in assigned:
                    raise ValueError(f'{label}: repeated unit or incorrect group: {unit!r}')
                assigned[unit] = role
        if assigned.keys() != {str(k) for k in range(49)} or (original is not None and original != assigned):
            raise ValueError(f'{label}: incomplete or changing fixture split')
        original = assigned
        reads = scope['reads']
        phases = [r['phase'] for r in reads]
        if phases not in (['lock', 'evaluate'], ['fit', 'lock', 'evaluate']):
            raise ValueError(f'{label}: expected optional fit, then lock, then evaluate')
        for phase, record in zip(phases, reads, strict=True):
            context = f'{label}/{record["id"]}'
            if record['id'] != READS[phase] or not isinstance(record['units'], list):
                raise ValueError(f'{context}: incorrect stage ID or read schema')
            units = record['units']
            for unit in units:
                if assigned.get(unit) != phase or phase == 'lock':
                    source = assigned.get(unit, 'unassigned')
                    raise ValueError(f'{context}: {phase} may not read {source} unit {unit!r}')
            expected = {unit for unit, role in assigned.items() if role == phase}
            if set(units) != expected or len(units) != len(expected):
                raise ValueError(f'{context}: missing or repeated read membership')
            if phase == 'evaluate':
                evaluated += len(units)
    return dict(scopes=len(scopes), evaluation_memberships_not_independent_n=evaluated)


def inject(doc, out):
    """Write the same negative-control edit described in the original receipt."""
    for scope in doc['scopes']:
        first_read = scope['reads'][0]
        if first_read['phase'] == 'fit':
            first_read['units'].append(scope['members']['evaluate'][0]['unit'])
            with out.open('x', encoding='utf-8') as f:
                json.dump(doc, f, sort_keys=True, indent=2)
            return
    raise ValueError('No fit read found for injection')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('trace', type=Path)
    p.add_argument('--write-injected', type=Path, help='Generate the archived negative control in a new file')
    a = p.parse_args()
    try:
        source = gzip.open(a.trace, 'rt', encoding='utf-8') if a.trace.suffix == '.gz' else a.trace.open(encoding='utf-8')
        with source:
            trace = json.load(source)
        result = check(trace)
        if a.write_injected is not None:
            inject(trace, a.write_injected)
    except (ValueError, OSError, KeyError, TypeError) as e:
        print(json.dumps({'findings': [str(e)]}, indent=2))
        return 1
    print(json.dumps({'findings': [], **result}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
