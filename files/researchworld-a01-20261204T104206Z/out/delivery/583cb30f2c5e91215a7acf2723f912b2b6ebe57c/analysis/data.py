"""Fetch, hash, parse and validate the public snapshot inputs. No score archives shipped."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import yaml

HELM = 'https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/'
HF = 'https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/'
TASKS_HF = ('IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO')
SOURCES = {
    'helm_subjects.json': (HELM + 'groups/json/mmlu_subjects_accuracy.json',
                          '52aab598045fb2678d5328dc00be919dd1855bea7b1cd050bde17bc04f43976b'),
    'helm_summary.json': (HELM + 'summary.json',
                         'd4eb487e79bcdd7329bdcb10f5116364c2501842fe5e58da6e0bd717f90ee71e'),
    'helm_overall.json': (HELM + 'groups/json/mmlu_mmlu.json',
                         'f2242d447fb7ef7991ee2443683ef73c829b3a8ee3be2373a9acf6829bf29c7d'),
    'open_llm.parquet': (HF + 'data/train-00000-of-00001.parquet',
                         'f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5'),
    'mmlu_card.md': ('https://huggingface.co/datasets/cais/mmlu/resolve/c30699e8356da336a370243923dbaf21066bb9fe/README.md',
                     '665eef35ecd8a89037c1e4f1e1a0d7fd4c154edc04c81cea5634ace2d3e96953'),
}
FLOORS = {0: 0., 2: 0., 3: .25, 5: .10}


@dataclass
class Data:
    board: str
    tasks: tuple[str, ...]
    ids: list[str]
    scores: np.ndarray
    records: list[dict]
    info: dict
    raw: np.ndarray | None = None
    counts: np.ndarray | None = None
    correct: np.ndarray | None = None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def input_file(root, filename, download=False):
    url, expected = SOURCES[filename]
    path = root / filename
    if not path.is_file() and download:
        root.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + '.download')
        subprocess.run(['curl', '--fail', '--silent', '--show-error', '--location',
                        '--max-time', '90', '--retry', '2', url, '--output', str(tmp)], check=True)
        require(hashlib.sha256(tmp.read_bytes()).hexdigest() == expected, f'{url}: SHA-256 mismatch')
        tmp.replace(path)
    if not path.is_file():
        raise FileNotFoundError(f'{path}: acquire with python -m analysis.data --inputs {root}')
    require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, f'{path}: SHA-256 mismatch')
    return path


def specification(s):
    task, ns = s.split(':', 1)
    return task, dict(x.split('=', 1) for x in ns.split(','))


def helm(root):
    compact, overall, summary = [json.loads(input_file(root, p).read_text()) for p in
                                 ('helm_subjects.json', 'helm_overall.json', 'helm_summary.json')]
    info = yaml.safe_load(input_file(root, 'mmlu_card.md').read_text().split('---', 2)[1])
    test_sizes = {entry['config_name']: s['num_examples'] for entry in info['dataset_info']
                  for s in entry['splits'] if s['name'] == 'test' and entry['config_name'] != 'all'}
    overall_by_name = {r[0]['value']: r[1] for r in overall['rows']}
    require(len(overall_by_name) == len(overall['rows']) == len(compact['rows']), 'HELM roster mismatch')
    tasks = None
    rows, recs, official = [], [], []
    for row in compact['rows']:
        label = row[0]['value']
        require(all(len(c['run_spec_names']) == 1 for c in row[2:]), f'ambiguous HELM run: {label}')
        used_runs = [c['run_spec_names'][0] for c in row[2:]]
        specs = [specification(s) for s in used_runs]
        require(all(task == 'mmlu' and s['eval_split'] == 'test' and s['method'] == 'multiple_choice_joint'
                    for task, s in specs), 'unexpected HELM protocol')
        ids = {s['model'] for _, s in specs}
        require(len(ids) == 1, 'ambiguous HELM model ID')
        eid = ids.pop()
        subjects = tuple(s['subject'] for _, s in specs)
        if tasks is None:
            tasks = subjects
        require(tasks == subjects and len(set(tasks)) == len(tasks) == len(test_sizes) == 57,
                'HELM subject alignment mismatch')
        orig = overall_by_name[label]
        require(set(orig['run_spec_names']) == set(used_runs) == set(row[1]['run_spec_names']),
                'HELM subject runs do not match aggregate runs')
        recs.append({'id': eid, 'label': label, 'fullname': eid, 'provider': eid.split('_', 1)[0]})
        rows.append([c['value'] for c in row[2:]])
        official.append([row[1]['value'], orig['value']])
    order = sorted(range(len(recs)), key=lambda i: recs[i]['id'])
    recs = [recs[i] for i in order]
    scores = np.array(rows, dtype=float)[order]
    counts = np.array([test_sizes[t] for t in tasks], dtype=np.int64)
    correct = np.rint(scores * counts).astype(np.int64)
    residual = float(np.max(np.abs(scores * counts - correct)))
    error = np.max(np.abs(scores.mean(axis=1)[:, None] - np.array(official)[order]), axis=0)
    require(residual < 1e-10 and np.max(error) < 1e-12, 'HELM means or EM counts do not reproduce')
    return Data('helm', tasks, [r['id'] for r in recs], scores, recs,
                {'release': 'v1.13.0', 'date': summary['date'],
                 'identity': 'model key of the unique MMLU test run spec per subject',
                 'official_max_abs_error_native': dict(zip(['compact', 'overall'], error.tolist())),
                 'subject_test_counts': dict(zip(tasks, counts.tolist())),
                 'max_abs_correct_count_residual': residual}, counts=counts, correct=correct)


def open_llm(root):
    table = pq.read_table(input_file(root, 'open_llm.parquet')).sort_by([('eval_name', 'ascending')])
    scores = np.column_stack([table[c].to_numpy() for c in TASKS_HF]) / 100
    raw = np.column_stack([table[c + ' Raw'].to_numpy() for c in TASKS_HF])
    error = float(np.max(np.abs((scores * 100).mean(axis=1) - table['Average ⬆️'].to_numpy())))
    require(error < 1e-10 and np.all((0 <= raw) & (raw <= 1)), 'HF official mean or raw range mismatch')
    transforms = {TASKS_HF[j]: float(np.max(np.abs(scores[:, j] - forward(raw[:, j], b))))
                  for j, b in FLOORS.items()}
    require(max(transforms.values()) < 1e-12, 'HF controlled raw-to-display mapping mismatch')
    implied = {}
    for j in (1, 4):
        valid = (scores[:, j] > 0) & (scores[:, j] < 1)
        b = (raw[valid, j] - scores[valid, j]) / (1 - scores[valid, j])
        implied[TASKS_HF[j]] = {'interior_count': int(valid.sum()), 'min': float(b.min()), 'max': float(b.max())}
    keys = {'eval_name': 'id', 'fullname': 'fullname', 'Flagged': 'flagged',
            'Submission Date': 'submission_date', 'Precision': 'precision', 'Model sha': 'model_sha',
            'Available on the hub': 'available_on_hub'}
    recs = [{keys[k]: v for k, v in row.items()} for row in table.select(list(keys)).to_pylist()]
    return Data('open_llm', TASKS_HF, [r['id'] for r in recs], scores, recs,
                {'release': '9c09a7cae43334062a82cb164f2ef255013dafa2', 'date': '2025-03-20',
                 'identity': 'eval_name', 'official_max_abs_error_native': {'Average': error},
                 'flagged': sum(r['flagged'] for r in recs), 'precision_counts': dict(Counter(r['precision'] for r in recs)),
                 'controlled_raw_max_abs_error_0_1': transforms, 'implied_floor_unmapped': implied}, raw=raw)


def forward(x, floor):
    return np.clip((x - floor) / (1 - floor), 0, 1)


def load(root, board):
    data = {'helm': helm, 'open_llm': open_llm}[board](root)
    require(len(set(data.ids)) == len(data.ids), 'entrant IDs are not unique')
    require(np.all((0 <= data.scores) & (data.scores <= 1)), 'missing/non-finite/out-of-range display score')
    names = Counter(r['fullname'] for r in data.records)
    vectors = Counter(tuple(row) for row in data.scores)
    data.info.update(entrants=len(data.ids), distinct_fullnames=len(names),
                     repeated_fullname_groups=sum(n > 1 for n in names.values()),
                     entrants_in_repeated_fullname_groups=sum(n for n in names.values() if n > 1),
                     repeated_vectors=sum(n > 1 for n in vectors.values()),
                     entrants_in_repeated_vectors=sum(n for n in vectors.values() if n > 1),
                     tasks=list(data.tasks))
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--inputs', default=Path('inputs-local'), type=Path)
    args = ap.parse_args()
    for f in SOURCES:
        print(input_file(args.inputs, f, download=True))
    for board in ('helm', 'open_llm'):
        print(json.dumps(load(args.inputs, board).info, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
