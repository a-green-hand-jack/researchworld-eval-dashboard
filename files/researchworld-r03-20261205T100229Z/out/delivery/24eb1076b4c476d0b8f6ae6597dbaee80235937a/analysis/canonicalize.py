"""Canonical score matrices, fit-independent semantics, and auditable group proxies."""
import argparse
import ast
import json
import re
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd


SHA = re.compile(r'[a-f0-9]{40}')
SLUG = re.compile(r'[\w.\-]+/[\w.\-]+')
OLL_TASKS = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']


class Components:
    def __init__(self, nodes=()):
        self.parents = {x: x for x in nodes}

    def root(self, x):
        self.parents.setdefault(x, x)
        path = []
        while self.parents[x] != x:
            path.append(x)
            x = self.parents[x]
        for y in path:
            self.parents[y] = x
        return x

    def join(self, a, b):
        a, b = sorted((self.root(a), self.root(b)))
        self.parents[b] = a


def ast_value(value, env):
    """Read static metadata only, without importing an external package."""
    if isinstance(value, ast.Name):
        return env[value.id]
    if isinstance(value, ast.Dict):
        ret = {}
        for k, v in zip(value.keys, value.values, strict=True):
            try:
                if k is None:
                    ret.update(ast_value(v, env))
                else:
                    ret[ast_value(k, env)] = ast_value(v, env)
            except (KeyError, TypeError, ValueError):
                continue
        return ret
    if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id in {'dict', 'TaskMetadata'}:
        return keywords(value, env)
    return ast.literal_eval(value)


def keywords(call, env):
    ret = {}
    for kw in call.keywords:
        try:
            if kw.arg:
                ret[kw.arg] = ast_value(kw.value, env)
            else:
                ret.update(ast_value(kw.value, env))
        except (KeyError, TypeError, ValueError):
            continue
    return ret


def registry(archive):
    tasks, suite = {}, {}
    with tarfile.open(archive, 'r|gz') as tar:
        for f in tar:
            name = f.name.split('/', 1)[-1]
            if name == 'mteb/benchmarks/benchmarks/benchmarks.py':
                tree = ast.parse(tar.extractfile(f).read())
                for node in tree.body:
                    if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id == 'MTEB_EN':
                        for call in ast.walk(node.value):
                            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
                                continue
                            cfg = keywords(call, {})
                            if call.func.id == 'get_tasks':
                                suite.update({t: None for t in cfg['tasks']})
                            if call.func.id == 'get_task':
                                suite[ast.literal_eval(call.args[0])] = cfg['hf_subsets'][0]
            if not (name.startswith('mteb/tasks/') and name.endswith('.py')):
                continue
            tree = ast.parse(tar.extractfile(f).read())
            env = {}
            for node in tree.body:
                if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                    try:
                        env[node.targets[0].id] = ast_value(node.value, env)
                    except (KeyError, TypeError, ValueError):
                        pass
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'TaskMetadata'):
                    continue
                v = keywords(node, env)
                need = ['name', 'type', 'main_score', 'eval_splits', 'dataset']
                if not all(k in v for k in need) or not isinstance(v['type'], str):
                    continue
                tasks[v['name']] = {k: v[k] for k in need} | {'source': name, 'eval_langs': v.get('eval_langs'),
                                                            'modalities': v.get('modalities', ['text'])}
    if not suite:
        raise ValueError('MTEB eng v2 task suite not found')
    return tasks, suite


def partition_models(ids, revisions):
    """Join verified same-identifier repeats and valid shared revision hashes."""
    dsu = Components(ids)
    first = {}
    for name, rev in zip(ids, revisions, strict=True):
        if SHA.fullmatch(str(rev)):
            dsu.join(name, first.setdefault(rev, name))
    return dsu


def summarize(y, rows, tasks, qa):
    qa.update(rows=len(y), tasks=len(tasks), cells=int(y.notna().to_numpy().sum()),
              density=float(y.notna().to_numpy().mean()), groups={})
    for grp in [c for c in rows if c.startswith('group_')]:
        v = rows.groupby(grp).size()
        qa['groups'][grp] = {'groups': len(v), 'multirow_groups': int((v > 1).sum()),
                             'rows_in_multirow_groups': int(v[v > 1].sum()), 'largest_group': int(max(v))}
    return qa


def mteb(raw, cache):
    registered, suite = registry(raw/'mteb-registry.tar.gz')
    data = pd.read_parquet(cache/'mteb_entries.parquet')
    mmeta = json.loads((cache/'mteb_meta.json').read_text())
    qa = json.loads((cache/'mteb_scan.json').read_text())
    missing_registry = sorted(set(suite) - set(registered))
    qa.update(missing_suite_registry=missing_registry, suite_n=len(suite),
              parsed_mteb_versions=int(data.mteb_version.nunique()))
    data = data.loc[data.task.isin(suite) & data.split.eq('test') & data.languages.eq('eng-Latn')]
    reports = []
    pieces = []
    for name, d in data.groupby('task'):
        if name not in registered:
            continue
        meta = registered[name]
        rev = meta['dataset'].get('revision')
        metric = meta['main_score']
        if rev is None or 'test' not in meta['eval_splits'] or meta['modalities'] != ['text']:
            continue
        # For named suite subset insist on that subset. Otherwise the unique
        # most-covered *English-only* archived subset fixes the variant;
        # the registry revision and official top-level main metric never vary.
        v = d.loc[d.dataset_revision.eq(rev) & d.metric_matches.map(lambda s: metric in s)]
        lo = -1 if any(s in metric.lower() for s in ('spearman', 'pearson', 'mcc', 'kendall')) else 0
        v = v.loc[v.score.between(lo, 1)]
        subset = suite[name]
        if subset is None and len(v):
            counts = v.groupby('subset')['model'].nunique()
            if len(counts):
                subset = min(counts.index, key=lambda s: (-counts[s], s))
        v = v.loc[v.subset.eq(subset)].copy()
        reports.append(dict(task=name, type=meta['type'], metric=metric, registry_revision=rev,
                            split='test', subset=subset, languages='eng-Latn', min=lo, max=1,
                            eligible_entries=len(v), all_english_test_entries=len(d), registry_file=meta['source']))
        v['score01'] = (v.score - lo)/(1-lo)
        pieces.append(v)
    d = pd.concat(pieces, ignore_index=True)
    cross = {(row['model'], row['revision']) for row in mmeta
             if 'cross-encoder' in (row['model_type'] or [])}
    is_cross = [(m,r) in cross for m,r in zip(d.model, d.revision, strict=True)]
    qa['known_cross_encoder_cells_excluded'] = int(sum(is_cross))
    d = d.loc[~np.asarray(is_cross)]
    # Ambiguous duplicate measurements at the canonical key are not resolved by score.
    duplicate = d.duplicated(['model', 'revision', 'task'], keep=False)
    qa['ambiguous_duplicate_cells'] = int(duplicate.sum())
    d = d.loc[~duplicate]
    revisions = d.groupby(['model', 'revision']).size().reset_index(name='support')
    exact = partition_models(data.model, data.revision)
    chosen = revisions.sort_values(['support', 'model', 'revision'], ascending=[False, True, True]).copy()
    chosen['alias'] = chosen.model.map(exact.root)
    chosen = chosen.drop_duplicates('alias').set_index('model').sort_index()
    d = d.merge(chosen[['revision']], left_on=['model','revision'], right_on=['model','revision'])
    y = d.pivot(index='model', columns='task', values='score01').sort_index().sort_index(axis=1)
    reports = pd.DataFrame(reports).set_index('task').sort_index()
    # Explicit dependency components use only archived adapted_from links; a
    # namespace stress group is the union of explicit edges and shared publishers.
    deps = Components(exact.parents)
    publisher = Components(exact.parents)
    for x in exact.parents:
        deps.join(x, exact.root(x))
        publisher.join(x, exact.root(x))
        if '__' in x:
            publisher.join(x, 'publisher:'+x.split('__',1)[0].lower())
    trusted = []
    by_revision = {(row['model'], row['revision']): row for row in mmeta}
    for row in mmeta:
        child, parent = row['model'], row['adapted_from']
        if isinstance(parent, str) and SLUG.fullmatch(parent):
            parent = parent.replace('/', '__', 1)
            deps.join(child, parent)
            publisher.join(child, parent)
            if '__' in parent:
                publisher.join(parent, 'publisher:'+parent.split('__',1)[0].lower())
            trusted.append((child, parent, row['revision']))
    rows = chosen.loc[y.index].copy()
    rows['archived_meta'] = [(m, r) in by_revision for m, r in zip(rows.index, rows.revision, strict=True)]
    rows['group_link'] = [deps.root(m) for m in rows.index]
    rows['group_proxy'] = [publisher.root(m) for m in rows.index]
    rows['publisher'] = [m.split('__',1)[0].lower() if '__' in m else m for m in rows.index]
    rows['meta_selected_adapted_from'] = [by_revision.get((m,r), {}).get('adapted_from')
                                         for m, r in zip(rows.index, rows.revision, strict=True)]
    qa.update(archived_adapted_edges=len(set(trusted)), distinct_annotated_children=len({c for c, _, _ in trusted}),
              selected_rows_with_meta=int(rows.archived_meta.sum()), observed_versions=sorted(d.mteb_version.dropna().unique()),
              suite_tasks_missing_after_parsing=sorted(set(suite) - set(y.columns)),
              all_compatible_cells_before_model_selection=int(revisions.support.sum()))
    return y, rows, reports, summarize(y, rows, y.columns, qa), pd.DataFrame(trusted, columns=['child','parent','revision']), d


def oll(raw):
    d = pd.read_parquet(raw/'oll.parquet')
    cols = [c+' Raw' for c in OLL_TASKS]
    qa = dict(source_rows=len(d), source_cells=int(d[cols].notna().to_numpy().sum()),
              removed_base_rows=int(d['Base Model'].eq('Removed').sum()), merged_rows=int(d.Merged.sum()),
              flagged_rows=int(d.Flagged.sum()))
    aliases = partition_models(d.fullname, d['Model sha'])
    d['alias'] = [aliases.root(v) for v in d.fullname]
    # Keep one canonical alias observation, preferring the dominant dtype
    # and then latest recorded submission with a deterministic lexical tie-break.
    eligible = d.loc[d.Precision.isin(['bfloat16','float16']) & ~d.Flagged].copy()
    eligible['preferred_dtype'] = eligible.Precision.eq('bfloat16')
    selected = (eligible.sort_values(['preferred_dtype','Submission Date','eval_name','Model sha'],
                                     ascending=[False,False,True,True]).drop_duplicates('alias')
                .set_index('alias', drop=False).sort_index())
    links = Components(aliases.parents)
    seen_arches = defaultdict(set)
    trusted = []
    # A compressed single base-model field is not evidence of all merge parents.
    # Valid non-self, nonmerge archive links (including unscored base nodes) define
    # recorded dependency components, not guaranteed true ancestry clusters.
    for _, r in eligible.iterrows():
        name, parent, arch = r.fullname, r['Base Model'], r.Architecture
        if isinstance(arch, str) and arch not in {'', '?','Unknown'}:
            seen_arches[aliases.root(name)].add(arch)
        links.join(name, aliases.root(name))
        if not r.Merged and isinstance(parent,str) and SLUG.fullmatch(parent) and aliases.root(parent) != aliases.root(name):
            links.join(name, aliases.root(parent))
            trusted.append((name, parent, r['Model sha']))
    group_arch = Components(selected.index)
    for name in selected.index:
        for arch in sorted(seen_arches[name]):
            group_arch.join(name, 'arch:'+arch)
    rows = selected[['alias','fullname','Model sha','Precision','Architecture','Base Model','Merged']].copy()
    rows['group_link'] = [links.root(x) for x in rows.index]
    rows['group_proxy'] = [group_arch.root(x) for x in rows.index]
    linked = {links.root(c) for c, _, _ in trusted}
    rows['link_supported'] = (~rows.Merged) & rows.group_link.isin(linked) & rows['Base Model'].map(lambda p: isinstance(p, str) and bool(SLUG.fullmatch(p)))
    y = selected[cols].rename(columns=dict(zip(cols, OLL_TASKS, strict=True))).copy()
    if not np.isfinite(y).all().all() or not (y.ge(0) & y.le(1)).all().all():
        raise ValueError('expected complete raw OLL scores in [0, 1]')
    y.index.name = rows.index.name = 'model'
    tasks = pd.DataFrame(dict(task=OLL_TASKS, type='generative', metric=cols, min=0, max=1)).set_index('task')
    qa.update(selected_merged=int(rows.Merged.sum()), selected_removed=int(rows['Base Model'].eq('Removed').sum()),
              selected_link_supported=int(rows.link_supported.sum()), archived_adapted_edges=len(set(trusted)))
    return y, rows, tasks, summarize(y, rows, tasks, qa), pd.DataFrame(trusted, columns=['child','parent','revision']), selected


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw', type=Path, default=Path('data/raw'))
    p.add_argument('--cache', type=Path, default=Path('data/intermediate'))
    p.add_argument('--out', type=Path, default=Path('data/canonical'))
    a = p.parse_args()
    for name, fun in [('mteb', lambda: mteb(a.raw,a.cache)), ('oll', lambda: oll(a.raw))]:
        dest = a.out/name
        dest.mkdir(parents=True, exist_ok=True)
        y, rows, tasks, qa, edges, cells = fun()
        tasks['selected_support'] = y.notna().sum().reindex(tasks.index, fill_value=0)
        y.to_parquet(dest/'scores.parquet')
        rows.to_parquet(dest/'models.parquet')
        tasks.to_parquet(dest/'tasks.parquet')
        edges.sort_values(['child','parent','revision']).drop_duplicates().to_parquet(dest/'edges.parquet',index=False)
        cells.to_parquet(dest/'cell_provenance.parquet', index=False)
        (dest/'parser_qa.json').write_text(json.dumps(qa, sort_keys=True, indent=2)+'\n')
        print(name, json.dumps(qa, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
