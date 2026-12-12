"""Schema, row identities and transformation checks for pinned source snapshots."""
from dataclasses import dataclass, replace
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import yaml

from .fetch import FILES, verify

OPEN_TASKS = ('IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO')
# NaN means no validated one-column transform, not a fitted chance baseline.
OPEN_CHANCE = np.array([0, np.nan, 0, .25, np.nan, .10])


@dataclass
class Data:
    board: str
    ids: np.ndarray
    models: np.ndarray
    tasks: np.ndarray
    source: np.ndarray
    published: np.ndarray
    flagged: np.ndarray
    raw: np.ndarray | None = None
    denominators: np.ndarray | None = None
    sha: np.ndarray | None = None
    available: np.ndarray | None = None

    def select(self, rows=slice(None), cols=slice(None)):
        return replace(self, ids=self.ids[rows], models=self.models[rows],
                       tasks=self.tasks[cols], source=self.source[rows][:, cols],
                       published=self.published[rows], flagged=self.flagged[rows],
                       raw=None if self.raw is None else self.raw[rows][:, cols],
                       denominators=None if self.denominators is None else self.denominators[cols],
                       sha=None if self.sha is None else self.sha[rows],
                       available=None if self.available is None else self.available[rows])


def _read(root, file):
    return json.loads((root / file).read_text())


def _parse_run(name):
    prefix, args = name.split(':', 1)
    assert prefix == 'mmlu'
    fields = dict(s.split('=', 1) for s in args.split(','))
    assert set(fields) == {'subject', 'method', 'model', 'eval_split', 'groups'}
    assert fields['eval_split'] == 'test'
    assert fields.pop('groups') == 'mmlu_' + fields['subject']
    return fields.pop('subject'), ','.join(f'{x}={fields[x]}' for x in ('model', 'method', 'eval_split'))


def _helm(root):
    summary = _read(root, 'helm_summary.json')
    assert (summary['release'], summary['date']) == ('v1.13.0', '2025-01-10')
    compact = _read(root, 'helm_subjects.json')
    header = [x['value'] for x in compact['header']]
    assert header[:2] == ['Model', 'MMLU All Subjects - EM']
    assert len(header) == 59 and all(x.endswith(' - EM') for x in header[2:])
    official = _read(root, 'helm_overall.json')
    assert [x['value'] for x in official['header'][:2]] == ['Model', 'EM']
    means = {}
    for r in official['rows']:
        parsed = [_parse_run(run) for run in r[1]['run_spec_names']]
        assert len(parsed) == 57 and len({s for s, _ in parsed}) == 57
        i, = {i for _, i in parsed}
        assert i not in means
        means[i] = r[1]['value']
    ids, models, values, published, tasks = [], [], [], [], None
    for r in compact['rows']:
        assert len(r) == len(header)
        # Compact release cell duplicates in descriptive counts need not be
        # duplicate entrants; the run-spec identifiers must be unambiguous.
        parsed = [_parse_run(next(iter(set(c['run_spec_names'])))) for c in r[2:]]
        assert all(len(set(c['run_spec_names'])) == 1 for c in r[2:])
        i, = {i for _, i in parsed}
        assert i not in ids
        subjects = [s for s, _ in parsed]
        assert len(set(subjects)) == 57
        assert subjects == tasks or tasks is None
        assert {(s, i) for s in subjects} == {_parse_run(name) for name in r[1]['run_spec_names']}
        tasks = subjects
        ids.append(i)
        models.append(r[0]['value'])
        values.append([c['value'] for c in r[2:]])
        published.append(r[1]['value'])
    assert set(means) == set(ids)
    values, published = np.array(values), np.array(published)
    joined_official = np.array([means[i] for i in ids])
    compact_resid = np.max(np.abs(values.mean(axis=1) - published)).item()
    separate_resid = np.max(np.abs(values.mean(axis=1) - joined_official)).item()
    assert max(compact_resid, separate_resid) < 1e-12
    # Card front matter only. No item text or individual predictions are fetched.
    card = yaml.safe_load((root / 'mmlu_card.md').read_text().split('---', 2)[1])
    counts = {c['config_name']: next(s['num_examples'] for s in c['splits'] if s['name'] == 'test')
              for c in card['dataset_info'] if c['config_name'] in tasks}
    denominators = np.array([counts[t] for t in tasks])
    ncorrect = values * denominators
    resid = np.max(np.abs(ncorrect - np.rint(ncorrect))).item()
    assert resid < 1e-10
    d = Data('helm', np.array(ids), np.array(models), np.array(tasks), values, joined_official,
             np.zeros(len(ids), dtype=bool), denominators=denominators)
    meta = {'date': summary['date'], 'version': summary['release'],
            'identity': 'unique (model, method, eval_split) from joined subject run specs',
            'mean_abs_max_error_0_to_1': separate_resid,
            'mean_abs_max_error_compact_0_to_1': compact_resid,
            'max_abs_count_residual': resid, 'subject_test_counts': counts}
    return d, meta


def _open(root):
    raw_cols = [f'{t} Raw' for t in OPEN_TASKS]
    q = pq.read_table(root / 'openllm.parquet', columns=['eval_name', 'fullname', 'Flagged',
                      'Available on the hub', 'Model sha', 'Average ⬆️', *OPEN_TASKS, *raw_cols])
    assert not any(col.null_count for col in q.columns)
    x = np.column_stack([q[t].to_numpy() for t in OPEN_TASKS])
    raw = np.column_stack([q[t].to_numpy() for t in raw_cols])
    ids = np.array(q['eval_name'].to_pylist())
    published = q['Average ⬆️'].to_numpy()
    if not np.all((0 <= x) & (x <= 100)) or not np.all((0 <= raw) & (raw <= 1)):
        raise ValueError('Open score outside native scale')
    resid = np.max(np.abs(x.mean(axis=1) - published)).item()
    assert resid < 1e-9
    subset = np.isfinite(OPEN_CHANCE)
    b = OPEN_CHANCE[subset]
    err = np.max(np.abs(np.clip((raw[:, subset] - b)/(1-b), 0, 1) - x[:, subset]/100), axis=0)
    assert err.max() < 1e-12
    incompatible = {}
    for t in ('BBH', 'MUSR'):
        j = OPEN_TASKS.index(t)
        display = x[:, j] / 100
        take = (display > 0) & (display < 1)
        floor = (raw[take, j] - display[take]) / (1 - display[take])
        incompatible[t] = {'implied_floor_min': float(floor.min()), 'implied_floor_max': float(floor.max()),
                           'nonzero_non_ceiling_rows': int(take.sum())}
    d = Data('openllm', ids, np.array(q['fullname'].to_pylist()), np.array(OPEN_TASKS),
             x/100, published/100, q['Flagged'].to_numpy(), raw, sha=np.array(q['Model sha'].to_pylist()),
             available=q['Available on the hub'].to_numpy())
    meta = {'date': '2025-03-20', 'version': '9c09a7cae43334062a82cb164f2ef255013dafa2',
            'identity': 'unique eval_name; distinct evaluation variants of fullname retained',
            'mean_abs_max_error_0_to_1': resid/100, 'mean_abs_max_error_native_display': resid,
            'validated_transform_max_error_0_to_1': {str(t): float(e) for t, e in zip(d.tasks[subset], err)},
            'not_single_affine_transform': incompatible}
    return d, meta


def load(root, board):
    root = Path(root)
    verify(root)
    d, meta = {'helm': _helm, 'openllm': _open}[board](root)
    assert len(np.unique(d.ids)) == len(d.ids)
    assert np.all(np.isfinite(d.source)) and np.all((0 <= d.source) & (d.source <= 1))
    _, counts = np.unique(d.models, return_counts=True)
    _, score_counts = np.unique(d.source, axis=0, return_counts=True)
    meta.update(entrants=len(d.ids), model_labels=len(counts),
                repeated_model_labels=int(np.sum(counts > 1)), entrants_with_repeated_label=int(counts[counts > 1].sum()),
                repeated_full_score_vectors=int(np.sum(score_counts > 1)),
                entrants_with_repeated_score_vector=int(score_counts[score_counts > 1].sum()),
                hub_available=int(d.available.sum()) if d.available is not None else None,
                flagged=int(d.flagged.sum()), task_count=len(d.tasks), tasks=d.tasks.tolist(), incomplete=0,
                source_files={k: {'url': u, 'sha256': h} for k, (u, h) in FILES.items()
                              if (board == 'helm') == (k != 'openllm.parquet')})
    return d, meta


def quantize(values, q):
    # Numeric source values are binary64; np.rint is round-to-nearest / ties-to-even.
    return np.rint(q * values).astype(np.int64)
