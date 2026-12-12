"""Acquire pinned score-only snapshots; parse complete-case score panels."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import re
import urllib.parse
import urllib.request

import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
HF_SHA = '9c09a7cae43334062a82cb164f2ef255013dafa2'
HF_URL = f'https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/{HF_SHA}/data/train-00000-of-00001.parquet'
HF_TASKS = ('IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO')
HELM_PREFIX = 'mmlu/benchmark_output/releases/v1.13.0/'
HELM_URL = 'https://storage.googleapis.com/crfm-helm-public/' + HELM_PREFIX
LIST_URL = 'https://storage.googleapis.com/storage/v1/b/crfm-helm-public/o?' + urllib.parse.urlencode({
    'prefix': HELM_PREFIX + 'groups/json/mmlu_mmlu', 'fields': 'items(name,generation),nextPageToken'})
SUBJECT = re.compile(r'mmlu_mmlu_subject:([a-z_]+)\.json')


@dataclass
class Panel:
    name: str
    tasks: tuple
    rows: dict  # evaluation key -> tuple of exact unit-scale scores
    metadata: dict
    flow: dict
    native: dict
    auxiliary: dict


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def load(path):
    return json.loads(path.read_text(encoding='utf-8'), parse_float=Decimal)


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'paired-frontier-reproduction/1'}), timeout=30) as response:
        return response.read()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def discover():
    listing = json.loads(get(LIST_URL))
    assert not listing.get('nextPageToken')
    items = {item['name'].removeprefix(HELM_PREFIX): item['generation'] for item in listing['items']}
    assert len(items) == 58 and 'groups/json/mmlu_mmlu.json' in items
    assert sum(bool(SUBJECT.fullmatch(Path(name).name)) for name in items) == 57
    records = {'hf.parquet': {'url': HF_URL}, 'helm-summary.json': {'url': HELM_URL + 'summary.json'}}
    records.update({'helm/' + Path(name).name: {'url': HELM_URL + name, 'generation': gen} for name, gen in items.items()})
    return records


def acquire(cache, make_lock=False):
    lock = HERE / 'source-lock.json'
    records = discover() if make_lock else json.loads(lock.read_text())

    def verified(item):
        name, rec = item
        dest = cache / name
        if not dest.is_file():
            data = get(rec['url'])
            if 'sha256' in rec and digest(data) != rec['sha256']:
                raise ValueError(f'checksum mismatch: {name}')
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        data = dest.read_bytes()
        actual = {'sha256': digest(data), 'bytes': len(data)}
        if not make_lock:
            assert all(actual[k] == rec[k] for k in actual), name
        return name, {**rec, **actual}

    with ThreadPoolExecutor(max_workers=8) as pool:
        checked = dict(pool.map(verified, sorted(records.items())))
    if make_lock:
        dump(lock, checked)
    return checked


def verify(cache):
    records = json.loads((HERE / 'source-lock.json').read_text())
    for name, rec in records.items():
        data = (cache / name).read_bytes()
        assert len(data) == rec['bytes'] and digest(data) == rec['sha256'], name


def valid(x, scale=1):
    return isinstance(x, (Decimal, int, float)) and math.isfinite(x) and 0 <= x <= scale


def hf(cache, flags=False, raw=False):
    tasks = tuple(task + (' Raw' if raw else '') for task in HF_TASKS)
    columns = ('eval_name', 'fullname', 'Model sha', 'Precision', 'Flagged', 'Available on the hub',
               'Average ⬆️', 'Submission Date') + tasks
    inputs = pq.read_table(cache / 'hf.parquet', columns=list(columns)).to_pylist()
    groups = defaultdict(list)
    flow = Counter(input_rows=len(inputs))
    rejected = []
    for r in inputs:
        key = r['eval_name']
        if not key or not r['fullname'] or not r['Precision']:
            flow['invalid_identity_rows'] += 1
            rejected.append((key, 'invalid_identity'))
            continue
        groups[key].append(r)
    flow['distinct_source_keys'] = len(groups)
    panel = Panel('hf', tasks, {}, {}, flow, {}, {'excluded': rejected})
    for key, group in sorted(groups.items()):
        unique = [r for i, r in enumerate(group) if r not in group[:i]]
        flow['identical_duplicate_rows'] += len(group) - len(unique)
        if len(unique) > 1:
            flow['conflicting_keys'] += 1
            rejected.append((key, 'conflicting_key'))
            continue
        r, = unique
        if not all(valid(r[t], 1 if raw else 100) for t in tasks):
            flow['invalid_score_keys'] += 1
            rejected.append((key, 'invalid_score'))
            continue
        if not flags and r['Flagged'] is not False:
            flow['flagged_or_unknown_keys'] += 1
            rejected.append((key, 'flagged_or_unknown'))
            continue
        panel.rows[key] = tuple(F(r[t]) / (1 if raw else 100) for t in tasks)
        panel.metadata[key] = dict(model=r['fullname'], revision=r['Model sha'], precision=r['Precision'],
                                   flagged=r['Flagged'], available=r['Available on the hub'], submission=r['Submission Date'])
        if valid(r['Average ⬆️'], 100):
            panel.native[key] = F(r['Average ⬆️']) / 100
    flow['eligible_keys'] = len(panel.rows)
    flow['eligible_distinct_model_names'] = len({r['model'] for r in panel.metadata.values()})
    flow['eligible_unavailable_keys'] = sum(not r['available'] for r in panel.metadata.values())
    return panel


def spec(s):
    prefix, settings = s.split(':', 1)
    values = dict(item.split('=', 1) for item in settings.split(','))
    assert prefix == 'mmlu' and values['groups'] == 'mmlu_' + values['subject']
    subject = values.pop('subject')
    values.pop('groups')
    return '|'.join(f'{k}={v}' for k, v in sorted(values.items())), subject, values


def helm(cache):
    release = load(cache / 'helm-summary.json')
    assert release['release'] == 'v1.13.0' and release['date'] == '2025-01-10'
    tables = {SUBJECT.fullmatch(p.name)[1]: p for p in (cache / 'helm').glob('mmlu_mmlu_subject:*.json')}
    assert len(tables) == 57
    tasks = tuple(sorted(tables))
    scores, native, metadata, duplicates, conflicts = defaultdict(dict), {}, {}, [], set()
    exact_counts, expected, source_rows, invalid = defaultdict(dict), {}, Counter(), []
    for subject, path in [*sorted(tables.items()), (None, cache / 'helm/mmlu_mmlu.json')]:
        data = load(path)
        header = [h['value'] for h in data['header']]
        assert data['name'] == ('mmlu' + ('_subject:'+subject if subject else ''))
        mi, ei, ni = (header.index(h) for h in ('Model', 'EM', '# eval'))
        source_rows[subject or 'aggregate'] = len(data['rows'])
        for r in data['rows']:
            model, em, n = r[mi], r[ei], r[ni]
            specs = [spec(s) for s in (model.get('run_spec_names') or em.get('run_spec_names') or n.get('run_spec_names') or [])]
            keys = {key for key, _, _ in specs}
            assert len(keys) == 1 and (subject is None or [s for _, s, _ in specs] == [subject]), (subject, keys)
            key, _, values = specs[0]
            md = dict(model=values['model'], label=model['value'], **{k:v for k,v in values.items() if k != 'model'})
            assert metadata.setdefault(key, md) == md
            x = em['value']
            if not valid(x):
                invalid.append((key, subject))
                continue
            x = F(x)
            if subject is None:
                assert key not in native
                native[key] = x
                expected[key] = {s for _, s, _ in specs}
                continue
            value = (x, n['value'])
            if subject in scores[key]:
                if value == scores[key][subject]:
                    duplicates.append((key, subject))
                else:
                    conflicts.add(key)
            else:
                scores[key][subject] = value
                count = n['value']
                if valid(count, math.inf) and count > 0 and count == int(count):
                    num = round(x * int(count))
                    if float(F(num, int(count))) == float(x):
                        exact_counts[key][subject] = (num, int(count))
    eligible = {key: tuple(scores[key][t][0] for t in tasks) for key in sorted(metadata)
                if key not in conflicts and all(t in scores[key] for t in tasks)}
    for key in eligible:
        assert key in expected and expected[key] == set(tasks), key
    flow = dict(source_rows_by_table=dict(source_rows), distinct_source_keys=len(metadata),
                identical_duplicate_cells=len(duplicates), conflicting_keys=len(conflicts),
                invalid_score_cells=len(invalid), incomplete_nonconflicting_keys=len(metadata.keys()-eligible.keys()-conflicts),
                eligible_keys=len(eligible), eligible_distinct_model_names=len({metadata[k]['model'] for k in eligible}))
    return Panel('helm', tasks, eligible, {k:metadata[k] for k in eligible}, flow, {k:native[k] for k in eligible},
                 dict(exact_counts=exact_counts, excluded=[(k, 'conflict' if k in conflicts else 'incomplete')
                       for k in sorted(metadata.keys()-eligible.keys())], invalid=invalid))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--make-lock', action='store_true', help='maintainer only: freeze observed public object bytes')
    args = parser.parse_args()
    checked = acquire(args.cache, args.make_lock)
    print(f'checked {len(checked)} input files ({sum(r["bytes"] for r in checked.values())} bytes)')
    for p in (helm(args.cache), hf(args.cache)):
        print(p.name, len(p.tasks), len(p.rows), len(p.native), p.flow)
