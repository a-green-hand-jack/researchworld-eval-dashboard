"""Source-score parsing and metadata-only canonicalization, with exclusion counters."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re
import tarfile

import numpy as np
import pandas as pd

from .acquire import verify

TASKS = json.loads(Path(__file__).with_name('mteb_tasks.json').read_text())
OPEN = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']
OPEN_METRIC = ['strict instruction-following composite', 'multiple-choice accuracy composite',
               'math exact match', 'multiple-choice accuracy composite',
               'multiple-choice accuracy composite', 'multiple-choice accuracy']
DIGEST = re.compile(r'[a-f0-9]{40}')
REPO = re.compile(r'[\w.-]+/[\w.-]+', flags=re.ASCII)


class Components:
    def __init__(self):
        self.parent = {}

    def root(self, x):
        self.parent.setdefault(x, x)
        while x != self.parent[x]:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def join(self, x, y):
        a, b = sorted((self.root(x), self.root(y)))
        self.parent[b] = a


def model_id(text):
    return str(text).strip().casefold()


def valid_revision(text):
    return DIGEST.fullmatch(str(text).casefold()) is not None


def parse_parent(field, child, open_board=False):
    """Conservative literal ID parser; no truncated IDs, sentinel or self edges."""
    names = field if isinstance(field, list) else [field]
    out = []
    for name in names:
        name = model_id(name)
        if open_board:
            name = re.sub(r' \(merge\)$', '', name)
        if name != child and '...' not in name and REPO.fullmatch(name):
            out.append(name)
    return sorted(set(out))


def squash_name(model):
    """Exact publisher + first release-name token, only within MTEB.

    Resolved reported links override this heuristic by joining components; not verified ancestry.
    """
    if '/' not in model:
        return ''
    org, name = model.split('/', 1)
    prefix = re.split(r'[-_.]', name, 1)[0]
    return f'{org}/{prefix}' if len(prefix) >= 2 else ''


def apply_groups(bank, rows, source_meta):
    """Use source-level link union (including unscored ancestors), then optionally coarsen."""
    base, series, coarse = Components(), Components(), Components()
    evidence = defaultdict(set)
    edges = []
    for r in source_meta:
        n, rev = r['id'], r['revision']
        for parent in r['parents']:
            base.join(n, parent)
            evidence[n].add(parent)
            evidence[parent].add(n)
            edges.append((n, parent, 'reported_parent'))
        if valid_revision(rev):
            base.join(n, '~sha:' + rev)
    for r in rows:
        n = r['id']
        series.join(n, base.root(n))
        if bank == 'mteb' and (token := squash_name(n)):
            series.join(n, '~series:' + token)
            r['series_token'] = token
        else:
            r['series_token'] = ''
        r['base_group'] = base.root(n)
        r['reported_link'] = bool(evidence[n])
    for r in rows:
        n = r['id']
        r['group'] = series.root(n)
        coarse.join(n, r['group'])
        value = r['coarse_token']
        if value:
            coarse.join(n, '~coarse:' + value)
    for r in rows:
        r['coarse_group'] = coarse.root(r['id'])
    return pd.DataFrame(edges, columns=['model', 'parent', 'evidence']).drop_duplicates()


def deduplicate(records, prefer):
    """One row per case-insensitive repo ID or exact shared 40-digit revision."""
    identity = Components()
    for r in records:
        if valid_revision(r['revision']):
            identity.join(r['id'], '~sha:' + r['revision'].casefold())
    bins = defaultdict(list)
    for r in records:
        bins[identity.root(r['id'])].append(r)
    rows = [max(rs, key=prefer) for _, rs in sorted(bins.items())]
    return rows


def metric_value(entry, metric):
    """Historical nested and current flattened MTEB output spellings.

    This verifies the reported leaderboard `main_score` rather than changing the metric.
    """
    if metric in entry:
        return entry[metric]
    if metric == 'cosine_spearman':
        return entry.get('cos_sim', {}).get('spearman')
    if metric == 'max_ap':
        return entry.get('max', {}).get('ap')
    if metric == 'max_over_subqueries_map_at_1000':
        # Earlier schema used the unprefixed key for max over subqueries.
        return entry.get('map_at_1000')
    return None


def get_mteb_score(payload, task, spec):
    if payload.get('task_name') != task:
        return None, 'task_name'
    if payload.get('dataset_revision') != spec['dataset']['revision']:
        return None, 'dataset_revision'
    entries = payload.get('scores', {}).get(spec['split'], [])
    matches = [e for e in entries if e.get('hf_subset') == spec['subset']
               and set(e.get('languages') or ()) in ({'eng-Latn'}, {'en'})]
    if len(matches) != 1:
        return None, 'split_subset_language'
    entry = matches[0]
    main, reported = entry.get('main_score'), metric_value(entry, spec['main_score'])
    if not isinstance(main, (float, int)) or not np.isfinite(main) or not spec['metric_lower'] <= main <= 1:
        return None, 'bounds_or_missing_main'
    if not isinstance(reported, (float, int)) or not np.isclose(main, reported, rtol=1e-5, atol=1e-7):
        return None, 'main_metric'
    return 100. * main, 'accepted'


@dataclass
class Bank:
    name: str
    rows: pd.DataFrame
    tasks: pd.DataFrame
    scores: np.ndarray

    def write(self, out):
        out.mkdir(parents=True, exist_ok=True)
        self.rows.to_parquet(out/'rows.parquet', index=False)
        self.tasks.to_csv(out/'tasks.csv', index=False)
        pd.DataFrame(self.scores, columns=self.tasks.task).to_parquet(out/'scores.parquet', index=False)

    @classmethod
    def load(cls, root, name):
        directory = root / name
        rows = pd.read_parquet(directory/'rows.parquet')
        tasks = pd.read_csv(directory/'tasks.csv')
        scores = pd.read_parquet(directory/'scores.parquet')[tasks.task].to_numpy()
        return cls(name, rows, tasks, scores)


def save_bank(name, rows, tasks, source_meta, flow, out, details=None):
    directory = out/name
    directory.mkdir(parents=True, exist_ok=True)
    edge = apply_groups(name, rows, source_meta)
    edge.to_csv(directory/'reported_edges.csv', index=False)
    score = np.asarray([r.pop('scores') for r in rows], dtype=np.float64)
    flow.update(canonical_rows=len(rows), tasks=len(tasks), labels=int(np.isfinite(score).sum()))
    print(name, dict(flow), flush=True)
    (directory/'flow.json').write_text(json.dumps(flow, indent=2, sort_keys=True)+'\n')
    bank = Bank(name, pd.DataFrame(rows), pd.DataFrame(tasks), score)
    bank.write(directory)
    if details is not None:
        pd.DataFrame(details).to_parquet(directory/'raw_record_audit.parquet', index=False)
    for label in ['base_group', 'group', 'coarse_group']:
        mask = np.isfinite(score)
        sizes = bank.rows.assign(labels=mask.sum(axis=1)).groupby(label).agg(
            rows=('id', 'size'), reported_links=('reported_link', 'sum'), labels=('labels', 'sum'))
        sizes.sort_values('rows', ascending=False).to_csv(directory/f'{label}_sizes.csv')
    return bank


def read_mteb(path, out):
    verify(path)
    flow, seen_dirs = Counter(), set()
    packs = defaultdict(lambda: {'meta': None, 'tasks': {}})
    audit = []
    with tarfile.open(path, 'r|gz') as archive:
        for member in archive:
            parts = member.name.split('/')
            if len(parts) > 2 and parts[1] == 'results':
                seen_dirs.add(parts[2])
            if len(parts) != 5 or parts[1] != 'results' or not member.isfile() or not parts[4].endswith('.json'):
                continue
            _, _, model, rev, filename = parts
            task = filename.removesuffix('.json')
            is_meta = task == 'model_meta'
            flow['raw_json_tasks'] += int(not is_meta)
            if not is_meta and task not in TASKS:
                continue
            key = (model, rev)
            try:
                payload = json.load(archive.extractfile(member))
            except (json.JSONDecodeError, UnicodeDecodeError):
                flow['invalid_json'] += 1
                continue
            if is_meta:
                packs[key]['meta'] = payload
                flow['metadata_files'] += 1
            else:
                value, status = get_mteb_score(payload, task, TASKS[task])
                audit.append(dict(model_path=model, revision_path=rev, task=task, status=status,
                                  mteb_version=payload.get('mteb_version'), dataset_revision=payload.get('dataset_revision')))
                flow['task_record_'+status] += 1
                if value is not None:
                    if task in packs[key]['tasks']:
                        raise ValueError(f'Duplicate accepted task file: {key} {task}')
                    packs[key]['tasks'][task] = value
    flow['model_dirs'] = len(seen_dirs)
    flow['revisions_in_catalog_or_with_meta'] = len(packs)
    source_meta, rows = [], []
    tasks = [dict(task=key, block=v['block'], task_type=v['type'], dataset=v['dataset']['path'],
                  dataset_revision=v['dataset']['revision'], subset=v['subset'], split=v['split'],
                  metric=v['main_score'], lower=100*v['metric_lower'], upper=100) for key, v in TASKS.items()]
    for (model, rev), pack in sorted(packs.items()):
        meta = pack['meta'] or {}
        n = model_id(meta.get('name') or model.replace('__', '/', 1))
        row = dict(id=n, revision=rev, model_path=model, release_date=str(meta.get('release_date') or ''),
                   coarse_token=n.split('/')[0] if '/' in n else '',
                   parents=parse_parent(meta.get('adapted_from'), n))
        source_meta.append(row)
        if not pack['tasks']:
            flow['no_accepted_records'] += 1
            continue
        modalities = meta.get('modalities')
        if not modalities or 'text' not in modalities:
            flow['no_documented_text_modality'] += 1
            continue
        if meta.get('is_cross_encoder') is True:
            flow['cross_encoder'] += 1
            continue
        if meta.get('revision') not in (None, rev):
            flow['metadata_revision_disagreement'] += 1
            continue
        row['scores'] = [pack['tasks'].get(t['task'], np.nan) for t in tasks]
        row['valid_records'] = len(pack['tasks'])
        row['multimodal_text'] = len(set(modalities)) > 1
        row['training_disclosure'] = bool(meta.get('training_datasets'))
        rows.append(row)
    flow['accepted_revision_rows'] = len(rows)
    rows = deduplicate(rows, lambda r: (valid_revision(r['revision']), r['valid_records'], r['release_date'],
                                        r['revision'], r['id'], r['model_path']))
    return save_bank('mteb', rows, tasks, source_meta, flow, out, audit)


def read_open(path, out):
    verify(path)
    x = pd.read_parquet(path)
    flow = Counter(raw_rows=len(x), raw_name_count=int(x.fullname.nunique()),
                   raw_revision_count=int(x['Model sha'].nunique()))
    source_meta, rows = [], []
    for index, d in x.iterrows():
        name, rev = model_id(d['fullname']), str(d['Model sha']).casefold()
        if not REPO.fullmatch(name):
            flow['invalid_fullname'] += 1
            continue
        arch = model_id(d['Architecture'])
        row = dict(id=name, revision=rev, source_index=int(index), raw_id=str(d['fullname']),
                   base_field=str(d['Base Model']), architecture=str(d['Architecture']),
                   coarse_token=arch if arch not in {'', '?', 'unknown', 'nan', 'none'} else '',
                   submitted=str(d['Submission Date'] or ''), precision=str(d['Precision']),
                   parents=parse_parent(d['Base Model'], name, open_board=True))
        source_meta.append(row)
        scores = d[[f'{t} Raw' for t in OPEN]].to_numpy(dtype=np.float64)
        if not (np.isfinite(scores) & (scores >= 0) & (scores <= 1)).all():
            flow['bad_or_incomplete_score'] += 1
            continue
        row['scores'] = 100*scores
        rows.append(row)
    flow['accepted_revision_rows'] = len(rows)
    rows = deduplicate(rows, lambda r: (r['submitted'], valid_revision(r['revision']), r['revision'],
                                        r['id'], r['precision'], -r['source_index']))
    tasks = [dict(task=t, block=t, task_type='generation', dataset=t, dataset_revision='source snapshot',
                  subset='published raw aggregate', split='source evaluation', metric=m, lower=0, upper=100)
             for t, m in zip(OPEN, OPEN_METRIC, strict=True)]
    return save_bank('open', rows, tasks, source_meta, flow, out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--bank', choices=['open','mteb','both'], default='both')
    args = parser.parse_args()
    if args.bank in ('both', 'open'):
        read_open(args.raw/'open.parquet', args.output)
    if args.bank in ('both', 'mteb'):
        read_mteb(args.raw/'mteb.tar.gz', args.output)
