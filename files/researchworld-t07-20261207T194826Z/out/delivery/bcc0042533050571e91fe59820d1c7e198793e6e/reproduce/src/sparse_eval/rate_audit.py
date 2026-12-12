"""Bundled rate checker bridge: primary pair-loss count rates by arm and panel."""
import argparse
from pathlib import Path

from .analyze import table
from .data import seed
from .metrics import rank_pairs
from .run import load_config,jsondump
from .verify import load_fold


def expected(sp):
    panel='publisher_openllm'
    R=sp['replays'][panel]['50']
    for b in sp['benchmarks'][panel]:
        for f in sp['folds'][panel]:
            for arm,law in [('aipw_equation','uniform'),('strat_crossfit','stratified')]:
                cell=f'{panel}/{b}/{f}/50/{arm}/pair_loss'
                yield b,f,arm,cell,R,[dict(cell=cell,replicate=str(r),block=f'bundle{r}',seed=str(seed(panel,b,f,'outer-panel',r,law))) for r in range(R)]


def make_plan(path):
    sp,cfg=load_config('publisher_openllm')
    j=list(expected(sp))
    # Structural no-pair support is not ruled out by design; outcomes mark it.
    jsondump(dict(revision=cfg,rows=[r for *_,rows in j for r in rows],min_blocks={cell:0 for _,_,_,cell,_,_ in j}),path)


def make_rates(work,path):
    sp,cfg=load_config('publisher_openllm')
    rows=[]
    for b,f,arm,cell,R,identities in expected(sp):
        _,_,z=load_fold(work,'publisher_openllm',b,f)
        pred=z['pred_50'][:,:,list(z['arms_50']).index(arm)]; y=z['truth_counts']; N=int(z['n_items']); z.close()
        _,_,d,count,_=rank_pairs(pred,y,N)
        n=2*int((d!=0).sum())
        nums=count[:,d!=0].sum(axis=1)
        rows.extend(dict(**ids,revision=cfg,status='ok',numerator=int(num),denominator=n,
                value=(float(num/n) if n else ''),na_reason=('' if n else 'no_truth_unequal_pair'))
                for ids,num in zip(identities,nums,strict=True))
    table(rows,path)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--work',type=Path)
    p.add_argument('--rates',type=Path)
    a=p.parse_args()
    make_plan(a.plan)
    if a.work:
        if not a.rates:
            p.error('--rates is required when --work is supplied')
        make_rates(a.work,a.rates)

if __name__=='__main__':
    main()
