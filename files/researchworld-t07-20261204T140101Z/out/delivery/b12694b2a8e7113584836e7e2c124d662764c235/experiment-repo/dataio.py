"""Read only named pinned artifacts and construct all splits from metadata."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import urllib.request

import joblib
import numpy as np

PIN = '55faff496947789f94e6b5908c77cbc3e84f81ad'
BASE = f'https://raw.githubusercontent.com/socialfoundations/benchmark-prediction/{PIN}/data'
HERE = Path(__file__).resolve().parent
OPEN = ('arc_challenge', 'bbh', 'gpqa', 'ifeval', 'mmlu_pro', 'musr', 'openllm_math')
HELM = ('commonsense', 'gsm', 'legalbench', 'math', 'med_qa', 'mmlu')
SEED = 36171102


def rng(*keys):
    # No built-in hash(), no dependence on task/process order.
    key = json.dumps([SEED, *keys], separators=(',', ':'), ensure_ascii=True)
    entropy = np.frombuffer(hashlib.sha256(key.encode()).digest(), dtype='<u4')
    return np.random.default_rng(np.random.SeedSequence(entropy))


def verify_or_fetch(raw, fetch=False):
    raw = Path(raw)
    if fetch:
        raw.mkdir(parents=True, exist_ok=True)
    for line in (HERE / 'data.sha256').read_text().splitlines():
        digest, rel = line.split()
        f = raw / Path(rel).name
        if not f.exists() and fetch:
            with urllib.request.urlopen(BASE + '/' + rel, timeout=90) as reply:
                content = reply.read()
            if hashlib.sha256(content).hexdigest() != digest:
                raise ValueError(f'hash mismatch on download: {rel}')
            f.write_bytes(content)
        if hashlib.sha256(f.read_bytes()).hexdigest() != digest:
            raise ValueError(f'hash mismatch: {f}')


def load_scores(raw, bm):
    y = joblib.load(Path(raw) / f'{bm}.jbl')
    if not isinstance(y, np.ndarray) or y.ndim != 2 or not np.all((y == 1) | (y == 0)):
        raise ValueError(f'{bm} is not a complete binary rectangle')
    return np.ascontiguousarray(y, dtype=np.uint8)


def normalize(s):
    # The only non-namespaced entry in the supplied model vectors is gpt2.
    s = s.strip().casefold()
    if s == 'gpt2':
        return s, '[unscoped:gpt2]'
    pub, sep, model = s.partition('/')
    if not sep or not pub or not model or '/' in model:
        raise ValueError(f'unrecognized model ID: {s}')
    return s, pub


ROOT = re.compile(r'(?<![a-z])(?:llama|qwen|gemma|mistral|mixtral|granite|phi|yi|deepseek|olmo|falcon)(?![a-z])')


def lineage_tags(by_name):
    tags = {}
    parent = dict()

    def find(a):
        if parent[a] != a:
            parent[a] = find(parent[a])
        return parent[a]

    for name in sorted(by_name):
        pub = by_name[name]
        roots = set(ROOT.findall(name))
        if pub == 'meta-llama':
            roots.add('llama')
        if pub == 'qwen':
            roots.add('qwen')
        if pub == '01-ai':
            roots.add('yi')
        if pub == 'mistralai':
            roots.add('mistral')
        if 'mixtral' in roots:
            roots.add('mistral')
        tags[name] = sorted(roots)
        for a in tags[name]:
            parent.setdefault(a, a)
        for a in tags[name][1:]:
            ra, rb = sorted([find(a), find(tags[name][0])])
            parent[rb] = ra
    components = defaultdict(list)
    for a in sorted(parent):
        components[find(a)].append(a)
    return {name: ('root:' + '+'.join(components[find(r[0])]) if r else 'unresolved:' + by_name[name])
            for name, r in tags.items()}, tags


def balance(counts, k, key, random_groups=False):
    """Assign groups to fold labels using counts only; compare normalized loads."""
    groups = sorted(counts)
    if len(groups) < k:
        raise ValueError(f'need at least {k} groups: {key}')
    gen = rng('fold-map', key)
    sizes = np.array([counts[g] for g in groups], dtype=np.float64)
    sizes /= sizes.sum(axis=0)
    order = gen.permutation(len(groups))
    if not random_groups:
        order = sorted(order, key=lambda i: -np.linalg.norm(sizes[i]))
    loads = np.zeros((k, sizes.shape[1]))
    tie = gen.permutation(k)
    folds = {}
    for i in order:
        delta = 2 * loads @ sizes[i] + np.sum(sizes[i] ** 2)
        f = int(tie[np.argmin(delta[tie])])
        loads[f] += sizes[i]
        folds[groups[i]] = f
    return folds


def build_inventory(raw):
    raw = Path(raw)
    result, by_name = {}, {}
    for bm in (*OPEN, *HELM):
        y = joblib.load(raw / f'{bm}.jbl')
        m, n = y.shape  # shape only during the lock step
        rows = []
        for i, original in enumerate(joblib.load(raw / f'{bm}_models.jbl') if bm in OPEN else [''] * m):
            name, pub = normalize(original) if bm in OPEN else (f'row:{i:03}', '')
            rows.append({'row': i, 'name_original': original, 'name': name, 'publisher': pub})
            if bm in OPEN:
                by_name[name] = pub
        if len(rows) != m:
            raise ValueError(f'metadata not aligned by length: {bm}')
        result[bm] = dict(n_items=n, rows=rows)
    lineage, tags = lineage_tags(by_name)
    for bm in OPEN:
        for r in result[bm]['rows']:
            r.update(lineage=lineage[r['name']], explicit_roots=';'.join(tags[r['name']]))
    for grouping, regime in [('publisher', 'publisher'), ('name', 'name_random'), ('lineage', 'lineage')]:
        counts = defaultdict(lambda: np.zeros(len(OPEN)))
        for j, bm in enumerate(OPEN):
            for r in result[bm]['rows']:
                counts[r[grouping]][j] += 1
        f = balance(counts, 5, regime, random_groups=regime == 'name_random')
        for bm in OPEN:
            for r in result[bm]['rows']:
                r[regime + '_fold'] = f[r[grouping]]
    for bm in HELM:
        rows = result[bm]['rows']
        f = balance({r['name']: [1] for r in rows}, 5, bm, random_groups=True)
        for r in rows:
            r['row_random_fold'] = f[r['name']]
    return result


def panels(inventory, bm, regime):
    rows = inventory[bm]['rows']
    if regime in {'sibling_absent', 'sibling_present'}:
        for outer, outside, held in panels(inventory, bm, 'publisher'):
            pubs = defaultdict(set)
            for i in held:
                pubs[rows[i]['publisher']].add(rows[i]['name'])
            target_names, reserve_names = set(), set()
            for pub, names in sorted(pubs.items()):
                if len(names) < 2:
                    continue
                order = list(rng('siblings', pub).permutation(sorted(names)))
                reserve_names.update(order[:len(order)//2])
                target_names.update(order[len(order)//2:])
            target = np.array([i for i in held if rows[i]['name'] in target_names], dtype=int)
            reserve = np.array([i for i in held if rows[i]['name'] in reserve_names], dtype=int)
            # Remove a randomly selected equal number of singleton IDs, not partial duplicate groups.
            c = Counter(rows[i]['name'] for i in outside)
            swap_candidates = [i for i in outside if c[rows[i]['name']] == 1]
            if len(swap_candidates) < len(reserve) or len(target) < 2:
                raise ValueError(f'unsupported matched sibling panel: {bm}, {outer}')
            removed = rng('outside-swap', bm, outer).choice(swap_candidates, len(reserve), replace=False)
            present = np.sort(np.r_[np.setdiff1d(outside, removed), reserve])
            yield outer, (present if regime == 'sibling_present' else outside), target
        return
    group = {'publisher': 'publisher', 'name_random': 'name', 'lineage': 'lineage', 'row_random': 'name'}[regime]
    for f in range(5):
        mask = np.array([r[regime + '_fold'] == f for r in rows])
        src, tgt = np.flatnonzero(~mask), np.flatnonzero(mask)
        if (not len(src) or not len(tgt) or {rows[i][group] for i in src} & {rows[i][group] for i in tgt}
                or {rows[i]['name'] for i in src} & {rows[i]['name'] for i in tgt}):
            raise ValueError(f'invalid outer split: {bm}, {regime}, {f}')
        yield f, src, tgt


def inner_groups(rows, src, regime):
    group = {'publisher': 'publisher', 'lineage': 'lineage', 'name_random': 'name', 'row_random': 'name',
             'sibling_absent': 'name', 'sibling_present': 'name'}[regime]
    return np.array([rows[i][group] for i in src])


def write_inventory(raw, out):
    inventory = build_inventory(raw)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'inventory.json').write_text(json.dumps(inventory, indent=2) + '\n')
    fields = ['benchmark', 'row', 'name_original', 'name', 'publisher', 'lineage', 'explicit_roots',
              'publisher_fold', 'name_random_fold', 'lineage_fold', 'row_random_fold']
    with (out / 'model_folds.csv').open('w', newline='') as stream:
        w = csv.DictWriter(stream, fieldnames=fields)
        w.writeheader()
        for bm, d in inventory.items():
            w.writerows(dict(benchmark=bm, **r) for r in d['rows'])
    return inventory


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--raw', default='data/raw')
    ap.add_argument('--out', default='work/design')
    ap.add_argument('--fetch', action='store_true')
    args = ap.parse_args()
    verify_or_fetch(args.raw, args.fetch)
    inventory = write_inventory(args.raw, args.out)
    for b, d in inventory.items():
        print(b, len(d['rows']), d['n_items'], len({r['name'] for r in d['rows']}),
              len({r['publisher'] for r in d['rows'] if r['publisher']}), flush=True)
