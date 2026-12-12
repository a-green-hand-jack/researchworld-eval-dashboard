"""Fetch pinned public aggregate score data and validate row and task identities."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
import json
import re

import numpy as np
import pyarrow.parquet as pq

HELM = 'https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/'
HF = 'https://huggingface.co/datasets/'
OPEN_REV = '9c09a7cae43334062a82cb164f2ef255013dafa2'
MMLU_CARD_REV = 'c30699e8356da336a370243923dbaf21066bb9fe'
SOURCES = {
    'helm.json': (HELM + 'groups/json/mmlu_subjects_accuracy.json',
                  '52aab598045fb2678d5328dc00be919dd1855bea7b1cd050bde17bc04f43976b'),
    'helm-summary.json': (HELM + 'summary.json',
                          'd4eb487e79bcdd7329bdcb10f5116364c2501842fe5e58da6e0bd717f90ee71e'),
    'helm-overall.json': (HELM + 'groups/json/mmlu_mmlu.json',
                          'f2242d447fb7ef7991ee2443683ef73c829b3a8ee3be2373a9acf6829bf29c7d'),
    'open.parquet': (HF + f'open-llm-leaderboard/contents/resolve/{OPEN_REV}/data/train-00000-of-00001.parquet',
                     'f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5'),
    'mmlu-card.md': (HF + f'cais/mmlu/resolve/{MMLU_CARD_REV}/README.md',
                     '665eef35ecd8a89037c1e4f1e1a0d7fd4c154edc04c81cea5634ace2d3e96953'),
}
OPEN_TASKS = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']
OPEN_ELIGIBLE = (0, 2, 3, 5)
OPEN_BASES = np.array([0, 0, .25, .10])


@dataclass
class Scores:
    name: str
    tasks: list[str]
    entries: list[dict]
    shown: np.ndarray  # all score arrays on [0,1]
    raw: np.ndarray | None
    counts: np.ndarray | None
    source_checks: dict


def fetch(cache):
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in SOURCES.items():
        p = cache / name
        if not p.is_file():
            with urlopen(url, timeout=75) as r:
                data = r.read()
            if sha256(data).hexdigest() != digest:
                raise ValueError(f'unexpected response digest at {url}')
            p.write_bytes(data)
        if sha256(p.read_bytes()).hexdigest() != digest:
            raise ValueError(f'checksum mismatch: {p}')
    return cache


def run_fields(cell):
    names = set(cell['run_spec_names'])
    assert len(names) == 1
    run, = names
    fields = dict(part.split('=', 1) for part in run.removeprefix('mmlu:').split(','))
    assert fields['eval_split'] == 'test' and fields['method'] == 'multiple_choice_joint'
    assert fields['groups'] == 'mmlu_' + fields['subject']
    return fields['model'], fields['subject']


def helm(cache):
    data = json.loads((cache / 'helm.json').read_text())
    summary = json.loads((cache / 'helm-summary.json').read_text())
    assert summary['release'] == 'v1.13.0' and summary['date'] == '2025-01-10'
    all_table = json.loads((cache / 'helm-overall.json').read_text())
    names = [c['value'] for c in data['header']]
    assert names[:2] == ['Model', 'MMLU All Subjects - EM']
    assert all(c['metadata']['metric'] == 'EM' and not c['lower_is_better'] for c in data['header'][1:])
    assert all_table['header'][1]['value'] == 'EM'
    def overall_row(row):
        fields = [run_fields({'run_spec_names': [s]}) for s in row[1]['run_spec_names']]
        return fields, row[1]['value']

    overall = {}
    for row in all_table['rows']:
        fields, score = overall_row(row)
        models, subjects = zip(*fields)
        assert len(set(models)) == 1 and len(set(subjects)) == 57 and models[0] not in overall
        overall[models[0]] = score
    tasks = [run_fields(c)[1] for c in data['rows'][0][2:]]
    assert len(set(tasks)) == 57
    scores, official, entries, overall_errors = [], [], [], []
    for row in data['rows']:
        fields = [run_fields(c) for c in row[2:]]
        models, subjects = zip(*fields)
        assert len(set(models)) == 1 and list(subjects) == tasks
        full_fields, off = overall_row(row)
        assert set(full_fields) == set(fields)
        overall_errors.append(abs(row[1]['value'] - overall[models[0]]))
        entries.append({'id': models[0], 'label': row[0]['value']})
        official.append(off)
        scores.append([c['value'] for c in row[2:]])
    x = np.array(scores)
    residual = float(np.max(np.abs(x.mean(axis=1) - official)))
    assert max(residual, max(overall_errors)) < 1e-12 and set(overall) == {e['id'] for e in entries}
    # Read only counts from the pinned dataset-card front matter. No items fetched.
    card = (cache / 'mmlu-card.md').read_text().split('---', 2)[1]
    test_counts = {}
    for match in re.finditer(r'^- config_name: (\w+)\n((?:(?!^- config_name:)[\s\S])*)', card, re.M):
        subject, definition = match.groups()
        found = re.findall(r'^  - name: test\n    num_bytes: [^\n]+\n    num_examples: (\d+)\n', definition, re.M)
        if found:
            count, = found
            test_counts[subject] = int(count)
    counts = np.array([test_counts[t] for t in tasks], dtype=np.int64)
    errors = float(np.max(np.abs(x * counts - np.rint(x * counts))))
    assert errors < 1e-9
    return Scores('helm', tasks, entries, x, None, counts, {
        'version': summary['release'], 'snapshot_date': summary['date'],
        'row_mean_max_abs_error_0_1': residual,
        'separate_overall_cell_max_abs_error_0_1': max(overall_errors),
        'mmlu_card_revision': MMLU_CARD_REV, 'test_counts': counts.tolist(),
        'max_whole_answer_residual': errors, 'source_rows': len(entries),
        'task_labels': [s.removesuffix(' - EM') for s in names[2:]],
    })


def open_llm(cache):
    meta = ['eval_name', 'fullname', 'Model sha', 'Flagged', 'Precision', 'Submission Date', 'Available on the hub']
    raw_columns = [f'{t} Raw' for t in OPEN_TASKS]
    data = pq.read_table(cache / 'open.parquet', columns=meta + OPEN_TASKS + raw_columns + ['Average ⬆️']).to_pydict()
    x = np.array([data[t] for t in OPEN_TASKS]).T / 100
    raw = np.array([data[t] for t in raw_columns]).T
    official = np.array(data['Average ⬆️']) / 100
    entries = [{('id' if k == 'eval_name' else k): v for k, v in zip(meta, row)}
               for row in zip(*(data[k] for k in meta), strict=True)]
    assert all(e['id'] and e['fullname'] and isinstance(e['Flagged'], bool) for e in entries)
    err = float(np.max(np.abs(x.mean(axis=1) - official)))
    mapping = np.clip((raw[:, OPEN_ELIGIBLE] - OPEN_BASES) / (1 - OPEN_BASES), 0, 1)
    maperr = float(np.max(np.abs(mapping - x[:, OPEN_ELIGIBLE])))
    assert max(err, maperr) < 1e-12
    return Scores('open', OPEN_TASKS, entries, x, raw, None, {
        'version': OPEN_REV, 'snapshot_date': '2025-03-20', 'row_mean_max_abs_error_0_1': err,
        'raw_to_display_max_abs_error_0_1': maperr, 'eligible_task_indices': list(OPEN_ELIGIBLE),
        'raw_to_display_chance_floors': OPEN_BASES.tolist(), 'source_rows': len(entries),
        'flagged_rows': sum(e['Flagged'] for e in entries),
        'unavailable_on_hub': sum(not e['Available on the hub'] for e in entries),
        'distinct_fullname': len(set(data['fullname'])),
        'distinct_fullname_model_sha': len(set(zip(data['fullname'], data['Model sha'], strict=True))),
        'distinct_display_vectors_at_source_precision': len(np.unique(x, axis=0)),
    })


def load(cache):
    cache = fetch(cache)
    sources = [helm(cache), open_llm(cache)]
    for src in sources:
        assert len({e['id'] for e in src.entries}) == len(src.shown)
        for x in [src.shown] + ([] if src.raw is None else [src.raw]):
            assert x.shape == (len(src.entries), len(src.tasks))
            assert np.isfinite(x).all() and (x >= 0).all() and (x <= 1).all()
    return sources


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cache', default='cache', type=Path)
    for src in load(ap.parse_args().cache):
        print(src.name, json.dumps(src.source_checks))
