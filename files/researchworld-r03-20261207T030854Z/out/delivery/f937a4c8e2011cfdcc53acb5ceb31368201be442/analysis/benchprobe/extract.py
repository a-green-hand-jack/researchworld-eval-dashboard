"""Build outcome-isolated inventories and local score stores from pinned snapshots.

The score-free candidate/metadata products never contain numeric scores. Extraction
checks score schema and native range, but no score statistics enter group/panel choice.
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import ast
import json
import math
import re
import tarfile

import numpy as np
import pyarrow.parquet as pq

from .fetch import verify
from .lineage import groups, name

OLL = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']
SPLITS = ('test', 'validation', 'dev')
METRICS = {'accuracy', 'f1', 'f1_weighted', 'v_measure', 'ndcg_at_10', 'map', 'map_at_1000',
           'cosine_spearman', 'spearman', 'ap', 'ap_weighted', 'pearson', 'cosine_pearson',
           'max_accuracy', 'max_f1', 'max_ap', 'mrr', 'mrr_at_10', 'ndcg_at_20', 'nauc_ndcg_at_10_max'}


def dump(path, obj):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def literal(kw, key):
    try:
        return ast.literal_eval(kw[key])
    except (KeyError, ValueError):
        return None


def definitions(path):
    """Read literals from upstream source without importing or executing it."""
    registry = {}
    with tarfile.open(path, 'r|*') as archive:
        for entry in archive:
            if not entry.isfile() or '/mteb/tasks/' not in entry.name or not entry.name.endswith('.py'):
                continue
            mod = ast.parse(archive.extractfile(entry).read(), filename=entry.name)
            for node in ast.walk(mod):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'TaskMetadata'):
                    continue
                kw = {x.arg: x.value for x in node.keywords}
                n = literal(kw, 'name')
                d = literal(kw, 'dataset')
                category, metric = literal(kw, 'type'), literal(kw, 'main_score')
                splits, langs = literal(kw, 'eval_splits'), literal(kw, 'eval_langs')
                modality = literal(kw, 'modalities')
                if (not n or not isinstance(d, dict) or not d.get('revision') or not category or not splits or
                        metric not in METRICS or not isinstance(langs, list) or
                        {s.replace('_', '-') for s in langs} != {'eng-Latn'} or modality not in (['text'], None)):
                    continue
                keep = next((x for x in SPLITS if x in splits), None)
                if not keep:
                    continue
                r = {
                    'task': n, 'dataset_path': d['path'], 'dataset_revision': d['revision'],
                    'split': keep, 'language': 'eng-Latn', 'metric': metric, 'category': category,
                    'native_min': -1 if 'spearman' in metric or 'pearson' in metric else 0,
                    'native_max': 1, 'definition_path': entry.name.split('/', 1)[1],
                    'task_root': re.sub(r'[.](?:v\d+|v\d+\.\d+)$', '', n, flags=re.I),
                }
                if n in registry and registry[n] != r:
                    raise ValueError(f'duplicate task definition: {n}')
                registry[n] = r
    return registry


def get_mteb_metric(rec, metric):
    if metric in rec:
        return rec[metric]
    # Historic MTEB nested similarity metrics and capital K in BEIR labels.
    if metric.startswith('cosine_') and isinstance(rec.get('cosine'), dict):
        return rec['cosine'].get(metric.removeprefix('cosine_'))
    for k in rec:
        if k.lower() == metric:
            return rec[k]
    return None


def parents_mteb(obj):
    p = obj.get('adapted_from')
    return [p] if isinstance(p, str) else p if isinstance(p, list) else []


def extract_mteb(path, registry):
    counts = Counter()
    tags = defaultdict(Counter)
    models = {}
    names = set()
    revisions = set()
    found = defaultdict(dict)
    conflict = set()
    with tarfile.open(path, 'r|*') as archive:
        for entry in archive:
            if not entry.isfile():
                continue
            parts = entry.name.split('/')
            if len(parts) != 5 or parts[1] != 'results' or not entry.name.endswith('.json'):
                continue
            folder, rev, filename = parts[2:]
            names.add(folder)
            model = folder.replace('__', '/', 1)
            row = f'{model}@{rev}'
            revisions.add(row)
            task = filename[:-5]
            counts['result_json_in_revision_directories'] += 1
            if filename != 'model_meta.json' and task not in registry:
                counts['no_compatible_literal_english_definition'] += 1
                continue
            try:
                d = json.load(archive.extractfile(entry))
            except (ValueError, UnicodeError):
                counts['bad_json'] += 1
                continue
            if filename == 'model_meta.json':
                models[row] = {
                    'row_id': row, 'model': model, 'sha': rev, 'alias': d.get('name'),
                    'parents': parents_mteb(d), 'cross_encoder': d.get('is_cross_encoder') is True,
                    'modalities': d.get('modalities'), 'model_meta_present': True,
                }
                continue
            r = registry[task]
            if d.get('task_name', task) != task:
                tags[task]['task_name_mismatch'] += 1
                continue
            if d.get('dataset_revision') != r['dataset_revision']:
                tags[task]['dataset_revision_mismatch'] += 1
                continue
            scores = d.get('scores', {}).get(r['split'])
            if not isinstance(scores, list):
                tags[task]['evaluation_split_missing_or_wrong_schema'] += 1
                continue
            entries = [e for e in scores if not e.get('languages') or
                       {x.replace('_', '-') for x in e['languages']} == {'eng-Latn'}]
            if len(entries) != 1:
                tags[task]['not_one_compatible_english_config'] += 1
                continue
            rec = entries[0]
            # The original mono-English tasks use 'default'. Treat other configurations as distinct,
            # not alternate scores of the same quantity. Historical absent config is default only
            # when there is one candidate entry and the registry has a single-language definition.
            subset = rec.get('hf_subset') or 'default'
            if subset not in {'default', 'en', 'eng', 'eng-Latn', 'eng_Latn'}:
                tags[task]['other_config:' + str(subset)] += 1
                continue
            val = get_mteb_metric(rec, r['metric'])
            main = rec.get('main_score')
            if not isinstance(val, (float, int)) or not math.isfinite(val):
                tags[task]['canonical_metric_absent_or_nonfinite'] += 1
                continue
            if not isinstance(main, (float, int)) or not math.isclose(val, main, rel_tol=1e-8, abs_tol=1e-10):
                tags[task]['canonical_metric_differs_from_record_main_score'] += 1
                continue
            if not r['native_min'] - 1e-12 <= val <= 1 + 1e-12:
                tags[task]['outside_native_range'] += 1
                continue
            v = min(1., max(0., (val - r['native_min']) / (1 - r['native_min'])))
            if task in found[row]:
                conflict.add((row, task))
                tags[task]['duplicate_cell_excluded'] += 1
            found[row][task] = v
            tags[task]['valid_before_model_filter'] += 1
    for row, task in conflict:
        del found[row][task]
    valid = {}
    for row in sorted(found):
        model, rev = row.rsplit('@', 1)
        meta = models.get(row, {'row_id': row, 'model': model, 'sha': rev, 'alias': None,
                                'parents': [], 'model_meta_present': False})
        if meta.get('cross_encoder') or (meta.get('modalities') and 'text' not in meta['modalities']):
            counts['nonembedding_or_nontext_revision_with_candidates'] += 1
            continue
        if found[row]:
            valid[row] = meta
    counts.update(model_directory=len(names), model_revision=len(revisions), revisions_with_candidates=len(valid))
    # Relationships from other revisions of retained models are eligible identity evidence, not scores.
    admitted = {name(v['model']) for v in valid.values()}
    meta_for_graph = list(valid.values()) + [v for k, v in sorted(models.items())
                                           if k not in valid and name(v['model']) in admitted]
    graph = groups(meta_for_graph, 'mteb')
    return valid, graph, found, {'counts': counts, 'per_task': tags}


def oll_rank(rec):
    return (rec['precision'] == 'bfloat16', rec['precision'] == 'float16',
            rec['submission_date'] or '', rec['row_id'])


def extract_oll(path):
    base_cols = ['eval_name', 'fullname', 'Model sha', 'Base Model', 'Flagged', 'Merged', 'Precision',
                 'Architecture', 'Submission Date', 'Generation', 'Available on the hub']
    raw_cols = [c + ' Raw' for c in OLL]
    table = pq.read_table(path, columns=base_cols + raw_cols)
    meta, scores, counts = {}, {}, Counter(raw_rows=table.num_rows)
    by_name = defaultdict(list)
    registry = {t: {'task': t, 'metric': t + ' Raw', 'native_min': 0, 'native_max': 1,
                    'split': 'official OLL v2', 'category': 'generative', 'task_root': t} for t in OLL}
    inbound_rollups = defaultdict(set)
    for r in table.to_pylist():
        vals = {t: r[x] for t, x in zip(OLL, raw_cols)
                if isinstance(r[x], (int, float)) and math.isfinite(r[x]) and 0 <= r[x] <= 1}
        # There are no explicit per-task failed-evaluation flags. Treat finite numeric values
        # in [0,1] as recorded, including zeros; never use normalized or leaderboard-average scores.
        for t, x in zip(OLL, raw_cols):
            if t not in vals:
                counts['nonfinite_or_out_of_range:' + t] += 1
        m = r['fullname']
        base = r['Base Model'] or ''
        if r['Flagged']:
            counts['flagged_exclusions'] += 1
            continue
        if r['Merged'] or base.endswith(' (Merge)'):
            counts['merge_exclusions_unlisted_parents'] += 1
            continue
        if name(base) in {'', 'removed', '?'}:
            counts['unavailable_base_metadata_exclusions'] += 1
            continue
        if not m or not vals:
            counts['no_model_identity_or_valid_record'] += 1
            continue
        row = r['eval_name']
        if row in meta:
            raise ValueError(f'nonunique OLL eval_name: {row}')
        rec = {'model': m, 'row_id': row, 'sha': r['Model sha'], 'parents': [base],
               'precision': r['Precision'], 'architecture': r['Architecture'],
               'submission_date': r['Submission Date'], 'generation': r['Generation'],
               'available_on_hub': r['Available on the hub']}
        meta[row] = rec
        by_name[name(m)].append(rec)
        scores[row] = vals
        inbound_rollups[name(m)].add(name(base))
    counts['ids_with_multiple_reported_bases'] = sum(len(v) > 1 for v in inbound_rollups.values())
    graph = groups(list(meta.values()), 'oll')
    unique_names = [max(v, key=oll_rank) for v in by_name.values()]
    by_sha = defaultdict(list)
    for r in unique_names:
        by_sha[r['sha'] if re.fullmatch(r'[0-9a-f]{40}', r['sha'] or '') else r['row_id']].append(r)
    selected = [max(v, key=oll_rank)['row_id'] for v in by_sha.values()]
    counts['other_evaluations_of_deduplicated_models'] = len(meta) - len(unique_names)
    counts['other_model_names_at_same_revision'] = len(unique_names) - len(selected)
    counts['selected_models'] = len(selected)
    return {i: meta[i] for i in selected}, graph, scores, registry, {'counts': counts}


def save(suite, meta, graph, scores, registry, exclusions, out, local):
    rows = sorted(meta)
    tasks = sorted(registry)
    x = np.array([[scores[i].get(t, np.nan) for t in tasks] for i in rows], dtype=float)
    valid = np.isfinite(x)
    bytask = valid.sum(axis=0)
    # Preserve the structural roster and observed masks, but never export vendor raw scores.
    audit = {'suite': suite, 'registry': [dict(registry[t], compatible_rows=int(n)) for t, n in zip(tasks, bytask)],
             'rows': [dict(meta[i], **graph[i], observed_tasks=[t for t, ok in zip(tasks, m) if ok])
                      for i, m in zip(rows, valid)], 'exclusions': exclusions}
    dump(out / (suite + '_inventory.json'), audit)
    np.savez_compressed(local / (suite + '_candidates.npz'), score=x, row_id=rows, task=tasks)


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--suite', choices=['mteb', 'oll', 'both'], default='both')
    p.add_argument('--raw', type=Path, default=Path('data/raw'))
    p.add_argument('--local', type=Path, default=Path('data/local'))
    p.add_argument('--out', type=Path, default=Path('data/inventory'))
    a = p.parse_args()
    a.local.mkdir(parents=True, exist_ok=True)
    a.out.mkdir(parents=True, exist_ok=True)
    if a.suite in ('mteb', 'both'):
        verify(a.raw, ('mteb.tar.gz', 'mteb_definitions.tar.gz'))
        r = definitions(a.raw / 'mteb_definitions.tar.gz')
        meta, graph, x, ex = extract_mteb(a.raw / 'mteb.tar.gz', r)
        save('mteb', meta, graph, x, r, ex, a.out, a.local)
    if a.suite in ('oll', 'both'):
        verify(a.raw, ('oll.parquet', 'oll_card.md'))
        meta, graph, x, r, ex = extract_oll(a.raw / 'oll.parquet')
        save('oll', meta, graph, x, r, ex, a.out, a.local)


if __name__ == '__main__':
    main()
