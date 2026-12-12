#!/usr/bin/env python3
"""Outcome-blind balanced item frame, exact-stem deduplication, and fixed prompt grid."""
import argparse
from collections import Counter
import hashlib
from itertools import product
import json
from pathlib import Path
import unicodedata

import pyarrow.parquet as pq

LETTERS = 'ABCDEFGHIJ'
SYSTEM = 'You are Qwen, created by Alibaba Cloud. You are a helpful assistant.'
INSTRUCTIONS = (
    'Choose the correct answer.',
    'Read the problem carefully and pick the best option.',
    'Use the relevant facts or calculations to identify the best answer.',
    'Compare the alternatives and select the single most defensible answer.',
)
CUES = ('Reply with the option letter only.', 'Output just the letter, without explanation.')
# Display-order grouping keeps the long item prefix shared within contiguous runs.
GRID = tuple(product(range(2), range(2), range(4), range(2)))


def prompt(row, j):
    fmt, subject, instruction, cue = GRID[j]
    if not fmt:
        question = f"Question: {row['question'].strip()}\nOptions:\n"
        options = '\n'.join(f'{a}. {v.strip()}' for a, v in zip(LETTERS, row['options']))
    else:
        question = f"Problem\n{row['question'].strip()}\n\nAnswer choices\n"
        options = '\n'.join(f'({a}) {v.strip()}' for a, v in zip(LETTERS, row['options']))
    context = f"\nSubject: {row['category']}." if subject else ''
    return (f'<|im_start|>system\n{SYSTEM}<|im_end|>\n<|im_start|>user\n'
            f'{question}{options}{context}\n\n{INSTRUCTIONS[instruction]} {CUES[cue]}'
            '<|im_end|>\n<|im_start|>assistant\n')


def norm(question):
    return ' '.join(unicodedata.normalize('NFKC', question).casefold().split())


def key(row):
    return hashlib.sha256(f"72892137/{row['category']}/{row['question_id']}".encode()).digest()


def rows(data, split, per_subject):
    cols = ['question_id', 'question', 'options', 'answer', 'answer_index', 'category', 'src']
    val = pq.read_table(data / 'validation.parquet', columns=cols).to_pylist()
    original = val if split == 'validation' else pq.read_table(data / 'test.parquet', columns=cols).to_pylist()
    seen = set() if split == 'validation' else {norm(r['question']) for r in val}
    categories = sorted({r['category'] for r in original})
    assert len(categories) == 14
    eligible, excluded = [], Counter()
    for r in sorted(original, key=lambda x: (x['question_id'], x['category'])):
        name = r['question_id']
        if not (r['question'] and 2 <= len(r['options']) <= 10 and
                0 <= r['answer_index'] < len(r['options']) and
                r['answer'] == LETTERS[r['answer_index']]):
            excluded['invalid'] += 1
            continue
        s = norm(r['question'])
        if s in seen:
            excluded['normalized_stem_duplicate'] += 1
            continue
        seen.add(s)
        assert isinstance(name, int)
        eligible.append(r)
    pools = {h: sorted((r for r in eligible if r['category'] == h), key=key) for h in categories}
    if per_subject and min(map(len, pools.values())) < per_subject:
        raise ValueError('requested balanced frame exceeds at least one stratum')
    out = [r for h in categories for r in pools[h][:per_subject or None]]
    for i, row in enumerate(out):
        row['panel_i'] = i
    metadata = {'split': split, 'original_n': len(original), 'exclusions': dict(excluded),
                'eligible_by_subject': {h: len(pools[h]) for h in categories},
                'selected_by_subject': dict(Counter(r['category'] for r in out)),
                'id_sequence_sha256': hashlib.sha256(json.dumps([(r['category'],r['question_id']) for r in out]).encode()).hexdigest()}
    return out, metadata


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('data', type=Path)
    p.add_argument('--split', default='test', choices=('test', 'validation'))
    p.add_argument('--per-subject', type=int, default=250)
    p.add_argument('--ids', type=Path)
    a = p.parse_args()
    panel, meta = rows(a.data, a.split, a.per_subject)
    print(json.dumps(meta, indent=2))
    if a.ids:
        with a.ids.open('w') as f:
            print('panel_i,category,question_id', file=f)
            for r in panel:
                print(r['panel_i'], r['category'], r['question_id'], sep=',', file=f)


if __name__ == '__main__':
    main()
