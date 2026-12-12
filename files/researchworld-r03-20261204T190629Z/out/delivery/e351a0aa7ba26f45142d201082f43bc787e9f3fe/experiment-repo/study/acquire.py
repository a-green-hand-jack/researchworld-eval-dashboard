"""Fetch/parse frozen public score sources. Does not execute benchmark models."""
import argparse
import hashlib
import json
import math
import re
import tarfile
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

MTEB = '6dabbcc68c28ea5f180ce7df79347b3ca9cc6383'
OLL = '9c09a7cae43334062a82cb164f2ef255013dafa2'
SOURCES = {
    'mteb': ('mteb.tar.gz', f'https://codeload.github.com/embeddings-benchmark/results/tar.gz/{MTEB}',
             '84773e577197630206eacc1790c5fd793d21393b698f6562b0a8f0a1ea31002f'),
    'oll': ('oll.parquet', f'https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/{OLL}/data/train-00000-of-00001.parquet',
            'f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5'),
    'helm': ('helm-core.json', 'https://storage.googleapis.com/crfm-helm-public/lite/benchmark_output/releases/v1.13.0/groups/core_scenarios.json',
             '4ad809bc2138e22252e0c8b2501981ee2661b34be7bee9b66b209ab86264bcab'),
}
SCORES_OLL = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']


def checksum(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def acquire(key, root, offline):
    name, url, sha = SOURCES[key]
    path = root / name
    if not path.exists():
        if offline:
            raise FileNotFoundError(path)
        tmp = path.with_suffix('.partial')
        print(f'Fetching {url}', flush=True)
        try:
            urllib.request.urlretrieve(url, tmp)
            if sha and checksum(tmp) != sha:
                raise ValueError(f'Invalid SHA256 for {url}')
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
    found = checksum(path)
    if sha and found != sha:
        raise ValueError(f'Invalid SHA256 for {path}: {found}')
    return path, {'source': url, 'sha256': found, 'bytes': path.stat().st_size}


def bounded(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and 0 <= x <= 1


def mteb(path):
    records, files, identities = [], Counter(), set()
    with tarfile.open(path, 'r|gz') as tar:
        for member in tar:
            pieces = member.name.split('/')
            if len(pieces) != 5 or pieces[1] != 'results' or not member.isfile() or not member.name.endswith('.json'):
                continue
            _, _, model, revision, filename = pieces
            identities.add(model)
            files['result_tree_json'] += 1
            try:
                payload = json.load(tar.extractfile(member))
            except (UnicodeDecodeError, ValueError):
                files['invalid_json'] += 1
                continue
            if not isinstance(payload, dict):
                files['not_task_json'] += 1
                continue
            task, data_rev, scores = (payload.get(key) for key in ('task_name', 'dataset_revision', 'scores'))
            if task != filename.removesuffix('.json') or not isinstance(scores, dict) or not isinstance(data_rev, str) or not data_rev:
                files['task_schema_not_matched'] += 1
                continue
            for split, runs in scores.items():
                if not isinstance(runs, list):
                    continue
                eng = [r for r in runs if isinstance(r, dict) and r.get('languages') == ['eng-Latn']]
                if not eng:
                    continue
                subsets = [r.get('hf_subset') for r in eng]
                if not all(isinstance(s, str) for s in subsets) or len(set(subsets)) != len(subsets):
                    files['ambiguous_english_subset'] += 1
                    continue
                raw = [r.get('main_score') for r in eng]
                if not all(bounded(v) for v in raw):
                    files['invalid_main_score'] += 1
                    continue
                signature = json.dumps([data_rev, split, sorted(subsets)], separators=(',',':'))
                records.append((model, revision, task, signature, sum(raw) / len(raw), member.name, payload.get('mteb_version')))
    df = pd.DataFrame(records, columns=['model','revision','task','spec','score','archive_path','mteb_version'])
    # Use archive metadata/support, never score magnitude, to resolve version/split and revision.
    configs = (df[['model','task','spec']].drop_duplicates().groupby(['task','spec']).size().rename('support').reset_index()
               .sort_values(['task','support','spec'], ascending=[True,False,True]).drop_duplicates('task'))
    df = df.merge(configs, on=['task','spec'], validate='many_to_one')
    counts = (df.groupby(['model','revision']).size().rename('n').reset_index()
              .sort_values(['model','n','revision'], ascending=[True,False,True]).drop_duplicates('model'))
    df = df.merge(counts[['model','revision']], on=['model','revision'], validate='many_to_one')
    assert not df.duplicated(['model','task']).any()
    def owner(m):
        # Unnamespaced entries stay singletons instead of forming an artificial group.
        return ('publisher:' + m.split('__',1)[0].lower()) if '__' in m else 'model:' + m.lower()
    df['group'] = df['model'].map(owner)
    return df, dict(files, archived_models=len(identities), english_split_records=len(records), matched_task_specs=len(configs))


def oll(path):
    x = pd.read_parquet(path)
    key = 'fullname'
    x = x.loc[~x['Flagged'].fillna(False) & x[key].notna()].copy()
    # Deterministic single configuration per model; never use leaderboard scores for this choice.
    x['pref'] = x['Precision'].map({'bfloat16':0,'float16':1,'float32':2}).fillna(3)
    x = x.sort_values([key, 'pref', 'Submission Date', 'eval_name', 'Model sha'],
                      ascending=[True,True,True,True,True]).drop_duplicates(key)
    x['model'] = x[key]
    x['revision'] = x['Model sha']
    x['publisher'] = x[key].map(lambda name: name.split('/')[0].lower())
    valid_name = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')
    # A single recorded parent is followed through listed models. Merges/multi-parent and missing
    # entries are not treated as reliable lineage; fall back to a publisher proxy.
    parents = {model.lower(): base.lower() for model, base in zip(x[key],x['Base Model'])
               if isinstance(base,str) and valid_name.fullmatch(base) and base.lower() != model.lower()}
    def lineage(model):
        m = model.lower()
        seen = {m}
        while m in parents:
            m = parents[m]
            if m in seen:
                return 'lineage:' + min(seen)
            seen.add(m)
        return 'lineage:' + m if len(seen)>1 or m in parent_names else publisher_by_model[model]
    parent_names = set(parents.values())
    publisher_by_model = {model:'publisher:' + p for model,p in zip(x[key],x['publisher'])}
    x['group'] = x[key].map(lineage)
    x['architecture'] = x['Architecture'].fillna('?')
    # Do not use the leaderboard's normalized, chance-adjusted score columns.
    y = x[['model','revision','group','architecture','publisher','eval_name']+[t+' Raw' for t in SCORES_OLL]].melt(
        id_vars=['model','revision','group','architecture','publisher','eval_name'],var_name='task',value_name='score')
    y['task'] = y['task'].str.removesuffix(' Raw')
    assert y['score'].map(bounded).all()
    return y, {'raw_parquet_rows': len(pd.read_parquet(path, columns=[key])), 'single_recorded_parent_edges':len(parents),
               'models_with_lineage_label':int(x['group'].str.startswith('lineage:').sum())}


def helm(path):
    tables = json.loads(path.read_text())
    table, = [t for t in tables if t['title'] == 'Accuracy']
    idx = [(i,h['value']) for i,h in enumerate(table['header']) if h.get('metadata',{}).get('run_group')]
    rows = []
    for row in table['rows']:
        model = row[0]['value']
        # HELM's display name is not a lineage; run-spec namespace is a publisher/service proxy.
        specs = [s for i,_ in idx for s in row[i].get('run_spec_names',[])]
        matches = (re.search(r'model=([^_/:,]+)[_/]', s) for s in specs)
        pubs = Counter(m.group(1).lower() for m in matches if m)
        group = 'publisher:' + min(pubs,key=lambda p:(-pubs[p],p)) if pubs else 'model:' + model.lower()
        for i, task in idx:
            val = row[i].get('value')
            if bounded(val):
                rows.append((model,group,task,val))
    y = pd.DataFrame(rows,columns=['model','group','task','score'])
    assert not y.duplicated(['model','task']).any()
    return y, {'raw_display_rows':len(table['rows']), 'scenario_columns':len(idx)}


def describe(y):
    m,n = map(y.nunique().get,['model','task'])
    return {'models':int(m),'tasks':int(n),'scores':len(y),'density':len(y)/(m*n),'groups':y['group'].nunique()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw', type=Path, default=Path('raw'))
    p.add_argument('--output', type=Path, default=Path('data'))
    p.add_argument('--offline', action='store_true')
    p.add_argument('--datasets', nargs='+', choices=SOURCES, default=list(SOURCES))
    a = p.parse_args()
    a.raw.mkdir(parents=True,exist_ok=True)
    a.output.mkdir(parents=True,exist_ok=True)
    for key in a.datasets:
        path, provenance = acquire(key, a.raw, a.offline)
        df, audit = globals()[key](path)
        df = df.sort_values(['model','task']).reset_index(drop=True)
        out = a.output/f'{key}.parquet'
        df.to_parquet(out,index=False)
        entry = provenance | audit | describe(df) | {'derived_sha256':checksum(out)}
        (a.output/f'{key}.json').write_text(json.dumps(entry,indent=2,sort_keys=True) + '\n')
        print(key, entry, flush=True)


if __name__ == '__main__':
    main()
