"""Deterministic split/prompt serialization for native constrained inference."""
import argparse
import json
from pathlib import Path
import struct

import numpy as np
import pyarrow.parquet as pq

PANEL_SEED = 514202
INSTRUCTIONS = (
    'Choose the correct answer from the listed options. Respond with its letter.',
    'Solve the multiple-choice problem. Give only the letter of the best option.',
    'Select the most accurate choice; provide its option label without explanation.',
    'Identify the single best answer. Your response should be the corresponding capital letter.',
    'Which option best answers the question? Return the letter, not the option text.',
    'Treat this as a test question: mark one of the available answers by its letter.',
    'Determine which statement or choice is correct and output its letter only.',
    'Use your knowledge to answer the question. Select one option and report its label.',
)
CUES = ('Answer:', 'Choice:', 'Final answer:', 'The correct option is:')
LETTERS = 'ABCDEFGHIJ'


def read_split(path, labeled=False):
    cols = ['question_id', 'question', 'options', 'category']
    if labeled:
        cols += ['answer', 'answer_index']
    rows = pq.read_table(path, columns=cols).to_pylist()
    rows.sort(key=lambda r: r['question_id'])
    if len({r['question_id'] for r in rows}) != len(rows):
        raise ValueError('non-unique question IDs')
    return rows


def panel(rows, size):
    if not 0 < size <= len(rows):
        raise ValueError('infeasible panel size')
    return [rows[int(i)] for i in np.random.default_rng(PANEL_SEED).permutation(len(rows))[:size]]


def shared_text(row):
    opts = row['options']
    if not 2 <= len(opts) <= len(LETTERS):
        raise ValueError((row['question_id'], len(opts)))
    contents = 'Question: ' + row['question'] + '\n' + '\n'.join(
        f'{LETTERS[i]}. {o}' for i, o in enumerate(opts))
    if '<|im_start|>' in contents or '<|im_end|>' in contents:
        raise ValueError(f"reserved chat marker in row {row['question_id']}")
    return ('<|im_start|>system\nYou are a helpful assistant.<|im_end|>\n'
            '<|im_start|>user\n' + contents)


def render(row, template):
    i, j = divmod(template, len(CUES))
    return (shared_text(row) + '\n\n' + INSTRUCTIONS[i] +
            '<|im_end|>\n<|im_start|>assistant\n' + CUES[j])


def write_input(rows, out, templates, reference=False):
    with out.open('wb') as handle:
        def ints(*items):
            handle.write(struct.pack('<'+'I'*len(items), *items))
        for row in rows:
            groups = [[t] for t in templates] if reference else [templates]
            for group in groups:
                prefix = shared_text(row).encode('utf-8')
                ints(row['question_id'], len(row['options']), len(group), len(prefix))
                handle.write(prefix)
                for template in group:
                    prompt = render(row, template).encode('utf-8')
                    ints(template, len(prompt))
                    handle.write(prompt)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('parquet', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--pilot', action='store_true')
    p.add_argument('--size', type=int, default=2048)
    p.add_argument('--menu', type=int, default=32)
    p.add_argument('--shard-size', type=int, default=64)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    records = read_split(a.parquet)
    if len(records) != (70 if a.pilot else 12032):
        raise ValueError('unexpected split length')
    templates = list(range(a.menu))
    if a.pilot:
        # One predetermined row per category; no answer columns are loaded.
        rows = list({r['category']: r for r in reversed(records)}.values())
        write_input(rows, a.output/'batch.bin', templates)
        write_input(rows[:3], a.output/'reference.bin', templates, reference=True)
        write_input(rows[:3], a.output/'rerun.bin', templates)
    else:
        rows = panel(records, a.size)
        for i in range(0, len(rows), a.shard_size):
            write_input(rows[i:i+a.shard_size], a.output/f'{i//a.shard_size:03d}.bin', templates)
    (a.output/'panel_ids.json').write_text(json.dumps([r['question_id'] for r in rows])+'\n')


if __name__ == '__main__':
    main()
