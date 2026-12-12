"""Hash ship-ready files or compare canonical analysis-only replay outputs."""
from __future__ import annotations

import argparse
import gzip
from hashlib import file_digest
import json
from pathlib import Path


def describe(path, decompress=False):
    with (gzip.open if decompress else open)(path,'rb') as fp:
        return file_digest(fp,'sha256').hexdigest()


def compare(left,right,ignore):
    def inventory(path):
        return {p.relative_to(path).as_posix():p for p in path.rglob('*') if p.is_file()
            and p.relative_to(path).as_posix() not in ignore}
    x,y=inventory(left),inventory(right)
    if set(x)!=set(y):
        raise ValueError(f'File inventory differs: {sorted(x.keys()-y.keys())=} {sorted(y.keys()-x.keys())=}')
    for key in sorted(x):
        replay_format=key.endswith('.csv.gz')
        if describe(x[key],replay_format)!=describe(y[key],replay_format):
            raise ValueError(f'Canonical content differs: {key}')
    return dict(status='PASS',mode='exact analysis replay, decompress CSV gzip transport',n_files=len(x),ignore=sorted(ignore))


def inventory(root, paths):
    return {str(Path(p)):dict(bytes=(root/p).stat().st_size,sha256=describe(root/p)) for p in sorted(set(paths))}


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(required=True,dest='mode')
    c=sub.add_parser('compare');c.add_argument('reference',type=Path);c.add_argument('replay',type=Path)
    c.add_argument('--ignore',nargs='*',default=[])
    for mode in ('hash','verify'):
        s=sub.add_parser(mode);s.add_argument('root',type=Path);s.add_argument('inventory',type=Path)
        if mode=='hash':
            s.add_argument('paths',nargs='+')
    a=p.parse_args()
    if a.mode=='compare':
        print(json.dumps(compare(a.reference,a.replay,set(a.ignore)),sort_keys=True,indent=2))
    elif a.mode=='hash':
        i=inventory(a.root,a.paths)
        a.inventory.write_text(json.dumps(i,indent=2,sort_keys=True)+'\n')
    else:
        expected=json.loads(a.inventory.read_text()); actual=inventory(a.root,expected)
        if actual!=expected:
            raise ValueError(f'Payload/hash mismatch at {sorted(k for k in expected if actual[k]!=expected[k])}')
        print(f'PASS exact bytes and SHA-256 for {len(actual)} shipped files')


if __name__=='__main__':
    main()
