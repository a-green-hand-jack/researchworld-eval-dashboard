"""Read back exact paid-control risks from the primary per-fit moments; no refits."""
import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np

from audit import risk


def comparisons(cases):
    infos = sorted(cases.glob('*.json'))
    if len(infos) != 235:
        raise ValueError('Expected all 235 locked case shards')
    for fp in infos:
        meta = json.loads(fp.read_text())
        with np.load(fp.with_suffix('.npz'),allow_pickle=False) as z:
            assert meta['draws']==256 and set(meta['budgets'])=={'20','50','100'}
            keys = {k:meta[k] for k in ('benchmark','regime','repeat','fold')}
            for b, bd in meta['budgets'].items():
                pp = f'b{b}_'
                choice = bd['policy']
                sel = z[f'{pp}k{choice["k"]}_cond_mom']
                full = z[pp+'k0_cond_mom'][:,0].mean()*1e4
                selected = risk(sel,choice['beta']).mean()*1e4
                for panel, dd in zip(('quarter','half'), bd['audits'][1:], strict=True):
                    k = dd['k']
                    s = f'{pp}k{k}_'
                    moms = z[s+'cond_mom']
                    for estimator, beta, mom in (('raw',0.,moms), ('shared_prior',dd['prior_beta'],z[s+'prior_mom']),
                                                ('ridge_source_best',dd['beta'],moms), ('ridge_unshrunk',1.,moms)):
                        rc = risk(mom,beta).mean()*1e4
                        gain = full-rc
                        yield dict(**keys,budget=int(b),panel=panel,k=k,estimator=estimator,beta=beta,
                                   literal_mse_pp2=full,selected_mse_pp2=selected,control_mse_pp2=rc,
                                   gain_vs_literal_pp2=gain,gain_vs_selected_pp2=selected-rc,
                                   any_paid_gain=gain>1e-10,material_gain=gain>.05*full+1e-10)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cases',type=Path,default=Path('results/cases'))
    p.add_argument('--only-positive',action='store_true',help='Show only controls beating literal stratification')
    a=p.parse_args()
    rows=comparisons(a.cases)
    first=next(rows)
    w=csv.DictWriter(sys.stdout,fieldnames=tuple(first),lineterminator='\n')
    w.writeheader()
    if first['any_paid_gain'] or not a.only_positive:
        w.writerow(first)
    for row in rows:
        if row['any_paid_gain'] or not a.only_positive:
            w.writerow(row)
