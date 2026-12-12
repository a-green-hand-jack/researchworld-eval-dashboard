#!/usr/bin/env python3
"""Create an outcome-blind, balanced MMLU-Pro question bank for inference."""
import argparse
import csv
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

SEED = 301291
PER_SUBJECT = 80
LABELS = 'ABCDEFGHIJ'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', default='data/test.parquet')
    p.add_argument('--out', default='data')
    args = p.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = pq.read_table(args.input, columns=['question_id', 'question', 'category',
                                             'options', 'answer', 'answer_index']).to_pylist()
    subjects = sorted({r['category'] for r in rows})
    assert len(subjects) == 14 and len(rows) == 12032
    rng = np.random.default_rng(SEED)
    groups = []
    for subject in subjects:
        pool = sorted([r for r in rows if r['category'] == subject], key=lambda r: r['question_id'])
        groups.append([pool[j] for j in rng.permutation(len(pool))[:PER_SUBJECT]])
    with (out/'questions.bin').open('wb') as f, (out/'items.csv').open('w', newline='') as mf:
        w = csv.writer(mf)
        w.writerow(['id', 'subject', 'gold', 'noptions'])
        for block in zip(*groups):
            for r in block:
                opts = r['options']
                assert 2 <= len(opts) <= len(LABELS)
                assert LABELS[r['answer_index']] == r['answer']
                question = 'Question: '+r['question'].strip()+'\n\nOptions:\n'
                question += '\n'.join(f'{a}. {s.strip()}' for a, s in zip(LABELS, opts))
                assert '<|im_' not in question
                b = question.encode('utf8')
                f.write(f"{r['question_id']} {len(opts)} {len(b)}\n".encode('ascii'))
                f.write(b)
                f.write(b'\n')
                w.writerow([r['question_id'], r['category'], r['answer'], len(opts)])


if __name__ == '__main__':
    main()
