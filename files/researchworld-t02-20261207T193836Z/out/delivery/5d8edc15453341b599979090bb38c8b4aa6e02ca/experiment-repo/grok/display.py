"""Bind the main contrast table's literal keys to one confirmed summary (no estimation)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .worker import sha

KEYS = (
    ('native.wait','primary','native_L'),
    ('native.fit','primary','native_F'),
    ('native.generalize','primary','native_G'),
    ('native.order','primary','native_order'),
    ('native.nonfit','remainder','native_R'),
    ('fork.generalize','primary','fork_G'),
    ('coverage.native_high','higher','native_L'),
    ('coverage.fork_high','higher','fork_G'),
    ('coverage.native_difference','change','native_L'),
    ('coverage.fork_difference','change','fork_G'),
)


def bind(path, primary, coverage):
    s=json.loads(path.read_text())
    if s['phase']!='confirmation':
        raise ValueError('This publication ledger accepts confirmation only.')
    a,b=(s['panels'][k] for k in (primary,coverage))
    if any(x['n_analyzed']!=x['n_assigned'] or x['missing_block_ids'] for x in (a,b)):
        raise ValueError('No partial publication ledger')
    if not (a['config']['prime']==b['config']['prime'] and
            a['config']['horizon']==b['config']['horizon'] and
            a['config']['fraction']<b['config']['fraction']):
        raise ValueError('Wrong regime order or two incompatible panels')
    lookups={'primary':(a['effects'],f'panels.{primary}.effects'),
             'higher':(b['effects'],f'panels.{coverage}.effects'),
             'remainder':(a,f'panels.{primary}'),
             'change':(s['coverage_minus_primary'],'coverage_minus_primary')}
    rows=[]
    for name, kind, effect in KEYS:
        bucket, base=lookups[kind];x=bucket[effect]; low,high=x['e_ci']
        method='bounded paired mean e-mixture, two-sided'
        if kind=='remainder':
            method='intersection of two derived interval sums on primary simultaneous event'
        rows.append(dict(key=name,source_key=base+'.'+effect,n_assigned=x['n'],n_observed=x['n_known'],
            status='bounded' if x['mean'] is None else 'measured',estimate=x['mean'],lower=low,upper=high,
            interval=dict(method=method,scope='pointwise' if kind=='change' else 'simultaneous',level=.95)))
    return dict(snapshot=sha(path),plan_sha256=s['plan_sha256'],scale='fraction_of_horizon',rows=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--summary',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--primary',required=True);p.add_argument('--coverage',required=True)
    a=p.parse_args()
    a.out.write_text(json.dumps(bind(a.summary,a.primary,a.coverage),indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
