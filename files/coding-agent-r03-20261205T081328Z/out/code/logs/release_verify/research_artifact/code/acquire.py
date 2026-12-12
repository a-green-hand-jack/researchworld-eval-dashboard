#!/usr/bin/env python3
"""Acquire pinned public inputs and materialize benchmark matrices (no pickle)."""
import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
import re
import subprocess
import tarfile

import pandas as pd

MTEB = '6dabbcc68c28ea5f180ce7df79347b3ca9cc6383'
OPEN = '9c09a7cae43334062a82cb164f2ef255013dafa2'
SOURCES = {
    'mteb.tar.gz': (f'https://codeload.github.com/embeddings-benchmark/results/tar.gz/{MTEB}',
                    '84773e577197630206eacc1790c5fd793d21393b698f6562b0a8f0a1ea31002f'),
    'openllm.parquet': (f'https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/{OPEN}/data/train-00000-of-00001.parquet?download=true',
                        'f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5'),
}


def fetch(path):
    path.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in SOURCES.items():
        file = path / name
        if not file.exists():
            tmp = file.with_suffix('.part')
            subprocess.run(['curl', '-fSL', '--retry', '2', '--max-time', '240', url, '-o', str(tmp)], check=True)
            tmp.replace(file)
        with file.open('rb') as stream:
            got = hashlib.file_digest(stream, 'sha256').hexdigest()
        if got != digest:
            raise ValueError(f'bad SHA256 for {file}: {got}')


def parse_mteb(path):
    # Task identity includes dataset revision and language subset. Never average languages or model revisions.
    data = defaultdict(dict)
    repo_support = defaultdict(set)
    counts = Counter()
    repos = set()
    with tarfile.open(path, 'r|gz') as tar:
        for mem in tar:
            if not mem.isfile():
                continue
            parts = mem.name.split('/')
            if len(parts) != 5 or parts[1] != 'results' or not parts[-1].endswith('.json'):
                continue
            _, _, repo, model_rev, fname = parts
            repos.add(repo)
            counts['candidate_json'] += 1
            j = json.load(tar.extractfile(mem))
            if not isinstance(j, dict) or not isinstance(j.get('scores'), dict):
                counts['no_score_dict'] += 1
                continue
            scores = j['scores'].get('test')
            dataset_rev = j.get('dataset_revision')
            if fname != str(j.get('task_name')) + '.json' or not dataset_rev or not isinstance(scores, list):
                counts['no_matching_test_task_revision'] += 1
                continue
            candidates = defaultdict(list)
            for s in scores:
                if not isinstance(s, dict) or s.get('languages') != ['eng-Latn']:
                    continue
                sub, score = s.get('hf_subset'), s.get('main_score')
                if isinstance(sub, str) and isinstance(score, (int, float)) and not isinstance(score, bool) and math.isfinite(score) and -1 <= score <= 1:
                    candidates[sub].append(score)
            for sub, values in candidates.items():
                if len(values) != 1:
                    counts['ambiguous_score'] += 1
                    continue
                key = j['task_name'], str(dataset_rev), sub
                data[repo, model_rev][key] = values[0]
                repo_support[key].add(repo)
    by_task = defaultdict(list)
    for key, names in repo_support.items():
        by_task[key[0]].append((-len(names), key))
    keys = [min(versions)[1] for _, versions in sorted(by_task.items())]
    keyset = set(keys)
    # A single independently identifiable model artifact per repo. Coverage-only ties prefer a SHA.
    best = {}
    for (repo, rev), scores in sorted(data.items()):
        priority = (-len(keyset.intersection(scores)), not bool(re.fullmatch('[a-f0-9]{40}', rev)), rev)
        if repo not in best or priority < best[repo][0]:
            best[repo] = priority, rev, scores
    rows = [dict(model=repo, revision=rev, group=repo.split('__', 1)[0].casefold(),
                 **{task: scores.get((task, ds_rev, sub)) for task, ds_rev, sub in keys})
            for repo, (_, rev, scores) in sorted(best.items())]
    df = pd.DataFrame(rows)
    order = sorted((task for task, _, _ in keys), key=lambda task: (-df[task].count(), task))
    order = [k for k in order if df[k].count() > 0]
    catalog = pd.DataFrame(keys, columns=['task', 'dataset_revision', 'hf_subset']).set_index('task').loc[order].reset_index()
    catalog['models'] = [int(df[c].count()) for c in order]
    return df[['model', 'revision', 'group', *order]], catalog, {**counts, 'candidate_repos': len(repos)}


def parse_open(path):
    df = pd.read_parquet(path)
    raw = ['IFEval Raw', 'BBH Raw', 'MATH Lvl 5 Raw', 'GPQA Raw', 'MUSR Raw', 'MMLU-PRO Raw']
    src = df.loc[(~df.Flagged) & df.fullname.notna()].copy()
    # Keep one score vector per named checkpoint, using metadata-only order.
    src = src.assign(canon=src.fullname.str.casefold())
    src = src.sort_values(['canon', 'Submission Date', 'eval_name'], na_position='last').drop_duplicates('canon')
    names = src.canon.tolist()
    # Undirected connected components of usable listed base dependencies (including unscored bases).
    # Do not link generic labels such as "Removed" or infer merge parents from checkpoint names.
    parent = {}

    def root(s):
        parent.setdefault(s, s)
        while s != parent[s]:
            parent[s] = parent[parent[s]]
            s = parent[s]
        return s

    for name, base in zip(names, src['Base Model']):
        base = re.sub(r' \(Merge\)$', '', str(base)).casefold()
        a = root(name)
        if re.fullmatch(r'[\w.\-]+/[\w.\-]+', base):
            b = root(base)
            parent[max(a, b)] = min(a, b)
    out = src[raw].astype(float).rename(columns={c: c[:-4] for c in raw})
    assert out.ge(0).all().all() and out.le(1).all().all()
    out.insert(0, 'group', [root(n) for n in names])
    out.insert(0, 'revision', src['Model sha'].fillna(''))
    out.insert(0, 'model', src['fullname'])
    return out, {'rows_original': len(df), 'flagged': int(df.Flagged.sum()), 'rows_retained': len(out)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw', type=Path, default=Path('data/raw'))
    p.add_argument('--out', type=Path, default=Path('data/processed'))
    args = p.parse_args()
    fetch(args.raw)
    args.out.mkdir(parents=True, exist_ok=True)
    m, cat, meta = parse_mteb(args.raw / 'mteb.tar.gz')
    o, o_meta = parse_open(args.raw / 'openllm.parquet')
    m.to_csv(args.out / 'mteb.csv', index=False)
    cat.to_csv(args.out / 'mteb_catalog.csv', index=False)
    o.to_csv(args.out / 'openllm.csv', index=False)
    (args.out / 'extraction.json').write_text(json.dumps({'mteb': meta, 'openllm': o_meta}, indent=2) + '\n')
    print('MTEB', m.shape, meta, '| Open LLM', o.shape, o_meta)
    # Score-blind panel feasibility probe.
    for n in (24, 32, 40, 48, 64, 80, 100):
        v = m.iloc[:, 3:3 + n].notna()
        count = v.sum(axis=1)
        print(f'top {n}: lowest support {v.sum().min()}, complete {v.all(axis=1).sum()}/{m.group[v.all(axis=1)].nunique()} groups, >=20 {sum(count >= 20)}, density {v.loc[count >= 1].to_numpy().mean():.3f}')


if __name__ == '__main__':
    main()
