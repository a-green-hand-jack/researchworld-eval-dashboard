"""Seal or verify table bytes, deployed rules, and generation inputs before evaluation."""
from argparse import ArgumentParser
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import platform

import numpy as np
import scipy

from .cases import real_frames, sha
from .exact import D
from .tables import cond_file, load, pool_file, task_grid, write_json


GENERATOR_FILES=('exact.py','solve.py','baselines.py','cases.py','tables.py')


def content_hash(t):
    h=sha256()
    for a in (t.a,t.b):
        h.update(np.asarray(a.shape,dtype='<i8').tobytes())
        h.update(a.astype('<i8',copy=False).tobytes(order='C'))
    return h.hexdigest()


def sources():
    root=Path(__file__).resolve().parent
    return {name:sha(root/name) for name in GENERATOR_FILES}


def generate(root, data, source, sizes=None, previous=None):
    if (root/'lock.json').exists():
        raise FileExistsError('existing lock is immutable; use a new output directory for a new seal')
    g=task_grid(data,source)
    if sizes:
        g=[(k,i) for k,i in g if sum(k[:2]) in sizes]
    p={pool_file(root,sum(k[:2]),k[2]) for k,i in g}
    p.update(cond_file(root,k,i) for k,i in g)
    record=[]
    for path in sorted(p):
        meta_path=path.with_suffix('.json')
        meta=json.loads(meta_path.read_text())
        row={'path':str(path.relative_to(root)),'meta_sha256':sha(meta_path),
             'gate':meta.get('gate','pooled'),'policy':meta['policy']}
        if row['gate'] in ('enabled','pooled'):
            tabs,_=load(path)
            row.update({'tables_sha256':sha(path.with_suffix('.npz')),
                        'by_rule':{k:content_hash(v) for k,v in tabs.items()},
                        'table_bytes':path.with_suffix('.npz').stat().st_size})
            for k in row['policy'].values():
                assert k in tabs and meta['audit'][k]['coverage_min']>=.95, (path,k)
        record.append(row)
    real=real_frames(data,source=source)[1]
    lock={'stage':'pre_evaluation_table_lock','sealed_utc':datetime.now(timezone.utc).isoformat(),
          'real_source':real,'sizes':sizes,'cdf_grid':D,'source_files':sources(),
          'versions':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__},
          'records':record,'audit_regeneration':[],
          'policies':{'compact':'conditional N<=48,n<=16; pooled N<=192',
                      'hull':'otherwise enabled; optimization failures visible in metadata',
                      'logical':'conditional N=192 outside pivot, all conditional N>192',
                      'solver':'HiGHS dual simplex; primal and dual tolerances 1e-9; per-LP time limit 180s compact, 30s box'}}
    if previous is not None:
        old=json.loads(previous.read_text())
        def decisions(z):
            return {r['path']:(r['gate'],r['policy'],r.get('by_rule')) for r in z['records']}
        assert decisions(old)==decisions(lock), 'regenerated endpoint table content or policy changed'
        lock['audit_regeneration']=[{'previous_lock_sha256':sha(previous),
            'reason':'The first large-frame oracle-certificate evaluation found an integer-cast overflow '
                     'when pairing very large likelihood numerators with all-zero dual multipliers. '
                     'The zero-dot-product guard was fixed and all tables were regenerated and resealed.',
            'identical_policy_and_endpoint_content':True}]
    write_json(root/'lock.json',lock)
    print('LOCK_SHA256',sha(root/'lock.json'), 'records',len(record),flush=True)
    return lock


def verify(root, data, source, *, deep=False):
    lock_path=root/'lock.json'
    lock=json.loads(lock_path.read_text())
    assert lock['cdf_grid']==D and lock['source_files']==sources()
    assert lock['real_source']==real_frames(data,source=source)[1]
    for r in lock['records']:
        p=root/r['path']
        assert sha(p.with_suffix('.json'))==r['meta_sha256'],p
        if 'tables_sha256' in r:
            assert sha(p.with_suffix('.npz'))==r['tables_sha256'],p
            if deep:
                t,_=load(p)
                assert {k:content_hash(v) for k,v in t.items()}==r['by_rule'],p
    return lock,sha(lock_path)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True); p.add_argument('--data',type=Path,required=True)
    p.add_argument('--source',default='galaxies');p.add_argument('--sizes',type=int,nargs='+')
    p.add_argument('--verify',action='store_true')
    p.add_argument('--previous-lock',type=Path,help='require policy and endpoint-content identity to a rejected run')
    a=p.parse_args()
    if a.verify:
        _,digest=verify(a.out,a.data,a.source,deep=True)
        print('LOCK_VERIFIED_SHA256',digest)
    else:
        generate(a.out,a.data,a.source,a.sizes,a.previous_lock)
