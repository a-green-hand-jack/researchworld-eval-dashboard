"""Independent planned/consumed membership and terminal-ledger exports."""
import argparse
import csv
import itertools
from pathlib import Path

import numpy as np

from .extract import dump, read
from .fetch import sha256
from .replay import Ledger, FIELDS, identity, schedule, read_gzip
from .splits import INNER, split_indices, matched_scope


def expected_membership(d, f):
    ro = d['row_ids']
    original = np.asarray(d['mask'], dtype=bool)
    result = {'primary': Ledger(ro, d['lineage']), 'coarse': Ledger(ro, d['coarse_lineage'])}
    for root, hist, test, reg, iso in schedule(d, f):
        book = result['coarse' if reg == 'coarse' else 'primary']
        book.declare(root, '', [ro[i] for i in hist], [ro[i] for i in test], iso)
        fams = np.asarray(d['coarse_lineage'] if reg == 'coarse' else d['lineage'])
        xmask = original.copy()
        validation = original.all(1)
        if reg.startswith('thin-'):
            spec = f['thinning'][reg[5:]]
            for i, ts in spec['removed']:
                xmask[i, ts] = False
            validation &= np.isin(np.arange(len(ro)), spec['kept_anchors'])

        def partitions(h, scope, row=False):
            return [(np.setdiff1d(h, v), v) for v in split_indices(h, fams, validation, INNER, matched_scope(scope), row, ro)]

        def declare(scope, parent, h, v, row=False):
            book.declare(scope, parent, [ro[i] for i in h], [ro[i] for i in v], 'row' if row else 'group')

        def compare_tuning(h, parent, mandatory):
            if len(np.unique(fams[h])) < INNER:
                if mandatory:
                    raise ValueError(f'{parent}: insufficient groups for protected decoder')
                return
            children = partitions(h, parent+'/tune')
            if not all(validation[v].any() and xmask[s].any(0).all() for s, v in children):
                if mandatory:
                    raise ValueError(f'{parent}: insufficient decoder-tuning anchor or task support')
                return
            for j, (s, v) in enumerate(children):
                declare(f'{parent}/tune{j}', parent, s, v)

        def pipeline(h, parent, both):
            compare_tuning(h, parent, True)
            for kind in (['group', 'row'] if both else ['group']):
                for j, (s, v) in enumerate(partitions(h, f'{parent}/{kind}', row=kind == 'row')):
                    if not validation[v].any():
                        raise ValueError(f'{parent}: empty {kind} selector validation fold')
                    scope = f'{parent}/{kind}{j}'
                    declare(scope, parent, s, v, kind == 'row')
                    compare_tuning(s, scope, False)

        pipeline(hist, root, True)
        for j, (s, v) in enumerate(partitions(hist, root+'/ref')):
            if not validation[v].any():
                raise ValueError(f'{root}: empty contender-validation fold')
            scope = f'{root}/ref{j}'
            declare(scope, root, s, v)
            pipeline(s, scope, False)
    primary = result['primary'].nodes
    matching = {}
    for scope, node in primary.items():
        if '/thin-' in scope:
            k = matched_scope(scope)
            base = matching.setdefault(k, (node['history'], node['test']))
            if base != (node['history'], node['test']):
                raise ValueError(f'thin arms do not share exact membership at {scope}')
    return {key: ledger.artifact() for key, ledger in result.items()}


def write_split(rows, out, real):
    mheader = ('split','parent','record_id','unit_id','group_id','role')
    aheader = ('split','operation','record_id')
    for projection in ('groups','rows'):
        with (out / f'membership-{projection}.csv').open('w', newline='') as mf, \
             (out / f'access-{projection}.csv').open('w', newline='') as af:
            mw, aw = csv.writer(mf), csv.writer(af)
            mw.writerow(mheader)
            aw.writerow(aheader)
            for suite, _, kind, ledger in rows:
                omit = set()
                keep = []
                scope_id = lambda sid: f'{kind}:{sid}' if sid else ''
                row_id = lambda rid: f'{suite}:{kind}:{rid}'
                for s, node in sorted(ledger['splits'].items()):
                    if projection == 'groups' and (node['isolation'] == 'row' or node['parent'] in omit):
                        omit.add(s)
                        continue
                    keep.append(s)
                    for role, what in [('train','history'), ('test','test')]:
                        for r in node[what]:
                            group = ledger['groups'][r] if projection == 'groups' else r
                            mw.writerow((scope_id(s), scope_id(node['parent']), row_id(r), row_id(r), row_id(group), role))
                if real:
                    for op in ledger['operations']:
                        if op['split'] in keep:
                            for r in op['rows']:
                                aw.writerow((scope_id(op['split']), op['operation'], row_id(r)))


def run(args):
    dest = args.out
    dest.mkdir(parents=True, exist_ok=True)
    fingerprints = set()
    audited = []
    expected = []
    done_list = []
    all_row_counts = {}
    real = args.input is not None
    suites = ('mteb','oll')
    admitted = set(args.shards) if args.shards else None
    for s in suites:
        d = read(args.design / f'{s}_splits.json')
        for f in d['folds']:
            fold = f['fold']
            shard = f'{s}-{fold}'
            if admitted is not None and shard not in admitted:
                continue
            reference = expected_membership(d, f)
            for kind, ledger in reference.items():
                expected.append((s, fold, kind, ledger))
            if real:
                directory = args.input / shard
                info = read(directory / 'done.json')
                fingerprints.add(info['fingerprint'])
                for file, digest in info['files'].items():
                    if sha256(directory / file) != digest:
                        raise ValueError(f'{shard}/{file}: rejected corrupt shard')
                log = read_gzip(directory / 'access.json.gz')
                for kind, ledger in log.items():
                    if ledger['groups'] != reference[kind]['groups'] or ledger['splits'] != reference[kind]['splits']:
                        raise ValueError(f'{shard}/{kind}: planned and realized split memberships differ')
                    audited.append((s,fold,kind,ledger))
                done_list.append(directory/'terminal.csv')
                all_row_counts[shard] = info
    if real:
        if len(fingerprints) != 1:
            raise ValueError('mixed or absent producer fingerprints')
        orig = read(args.input/'expected.json')
        if fingerprints != {orig['fingerprint']}:
            raise ValueError('terminal and expected producer fingerprints disagree')
        if not args.report_replay:
            phase = read(args.input / 'producer.json')['phase']
            if fingerprints != {identity(args.design, phase)[0]}:
                raise ValueError('producer fingerprint cannot be recomputed from current code, spec and environment')
        if admitted:
            cells = [q for q in orig['cells'] if q['panel'].split('/')[0]+'-'+q['case'] in admitted]
            dump(dest/'expected.json', {'fingerprint': orig['fingerprint'], 'cells': cells})
        else:
            dump(dest/'expected.json', orig)
        with (dest/'terminal.csv').open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            for p in done_list:
                with p.open(newline='') as source:
                    w.writerows(csv.DictReader(source))
        dump(dest/'shards.json', all_row_counts)
    write_split(audited if real else expected, dest, real)


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--design', type=Path, default=Path('data/design'))
    p.add_argument('--input', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--shards', nargs='+')
    p.add_argument('--report-replay', action='store_true', help='use sealed producer identity without comparing current environment')
    run(p.parse_args())


if __name__ == '__main__':
    main()
