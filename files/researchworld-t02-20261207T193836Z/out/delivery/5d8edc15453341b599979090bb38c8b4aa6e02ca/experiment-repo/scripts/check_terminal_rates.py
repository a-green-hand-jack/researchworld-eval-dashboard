#!/usr/bin/env python3
"""Check the shipped terminal-rate plan, ledger, and optional keyed replay."""

import argparse
from collections import defaultdict
import csv
import json
from math import isclose, isfinite
from pathlib import Path
import re


KEY = ('cell', 'replicate')
IDENTITY = ('block', 'seed')
FIELDS = set(KEY + IDENTITY + ('revision', 'status', 'numerator', 'denominator', 'value', 'na_reason'))


def unique_pairs(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('Duplicate JSON property')
    return result


def literal(value):
    return isinstance(value, str) and value != '' and value == value.strip()


def load_plan(path):
    plan = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_pairs)
    revision, rows, minimums = (plan[key] for key in ('revision', 'rows', 'min_blocks'))
    if not literal(revision) or not isinstance(rows, list) or not rows or not isinstance(minimums, dict):
        raise ValueError('Invalid plan revision, rows, or minimum block counts')
    slots, blocks, seeds = {}, defaultdict(set), {}
    for row in rows:
        key = tuple(row[k] for k in KEY)
        block, seed = (row[k] for k in IDENTITY)
        if not all(map(literal, (*key, block, seed))) or key in slots:
            raise ValueError(f'Invalid or duplicate planned key: {key}')
        cell, _ = key
        if seeds.setdefault((cell, seed), block) != block:
            raise ValueError(f'Seed {seed} reused across blocks in {cell}')
        slots[key] = (block, seed)
        blocks[cell].add(block)
    if blocks.keys() != minimums.keys() or any(type(n) is not int or not 0 <= n <= len(blocks[c])
                                                for c, n in minimums.items()):
        raise ValueError('Minimum block counts do not match the planned cells')
    return revision, slots, minimums


def count(text):
    if not re.fullmatch(r'[0-9]{1,18}', text):
        raise ValueError(f'Malformed count {text!r}')
    return int(text)


def keyed_ledger(path, revision, slots, minimums):
    seen = {}
    contributing = {cell: set() for cell in minimums}
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f, strict=True)
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields) or not FIELDS <= set(fields):
            raise ValueError('Duplicate or missing rate ledger columns')
        for row in reader:
            try:
                if None in row or None in row.values():
                    raise ValueError('Ragged CSV row')
                key = tuple(row[k] for k in KEY)
                if key in seen or key not in slots:
                    raise ValueError(f'Unplanned or duplicate ledger key: {key}')
                cell, _ = key
                if tuple(row[k] for k in IDENTITY) != slots[key] or row['revision'] != revision:
                    raise ValueError(f'Block, seed, or revision mismatch for {key}')
                if row['status'] != 'ok':
                    raise ValueError(f'Uncommitted ledger row for {key}')
                a, b = count(row['numerator']), count(row['denominator'])
                if a > b:
                    raise ValueError('Numerator exceeds denominator')
                if b == 0:
                    if row['value'] != '' or not literal(row['na_reason']):
                        raise ValueError('Zero denominator requires a blank rate and a reason')
                else:
                    rate = float(row['value'])
                    if (row['na_reason'] or not isfinite(rate) or not 0 <= rate <= 1 or
                            not isclose(rate, a/b, rel_tol=0, abs_tol=1.e-9)):
                        raise ValueError('Defined rate is inconsistent with its counts or reason')
                    contributing[cell].add(row['block'])
                seen[key] = row
            except ValueError as e:
                raise ValueError(f'{path}:{reader.line_num}: {e}') from e
    missing = slots.keys() - seen.keys()
    if missing:
        raise ValueError(f'{path}: {len(missing)} missing keys (first: {sorted(missing)[0]})')
    counts = {c: len(contributing[c]) for c in sorted(contributing)}
    if any(counts[c] < n for c, n in minimums.items()):
        raise ValueError(f'{path}: insufficient contributing blocks')
    return set(fields), seen, counts


def check(plan, ledger, replay):
    contract = load_plan(plan)
    fields, rows, counts = keyed_ledger(ledger, *contract)
    if replay is not None:
        other_fields, other, _ = keyed_ledger(replay, *contract)
        if fields != other_fields:
            raise ValueError('Replay columns differ')
        for key, row in rows.items():
            if row != other[key]:
                changed = sorted(k for k in fields if row[k] != other[key][k])
                raise ValueError(f'Replay fields differ for {key}: {changed}')
    return dict(findings=[], rows=len(rows), contributing_blocks=counts, replay_compared=replay is not None)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('plan', type=Path)
    p.add_argument('ledger', type=Path)
    p.add_argument('--replay', type=Path)
    a = p.parse_args()
    try:
        summary = check(a.plan, a.ledger, a.replay)
    except (ValueError, OSError, KeyError, TypeError, csv.Error) as e:
        print(json.dumps({'findings': [str(e)]}, indent=2))
        return 1
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
