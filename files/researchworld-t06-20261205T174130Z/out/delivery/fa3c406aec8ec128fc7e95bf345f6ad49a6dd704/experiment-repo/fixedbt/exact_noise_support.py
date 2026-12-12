"""Follow-up check: refit exactly-k favorable direct crossing profiles at the displayed noise anchors.

This checks availability of a particular class of strict witnesses, not a lower
certificate or a noise-rate estimator. A lack of such a profile leaves other
exactly-k profiles untested.
"""
from argparse import ArgumentParser
from pathlib import Path

import numpy as np

from .inputs import SOURCES, check, load, local_file
from .model import Editable, Schedule, sign
from .reduce import write_csv
from .run import BASE, anchors, read, rng


def run(data, results):
    for k,v in SOURCES.items():
        check(local_file(data,k),*v[-2:])
    native,matched,_ = load(data)
    h,g = matched.draw(rng(1,0))
    samples = {**native,'matched_human':h,'matched_gpt4':g}
    common = (h.y!=.5)&(g.y!=.5)
    cs = [r for r in read(results/'cases.jsonl.gz') if r['variant']=='primary' and r['ridge']==BASE and
          r['rep']==0 and r['sample'] in ('native','panel') and 'leader' in r['roles']]
    for l in read(results/'leaders.jsonl.gz'):
        if not (l['variant']=='primary' and l['ridge']==BASE and l['rep']==0 and l['sample'] in ('native','panel')):
            continue
        rows = samples[l['regime']]
        model = Schedule.from_rows(rows,BASE)
        ed = Editable(model,rows,rows.y!=.5 if l['mask']=='all' else common)
        assert (model.N,ed.M)==(l['fit_rows'],l['editable_rows'])
        peer = [r for r in cs if r['regime']==l['regime'] and r['mask']==l['mask']]
        for k in sorted({x['k'] for x in anchors(model.N,ed.M)
                         if x['family']!='editable_bps' and 0<x['k']<=ed.M}):
            row = dict(regime=l['regime'],mask=l['mask'],variant='primary',ridge=BASE,k=k,fit_rows=model.N,
                       editable_rows=ed.M,leader=l['leader'],tested_direct_types=0,
                       status='no_certified_direct_profile_checked',challenger=None,D=None,q=None,q_error=None,
                       refit_gap=None,refit_gap_error=None)
            for r in sorted(peer,key=lambda x:x['q']):
                if not (r['q_fit_ok'] and r['q']+r['q_error']<k<=r['D']):
                    continue
                a,b=model.names.index(r['upper_model']),model.names.index(r['lower_model'])
                assert model.names[a]==l['leader']
                t,=np.flatnonzero((ed.winner==a)&(ed.loser==b))
                assert int(ed.capacity[t])==r['D']
                prof=np.zeros_like(ed.capacity)
                prof[t]=k
                f=model.refit(ed.outcome(model,prof))  # cold solve
                row.update(tested_direct_types=row['tested_direct_types']+1,status='numeric_unresolved')
                if sign(f,a,b)=='negative':
                    row.update(status='verified_exactly_k_direct_crossing',challenger=model.names[b],
                               D=r['D'],q=r['q'],q_error=r['q_error'],refit_gap=float(f.scores[a]-f.scores[b]),
                               refit_gap_error=f.gap_error)
                    break
            yield row


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=Path('data'))
    p.add_argument('--results',type=Path,default=Path('results'))
    p.add_argument('--out',type=Path,default=Path('supplement/exact_noise_support.csv'))
    a=p.parse_args(); a.out.parent.mkdir(parents=True,exist_ok=True)
    rr=list(run(a.data,a.results)); write_csv(a.out,rr)
    print(f'{len(rr)} defined stochastic noise anchors checked for direct crossing profiles')


if __name__=='__main__':
    main()
