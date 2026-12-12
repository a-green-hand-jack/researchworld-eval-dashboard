"""Score-blind panel, membership, and stress-regime contracts."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import argparse
import math
import re

import numpy as np

from .extract import dump, read
from .lineage import Components, embedding_series, name

OUTER = 5
INNER = 3
SEED = 843347
WIDTHS = (32, 24, 18, 12)
CT = ('Classification', 'Clustering', 'PairClassification', 'Retrieval', 'STS', 'Summarization')


def token(*xs):
    return int.from_bytes(sha256('\0'.join(map(str, (SEED,) + xs)).encode()).digest()[:8], 'little')


def matched_scope(scope):
    """Common split tie streams across matched history perturbations."""
    return '/'.join(s for s in scope.split('/') if not s.startswith(('thin', 'siblings-')))


def task_source(t):
    name = t['task']
    if name.startswith('CQADupstack'):
        return 'CQADupstack'
    if name.lower().startswith(('arxiv', 'biorxiv', 'medrxiv', 'stackexchange', 'reddit')) and t['category'] == 'Clustering':
        return re.sub(r'(?:hierarchical)?clustering.*', '', name.lower())
    if re.match(r'touche2020', name, flags=re.I):
        return 'Touche2020'
    return t['dataset_path']


def beam_panel(rows, registry, width, beam_size=48):
    by_family = defaultdict(int)
    by_model = defaultdict(int)
    columns = defaultdict(int)
    for i, r in enumerate(rows):
        bit = 1 << i
        by_family[r['family']] |= bit
        by_model[name(r['model'])] |= bit
        for t in r['observed_tasks']:
            columns[t] |= bit
    fg, mg = tuple(by_family.values()), tuple(by_model.values())
    ts = [t for t in registry if t['category'] in CT and not t['task'].startswith('Nano') and
          sum(bool(columns[t['task']] & f) for f in fg) >= 20]
    cat = [CT.index(t['category']) for t in ts]
    src = [task_source(t) for t in ts]
    masks = [columns[t['task']] for t in ts]
    minima = (max(2, width//8), max(2, width//8), 2, max(2, width//4), max(2, width//8), 1)
    # For 12 tasks, the six intended categories need 12 total under this exact rule.
    assert sum(minima) <= width
    max_per = math.ceil(width / 2)
    cache = {}

    def rank(mask):
        if mask not in cache:
            cache[mask] = (sum(bool(f & mask) for f in fg), sum(bool(m & mask) for m in mg))
        return cache[mask]
    beam = [((), (0,) * len(CT), frozenset(), (1 << len(rows))-1)]
    for k in range(1, width + 1):
        choices = {}
        for prev, counts, sources, available in beam:
            need = sum(max(0, lo - n) for lo, n in zip(minima, counts))
            for c, s, mask, i in zip(cat, src, masks, range(len(ts))):
                if s in sources or counts[c] == max_per or (need > width - k and counts[c] >= minima[c]):
                    continue
                ix = tuple(sorted(prev + (i,)))
                if ix not in choices and (newmask := available & mask):
                    newcounts = tuple(n + (c == j) for j, n in enumerate(counts))
                    choices[ix] = (ix, newcounts, sources | {s}, newmask)
        if not choices:
            return {'width': width, 'reason': 'no_positive_coverage_panel_found', 'candidate_tasks': len(ts)}
        # Use structural family coverage, then unique model coverage, then a stable ID tie rule.
        beam = sorted(choices.values(), key=lambda st: tuple(-x for x in rank(st[-1])) + (st[0],))[:beam_size]
    indices, counts, _, mask = beam[0]
    return {'width': width, 'candidate_tasks': len(ts), 'category_counts': dict(zip(CT, counts)),
            'complete_families': rank(mask)[0], 'complete_models': rank(mask)[1],
            'tasks': [ts[i]['task'] for i in indices],
            'distinct_mask_patterns_searched': len(cache)}


def dedup_mteb(rows, tasks):
    panel = set(tasks)
    by_model = defaultdict(list)
    for r in rows:
        by_model[name(r['model'])].append(r)
    def ranking(r):
        rev = r['sha']
        return (-len(panel.intersection(r['observed_tasks'])), -int(bool(re.fullmatch(r'[0-9a-f]{40}', rev))),
                -len(r['observed_tasks']), r['row_id'])
    distinct = [min(v, key=ranking) for v in by_model.values()]
    # An exact (git) model revision hash linked across model IDs should not replicate a score row.
    by_sha = defaultdict(list)
    for r in distinct:
        rev = r['sha']
        by_sha[rev if re.fullmatch(r'[0-9a-f]{40}', rev) else r['row_id']].append(r)
    return sorted((min(v, key=ranking) for v in by_sha.values()), key=lambda r: r['row_id'])


def split_indices(ids, families, complete, n, scope, rowwise=False, row_keys=None):
    """Deterministically balance complete units and history rows by group or row.

    In grouped folds, all rows of a family stay together. In rowwise folds only
    the selector validation assignment changes, not weights or decoder CV.
    """
    ids = np.asarray(ids, dtype=int)
    bins = defaultdict(list)
    for i in ids:
        bins[(int(i) if row_keys is None else row_keys[i]) if rowwise else str(families[i])].append(i)
    if len(bins) < n:
        raise ValueError(f'{scope}: only {len(bins)} units for {n} splits')
    a = [[] for _ in range(n)]
    share = np.zeros((n, 4), dtype=int)
    blocks = sorted(bins, key=lambda v: (-bool(complete[bins[v]].any()), -len(bins[v]), token(scope, v)))
    for b in blocks:
        rows = bins[b]
        size = len(rows)
        nc = int(complete[rows].sum())
        j = min(range(n), key=lambda j: (share[j, 0] if nc else share[j, 2], share[j, 1] if nc else share[j, 3],
                                         share[j, 2], share[j, 3], token(scope, b, j)))
        share[j] += (bool(nc), nc, 1, size)
        a[j].extend(rows)
    return [np.asarray(sorted(v), dtype=int) for v in a]


def siblings(rows, history, test, mask, fold):
    """Matched siblings are narrower than broad transitive lineage clusters."""
    fam_rows = defaultdict(list)
    for i in test:
        if not rows[i]['lineage_unresolved']:
            fam_rows[rows[i]['family']].append(int(i))
    chosen, offer, match_keys = [], [], []
    for f, members in sorted(fam_rows.items()):
        # Deterministic split within group; need a distinct real archival evaluation on either side.
        sides = sorted(members, key=lambda i: token('sibling', fold, rows[i]['row_id']))
        if len(sides) < 2:
            continue
        cut = max(1, len(sides)//2)
        left, right = sides[:cut], sides[cut:]
        cand = {}
        for i in left:
            if not mask[i].all():
                continue
            rp = {name(p) for p in rows[i]['parents']}
            for j in right:
                rj = {name(p) for p in rows[j]['parents']}
                ni, nj = name(rows[i]['model']), name(rows[j]['model'])
                si, sj = embedding_series(ni), embedding_series(nj)
                if rp & rj or ni in rj or nj in rp:
                    relation = 'exact_parent_link_or_shared_parent'
                elif si and si == sj and not (rp and rj):
                    relation = 'publisher_series_at_least_one_parent_unknown'
                else:
                    continue
                cand.setdefault(i, []).append((j, relation))
        for i, provides in sorted(cand.items()):
            j, relation = min(provides, key=lambda d: (-int(mask[d[0]].sum()), token(fold, int(d[0]))))
            chosen.append(i)
            offer.append(j)
            match_keys.append({'test': i, 'sibling': j, 'link': relation})
    offer = sorted(set(offer))
    removed, remaining = [], set(map(int, history))
    for j in offer:
        # Match amount/pattern of observed history, but not any held-out score values.
        r = min(remaining, key=lambda i: (np.count_nonzero(mask[i] ^ mask[j]),
                                           token('replacement', fold, j, i)))
        remaining.remove(r)
        removed.append(r)
    return {'test': sorted(chosen), 'added': offer, 'replaced': removed, 'pairs': match_keys,
            'without': list(map(int, history)), 'with': sorted(remaining | set(offer))}


def support(ids, families, mask):
    ids = np.asarray(ids, dtype=int)
    m = mask[ids]
    complete = m.all(axis=1)
    fu = np.unique(families[ids])
    pair = m.astype(int).T @ m.astype(int)
    return {'rows': len(ids), 'families': len(fu), 'complete_rows': int(complete.sum()),
            'complete_families': len(np.unique(families[ids][complete])),
            'observed': int(m.sum()), 'min_per_task': int(m.sum(axis=0).min()),
            'min_pair_overlap': int(pair.min()),
            'mask_rank_bound': int(min(len(ids)-1, int(np.count_nonzero(m.any(axis=0)))))}


def nested_support(history, families, mask, scope, stages, row_keys=None, anchors=None):
    answer = {'history': support(history, families, mask)}
    if stages:
        stage = scope + '/' + stages[0]
        eligible = mask.all(1) if anchors is None else anchors
        val = split_indices(history, families, eligible, INNER, matched_scope(stage), stages[0] == 'row', row_keys)
        answer['children'] = [{
            'validation': support(v, families, mask),
            'validation_anchor_rows': int(eligible[v].sum()),
            'validation_anchor_families': len(np.unique(families[v][eligible[v]])),
            **nested_support(np.setdiff1d(history, v), families, mask, stage + str(j), stages[1:], row_keys, anchors),
        } for j, v in enumerate(val)]
    return answer


def thin_plan(history, families, mask, definitions, scope, mode):
    # Keep one fully observed validation anchor per complete family; preserve one
    # observed entry in all otherwise thinned rows. Everything else is eligible.
    protected = set()
    complete = defaultdict(list)
    for i in history:
        if mask[i].all():
            complete[families[i]].append(int(i))
    for f, ids in complete.items():
        # Row indices follow sorted canonical row IDs, as frozen in Idea's lock.
        protected.add(min(ids))
    pool = []
    cats = defaultdict(list)
    for j, d in enumerate(definitions):
        cats[d['category']].append(j)
    for i in history:
        if i in protected:
            continue
        tasks = mask[i].nonzero()[0].tolist()
        keep = min(tasks, key=lambda t: token('thin-row-retained-entry', scope, i, t))
        if mode == 'uniform':
            pool.extend((int(i), (t,)) for t in tasks if t != keep)
        else:
            for ts in cats.values():
                # Always retain the category containing the protected entry (valid all-block rule).
                if keep not in ts:
                    block = tuple(t for t in ts if mask[i, t])
                    if block:
                        pool.append((int(i), block))
    want = round(.30 * int(mask[history].sum()))
    anchors = np.isin(np.arange(len(mask)), list(protected))
    for attempt in range(32):
        drops, n = [], 0
        for i, ts in sorted(pool, key=lambda r: token(mode, scope, attempt, r[0], *r[1])):
            if n + len(ts) <= want:
                drops.append((i, ts))
                n += len(ts)
            if n == want:
                break
        tm = mask.copy()
        for i, ts in drops:
            tm[i, list(ts)] = False
        tree = nested_support(history, families, tm, scope, ('ref', 'group', 'tune'), anchors=anchors)
        def ok(node):
            return (node['history']['min_pair_overlap'] >= 4 and all(
                k['validation_anchor_families'] >= 2 and ok(k) for k in node.get('children', [])))
        if ok(tree) and n >= .295 * int(mask[history].sum()):
            return {'mode': mode, 'kept_anchors': sorted(protected), 'removed': drops,
                    'removed_cells': n, 'removed_fraction': n / int(mask[history].sum()),
                    'seed_attempt': attempt, 'nested_support': tree}
    raise ValueError(f'{scope}: no {mode} mask at the registered rate passes structural support')


def coarse_groups(rows, suite):
    ds = Components()
    for r in rows:
        f = r['family']
        # The coarse partition coarsens (never splits) main families. Publisher is
        # the coarsening key for MTEB, architecture for OLL; generic unknown labels
        # do not imply relatedness beyond the existing primary proxy cluster.
        publisher, sep, _ = name(r['model']).partition('/')
        key = publisher if suite == 'mteb' and sep else r.get('architecture') if suite == 'oll' else None
        if key and key != '?':
            ds.join(f, 'coarse:' + key.lower())
        else:
            ds.root(f)
    return np.asarray([ds.root(r['family']) for r in rows])


def rotated(registry, tasks, suite):
    if suite == 'oll':
        return [[t] for t in tasks]
    by_type = defaultdict(list)
    for t in tasks:
        by_type[registry[t]['category']].append(t)
    ret = [[] for _ in range(4)]
    for cat, block in sorted(by_type.items()):
        least = sorted(range(4), key=lambda j: (len(ret[j]), token('audit', cat, j)))
        for i, t in enumerate(sorted(block, key=lambda t: token('audit', t))):
            ret[least[i % 4]].append(t)
    return [sorted(v) for v in ret]


def build(suite, inv):
    registry = {r['task']: r for r in inv['registry']}
    rows = inv['rows']
    considered = []
    if suite == 'mteb':
        for w in WIDTHS:
            c = beam_panel(rows, inv['registry'], w)
            if 'tasks' in c:
                r = dedup_mteb(rows, c['tasks'])
                d = [v for v in r if set(c['tasks']).issubset(v['observed_tasks'])]
                c['dedup_complete_rows'] = len(d)
                c['dedup_complete_families'] = len({v['family'] for v in d})
            considered.append(c)
        primary = next((c for c in considered if c.get('dedup_complete_families', 0) >= 30 and c['dedup_complete_rows'] >= 45), None)
        if primary is None:
            raise ValueError('No primary complete panel hits the planned ≥30 families and ≥45 models floor')
        tasks = sorted(primary['tasks'])
        rows = dedup_mteb(rows, tasks)
    else:
        tasks = sorted(registry)
    rows = sorted((r for r in rows if set(r['observed_tasks']).intersection(tasks)), key=lambda r: r['row_id'])
    mask = np.array([[t in set(r['observed_tasks']) for t in tasks] for r in rows], dtype=bool)
    fam = np.array([r['family'] for r in rows])
    outer = split_indices(np.arange(len(rows)), fam, mask.all(1), OUTER, suite + '/outer')
    coarse = coarse_groups(rows, suite)
    coarse_outer = split_indices(np.arange(len(rows)), coarse, mask.all(1), OUTER, suite + '/coarse')
    folds = []
    for j, t in enumerate(outer):
        h = np.setdiff1d(np.arange(len(rows)), t)
        scope = f'{suite}/outer{j}'
        f = {'fold': j, 'scope': scope, 'test': t.tolist(), 'history': h.tolist(),
             'complete_test': t[mask[t].all(1)].tolist(), 'test_support': support(t, fam, mask),
             'nested_support_reference_tree': nested_support(h, fam, mask, scope, ('ref', 'group', 'tune')),
             'nested_support_root_selectors': {s: nested_support(h, fam, mask, scope, (s, 'tune'), [r['row_id'] for r in rows])
                                              for s in ('group', 'row')}}
        ch = coarse_outer[j]
        f['coarse_test'] = ch.tolist()
        f['coarse_complete_test'] = ch[mask[ch].all(1)].tolist()
        f['coarse_history'] = np.setdiff1d(np.arange(len(rows)), ch).tolist()
        f['coarse_test_support'] = support(ch, coarse, mask)
        f['coarse_reference_support'] = nested_support(f['coarse_history'], coarse, mask, scope + '/coarse',
                                                       ('ref', 'group', 'tune'))
        if suite == 'mteb':
            f['siblings'] = siblings(rows, h, t, mask, j)
            sib = f['siblings']
            f['sibling_test_support'] = support(sib['test'], fam, mask) if sib['test'] else None
            f['sibling_offer_support'] = support(sib['with'], fam, mask)
            f['thinning'] = {mode: thin_plan(h, fam, mask, [registry[t] for t in tasks],
                                             scope + '/thin', mode)
                             for mode in ('uniform', 'category')}
            anchors = f['thinning']['uniform']['kept_anchors']
            assert anchors == f['thinning']['category']['kept_anchors']
            f['thinning']['intact'] = {'mode': 'intact', 'kept_anchors': anchors, 'removed': [],
                                      'removed_cells': 0, 'removed_fraction': 0.,
                                      'nested_support': nested_support(h, fam, mask, scope + '/thin', ('ref','group','tune'),
                                                                       anchors=np.isin(np.arange(len(rows)), anchors))}
        else:
            f['resolved_history'] = [int(i) for i in h if not rows[i]['lineage_unresolved']]
            f['resolved_test'] = [int(i) for i in t if not rows[i]['lineage_unresolved']]
            f['resolved_test_support'] = support(f['resolved_test'], fam, mask)
            f['resolved_reference_support'] = nested_support(f['resolved_history'], fam, mask, scope + '/resolved-refit',
                                                             ('ref', 'group', 'tune'))
        folds.append(f)
    return {'suite': suite, 'seed': SEED, 'folds': folds, 'tasks': tasks,
            'definitions': [registry[t] for t in tasks], 'audit_targets': rotated(registry, tasks, suite),
            'history_support': support(np.arange(len(rows)), fam, mask),
            'lineage_unresolved_rows': sum(r['lineage_unresolved'] for r in rows),
            'mask': mask.astype(int).tolist(), 'lineage': fam.tolist(), 'coarse_lineage': coarse.tolist(),
            'coarse_support': support(np.arange(len(rows)), coarse, mask), 'row_ids': [r['row_id'] for r in rows],
            'considered_panel_widths': considered, 'max_k': min(16, len(tasks)//2) if suite == 'mteb' else 5,
            'primary_k': 4 if suite == 'mteb' else 2}


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--inventory', type=Path, default=Path('data/inventory'))
    p.add_argument('--out', type=Path, default=Path('data/design'))
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for suite in ('mteb', 'oll'):
        r = build(suite, read(a.inventory / (suite + '_inventory.json')))
        dump(a.out / (suite + '_splits.json'), r)


if __name__ == '__main__':
    main()
