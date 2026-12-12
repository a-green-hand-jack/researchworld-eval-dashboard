"""Check executable partitions against the independent pre-score inventory lock."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from .extract import dump, read
from .fetch import sha256 as file_sha


def outer_view(d):
    keys = ('suite','tasks','audit_targets','mask','row_ids','lineage','seed','max_k','primary_k')
    folds = ('fold','scope','history','test','complete_test','siblings')
    return {**{k:d[k] for k in keys}, 'folds':[{k:f[k] for k in folds if k in f} for f in d['folds']]}


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def create(old, lock, out):
    j = read(lock)
    suites = {}
    for suite, config in j['suites'].items():
        file = old / f'{suite}_splits.json'
        if file_sha(file) != config['split']['sha256']:
            raise ValueError('not the original locked pre-additions split artifact')
        a = read(file)
        suites[suite] = {'outer_view_sha256': digest(outer_view(a)), 'original_sha256': file_sha(file),
                         'anchor_ids': {str(f['fold']): f['thinning_anchor_row_ids'] for f in config['folds']
                                        if 'thinning_anchor_row_ids' in f}}
    dump(out, {'inventory_lock_sha256':file_sha(lock), 'analysis_revision':j['analysis_revision'], 'suites':suites})


def verify(design):
    b = read(design/'binding.json')
    for suite,v in b['suites'].items():
        d = read(design/f'{suite}_splits.json')
        if digest(outer_view(d)) != v['outer_view_sha256']:
            raise ValueError(f'{suite}: split no longer matches locked tasks, masks, original primary memberships or siblings')
        for f in d['folds']:
            if str(f['fold']) in v['anchor_ids']:
                anchors=v['anchor_ids'][str(f['fold'])]
                for mode,spec in f['thinning'].items():
                    if sorted(d['row_ids'][i] for i in spec['kept_anchors']) != anchors:
                        raise ValueError(f'{suite}/{f["fold"]}/{mode}: anchors no longer match official lineage lock')
    return b


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--design',type=Path,default=Path('data/design'))
    p.add_argument('--old',type=Path)
    p.add_argument('--lock',type=Path)
    a=p.parse_args()
    if a.old or a.lock:
        if not (a.old and a.lock):
            p.error('--old and --lock must be supplied together')
        create(a.old,a.lock,a.design/'binding.json')
    verify(a.design)
    print('original split view and all locked anchors verified')


if __name__=='__main__':
    main()
