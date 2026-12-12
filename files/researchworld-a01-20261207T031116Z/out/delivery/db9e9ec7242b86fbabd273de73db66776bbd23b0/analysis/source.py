"""Retrieve only immutable source objects and independently reconstruct native means."""
import argparse
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np
import pyarrow.parquet as pq

HELM_BASE = 'https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/'
OLL_SHA = '9c09a7cae43334062a82cb164f2ef255013dafa2'
SOURCES = {
    'mmlu_categories.py': ('https://raw.githubusercontent.com/hendrycks/test/1668818d3b9730255f587f72792441528b991b80/categories.py',
                           'e977fffa5356ab73c7da5e55003af48c2dcc6bf32155c787d0c0f42e76844f76'),
    'helm.json': (HELM_BASE + 'groups/json/mmlu_subjects_accuracy.json',
                  '52aab598045fb2678d5328dc00be919dd1855bea7b1cd050bde17bc04f43976b'),
    'helm_summary.json': (HELM_BASE + 'summary.json',
                          'd4eb487e79bcdd7329bdcb10f5116364c2501842fe5e58da6e0bd717f90ee71e'),
    'oll.parquet': (f'https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/{OLL_SHA}/data/train-00000-of-00001.parquet',
                    'f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5'),
}
OLL_TASKS = ('IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO')
SCALE = 10**12


@dataclass
class Board:
    name: str
    ids: tuple
    tasks: tuple
    raw: tuple
    names: tuple
    flags: tuple
    links: tuple
    audit: dict


def checked(root, name, fetch=False):
    url, expected = SOURCES[name]
    path = Path(root) / name
    if fetch and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        stage = path.with_suffix('.part')
        subprocess.run(['curl', '--fail', '--silent', '--show-error', '--location', '--retry', '2',
                        '--max-time', '120', '--output', str(stage), url], check=True)
        if sha256(stage.read_bytes()).hexdigest() != expected:
            raise ValueError(f'Unrecognized download: {name}')
        stage.replace(path)
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f'Unrecognized input: {name}')
    return path


def integer_matrix(raw, scale):
    return np.array([[round(v * scale) for v in row] for row in raw], dtype=np.int64)


def load(root, name):
    data = []
    if name == 'helm113':
        src = 'helm.json'
        version = json.loads(checked(root, 'helm_summary.json').read_text())
        assert version['release'] == 'v1.13.0' and version['date'] == '2025-01-10'
        h = json.loads(checked(root, src).read_text(), parse_float=Decimal)
        assert h['header'][1]['value'] == 'MMLU All Subjects - EM'
        assert all(c['metadata']['metric'] == 'EM' and not c['lower_is_better'] for c in h['header'][1:])
        tasks = tuple(c['metadata']['run_group'] for c in h['header'][2:])
        assert len(set(tasks)) == len(tasks) == 57
        rows = h['rows']
        for r in rows:
            assert len(r) == len(tasks) + 2
            data.append((r[0]['value'], [c.get('value') for c in r[2:]], r[1].get('value'),
                         r[0]['value'], False, r[1].get('run_spec_names', [])))
        norm = 1
    elif name == 'ollv2':
        src = 'oll.parquet'
        version = {'release': OLL_SHA, 'date': '2025-03-20'}
        tasks = OLL_TASKS
        rows = pq.read_table(checked(root, src), columns=[*tasks, 'eval_name', 'fullname', 'Flagged',
                                                       'Average ⬆️', 'Model sha']).to_pylist()
        assert all(isinstance(r['Flagged'], bool) for r in rows)
        for r in rows:
            data.append((r['eval_name'], [r[t] for t in tasks], r['Average ⬆️'],
                         r['fullname'], r['Flagged'], r['Model sha']))
        norm = 100
    else:
        raise ValueError(name)
    data.sort(key=lambda r: r[0])
    assert all(isinstance(r[0], str) and r[0] for r in data)
    assert len({r[0] for r in data}) == len(data)
    ids, values, names, flags, links, excluded, diffs = [], [], [], [], [], [], []
    for i, x, avg, model, flag, run in data:
        if any(v is None or not np.isfinite(float(v)) for v in x):
            excluded.append([i, 'nonfinite_or_missing'])
            continue
        raw = tuple(Fraction(v) / norm for v in x)
        if any(not (0 <= v <= 1) for v in raw):
            excluded.append([i, 'out_of_range'])
            continue
        error = abs(sum(raw) / len(raw) - Fraction(avg) / norm)
        diffs.append(error)
        ids.append(i); values.append(raw); names.append(model); flags.append(flag); links.append(run)
    assert max(diffs) < Fraction(1, 10**14)
    audit = dict(**version, source=src, source_url=SOURCES[src][0], source_sha256=SOURCES[src][1],
                 source_rows=len(data), complete_finite_in_range=len(ids), tasks=list(tasks),
                 native_mean_max_error_as_fraction_of_scale=float(max(diffs)),
                 source_eligibility_exclusions=excluded, flagged_ids=[i for i, f in zip(ids, flags) if f])
    if name == 'helm113':
        audit['source_summary_url'], audit['source_summary_sha256'] = SOURCES['helm_summary.json']
    return Board(name, tuple(ids), tasks, tuple(values), tuple(names), tuple(flags), tuple(links), audit)


def matrix_audit(board, keep, cols, scale, x):
    fingerprint = sha256()
    fingerprint.update(json.dumps([scale, [board.ids[i] for i in keep], [board.tasks[j] for j in cols]],
                                  ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
    fingerprint.update(x.astype('<i8').tobytes(order='C'))
    loss = max(abs(Fraction(int(x[a, b]), scale) - board.raw[i][j])
               for a, i in enumerate(keep) for b, j in enumerate(cols))
    assert loss <= Fraction(1, 2 * scale)
    return dict(matrix_sha256=fingerprint.hexdigest(), scale=scale,
                raw_to_lattice_max_error=float(loss), raw_to_lattice_max_error_exact=str(loss))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache', type=Path, required=True)
    p.add_argument('--fetch', action='store_true')
    a = p.parse_args()
    for src in SOURCES:
        print(checked(a.cache, src, a.fetch))
    for name in ('helm113', 'ollv2'):
        print(json.dumps(load(a.cache, name).audit, ensure_ascii=False))
