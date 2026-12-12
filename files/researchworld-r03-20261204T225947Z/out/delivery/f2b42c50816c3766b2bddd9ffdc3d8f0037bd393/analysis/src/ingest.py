"""No fitting: extract exact source endpoints and mask-derived catalogue audits."""
import argparse
import ast
import collections
import hashlib
import json
from pathlib import Path
import re
import tarfile

import numpy as np
import pandas as pd

RESULTS = '6dabbcc68c28ea5f180ce7df79347b3ca9cc6383'
REGISTRY = '5a83aafe4e7140d0606b96f59448c704f31dbf76'
OLL = '9c09a7cae43334062a82cb164f2ef255013dafa2'
OLL_TASKS = ('IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO')


def keywords(node, assigns=None):
    result = {}
    for kw in node.keywords:
        if kw.arg is not None:
            result[kw.arg] = kw.value
        elif assigns is not None:
            result.update(keywords(assigns[kw.value.id], assigns))
    return result


def roster(root):
    tree = ast.parse((root/'mteb/benchmarks/benchmarks/benchmarks.py').read_text())
    english = next(node.value for node in tree.body if isinstance(node, ast.Assign)
                   and isinstance(node.targets[0], ast.Name) and node.targets[0].id == 'MTEB_EN')
    tasks = {}
    for node in ast.walk(english):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        if node.func.id == 'get_tasks':
            assert ast.literal_eval(keywords(node)['eval_splits']) == ['test']
            tasks.update({name: None for name in ast.literal_eval(keywords(node)['tasks'])})
        if node.func.id == 'get_task':
            sub, = ast.literal_eval(keywords(node)['hf_subsets'])
            tasks[ast.literal_eval(node.args[0])] = sub
    metadata = {}
    for f in sorted((root/'mteb/tasks').rglob('*.py')):
        tree = ast.parse(f.read_text())
        assigns = {node.targets[0].id: node.value for node in tree.body
                   if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
        def resolve(node):
            if isinstance(node, ast.Name):
                node = assigns[node.id]
            return ast.literal_eval(node)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == 'TaskMetadata'):
                continue
            if not any(k.arg == 'name' and isinstance(k.value, ast.Constant) and k.value.value in tasks
                       for k in node.keywords):
                continue
            args = keywords(node, assigns)
            name = resolve(args['name'])
            assert 'eval_langs' in args, (name, f, list(args))
            langs = resolve(args['eval_langs'])
            if isinstance(langs, list):
                assert set(langs) == {'eng-Latn'}, (name, langs)
                subset = 'default'
            else:
                eligible = [s for s, v in langs.items() if set(v) == {'eng-Latn'}]
                subset, = [tasks[name]] if tasks[name] else eligible
                assert subset in eligible, (name, langs, subset)
            metric = resolve(args['main_score'])
            assert name not in metadata
            metadata[name] = dict(task=name, split='test', subset=subset, metric=metric,
                                  task_type=resolve(args['type']),
                                  revision=resolve(args['dataset'])['revision'],
                                  source=str(f.relative_to(root)),
                                  superseded_by=resolve(args['superseded_by']) if 'superseded_by' in args else None,
                                  lower=-1 if re.search('spearman|pearson',metric) else 0,
                                  upper=1)
    assert tasks.keys() == metadata.keys(), tasks.keys() - metadata.keys()
    return metadata


def get_endpoint(record, meta):
    if record.get('task_name') != meta['task']:
        return 'task_mismatch', None
    if record.get('dataset_revision') != meta['revision']:
        return 'dataset_revision', None
    scores = record.get('scores', {}).get(meta['split'])
    if scores is None:
        return 'split_missing', None
    if not isinstance(scores, list):
        return 'legacy_layout', None
    match = [s for s in scores if s.get('hf_subset') == meta['subset']
             and set(s.get('languages', [])) == {'eng-Latn'}]
    if len(match) != 1:
        return 'subset_language_not_unique', None
    entry, = match
    raw = entry.get(meta['metric'])
    if isinstance(raw, bool) or not isinstance(raw, (float, int)) or not np.isfinite(raw):
        return 'metric_missing', None
    if not meta['lower'] <= raw <= meta['upper']:
        return 'metric_out_of_bounds', None
    if entry.get('main_score') is None or abs(entry['main_score'] - raw) > 2e-6:
        return 'named_metric_disagrees_with_main', None
    return 'ok', (raw - meta['lower']) / (meta['upper'] - meta['lower'])


def registry_models(root):
    # Keep registry file and declared revision as provenance, not as a lineage oracle.
    model_rows = []
    for f in sorted((root/'mteb/models/model_implementations').rglob('*.py')):
        tree = ast.parse(f.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'ModelMeta':
                args = keywords(node)
                def const(key):
                    obj = args.get(key)
                    return obj.value if isinstance(obj, ast.Constant) else None
                name = const('name')
                if isinstance(name, str):
                    model_rows.append(dict(model=name, revision=const('revision'),
                                           source=str(f.relative_to(root)), adapted_from=const('adapted_from'),
                                           reference=const('reference'), release=const('release_date')))
    return pd.DataFrame(model_rows)


def mteb(root, out):
    meta = roster(root/'mteb-code')
    selected = []
    models, modelrev, catalogue_dirs = set(), set(), set()
    task_files = 0
    with tarfile.open(root/'mteb.tar.gz', 'r|gz') as archive:
        for m in archive:
            p = m.name.split('/')
            if len(p) == 3 and p[1] == 'results' and m.isdir():
                catalogue_dirs.add(p[2])
            if len(p) != 5 or p[1] != 'results' or not m.isfile() or not p[-1].endswith('.json'):
                continue
            task_files += 1
            model = p[2].replace('__', '/', 1)
            revision, task = p[3], p[4][:-5]
            models.add(model)
            modelrev.add((model, revision))
            if task not in meta:
                continue
            data = json.load(archive.extractfile(m))
            status, score = get_endpoint(data, meta[task])
            selected.append(dict(model=model, model_revision=revision, task=task, status=status,
                                 dataset_revision=data.get('dataset_revision'),
                                 mteb_version=data.get('mteb_version'), score=score))
    df = pd.DataFrame(selected)
    assert not df.duplicated(['model','model_revision','task']).any()
    df.to_parquet(out/'mteb_endpoints.parquet', index=False)
    model_meta = registry_models(root/'mteb-code')
    model_meta.to_csv(out/'mteb_registry_models.csv', index=False)
    pd.DataFrame(meta.values()).sort_values('task').to_csv(out/'mteb_tasks.csv', index=False)
    pd.DataFrame(sorted(modelrev), columns=['model', 'model_revision']).to_csv(out/'mteb_archive_models.csv',index=False)
    ok = df.query('status == "ok"')
    print(pd.crosstab(df.task, df.status).to_string())
    print(ok.mteb_version.value_counts().head(30).to_string())
    audit = dict(catalogue_model_directories=len(catalogue_dirs),catalogue_models_with_task_json=len(models),
                 catalogue_model_revisions=len(modelrev), catalogue_task_files=task_files,
                 prespecified_tasks=len(meta), roster_files=len(df), valid_cells=len(ok),
                 exclusion_counts=df.status.value_counts().to_dict())
    (out/'mteb_catalogue.json').write_text(json.dumps(audit, indent=2, sort_keys=True)+'\n')
    print(audit)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--registry-only', action='store_true')
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.registry_only:
        print(pd.DataFrame(roster(a.raw/'mteb-code').values()).to_string(index=False))
    else:
        mteb(a.raw, a.out)


if __name__ == '__main__':
    main()
