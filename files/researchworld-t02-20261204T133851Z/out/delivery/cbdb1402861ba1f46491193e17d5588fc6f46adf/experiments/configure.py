#!/usr/bin/env python3
"""Write the fixed confirmation and secondary manifests and realized seed list."""
import argparse
import csv
from itertools import product
from pathlib import Path

from train import atomic_json, seed

BLOCKS = tuple(range(24))
FOCAL = ((64,'native'),(256,'native'),(256,'scaled'))
LADDER = ((32,'native'),(32,'scaled'),(64,'native'),(128,'native'),(128,'scaled'),
          (256,'native'),(256,'scaled'))


def make_cases(name, p, arms, *, horizon=20000, lr=.01, decay=.1, **settings):
    return [dict(id=f'{name}-b{b:02}-w{w}-{pol}', study=name, namespace='confirmation',
                 p=p, width=w, policy=pol, block=b, horizon=horizon, cadence=25,
                 lr=lr, decay=decay, **settings)
            for b,(w,pol) in product(BLOCKS,arms)]


def manifests(out):
    main = make_cases('main',31,LADDER,save_horizon=True)
    parents = [x for x in main if (x['width'],x['policy']) in FOCAL]
    for x in parents:
        x['capture_fork'] = True
    ext = [dict(x, id=x['id'].replace('main-','extended-'),
                study='extended', resume_from=x['id'], horizon=40000, save_horizon=False,
                capture_fork=False) for x in main]
    transfer = make_cases('transfer',59,FOCAL,save_horizon=True)
    ext_transfer = [dict(x,id=x['id'].replace('transfer-','transfer_extended-'),
                         study='transfer_extended',resume_from=x['id'], horizon=40000,
                         save_horizon=False) for x in transfer]
    high = make_cases('high_decay',31,FOCAL,lr=.003,decay=1.)
    no = make_cases('no_decay',31,FOCAL,decay=0.)
    null = make_cases('shuffle',31,FOCAL,horizon=5000,shuffle=True)
    fork = [dict(x, id=x['id'].replace('main-','freeze-'), study='freeze',
                 capture_fork=False, save_horizon=False, fork_from=x['id']) for x in parents]
    for name, cases in [('main', main),('extended',ext),('transfer',transfer),
                        ('transfer_extended',ext_transfer),('high_decay',high),('no_decay',no),
                        ('shuffle',null),('freeze',fork)]:
        atomic_json(out/f'{name}.json', cases)
    with (out/'confirmation_seeds.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(('p','block','width','split_seed','init_seed','perm_seed'))
        for p, b in product((31,59), BLOCKS):
            for m in ((32,64,128,256) if p==31 else (64,256)):
                w.writerow((p,b,m,seed('confirmation',b,0,p),seed('confirmation',b,1,p,m),
                            seed('confirmation',b,2,p)))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('output', type=Path, default=Path('configs'), nargs='?')
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    manifests(args.output)
