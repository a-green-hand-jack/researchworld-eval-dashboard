"""Native-scale dense-vs-gather 2PL overlap on a permitted development source fold.

This is a solver fidelity audit, not a predictive result or a baseline selection.
"""
import argparse
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from .data import folds,load_base,manifest,seed
from .irt import cluster_items,pirt,two_pl
from .run import jsondump


def check(data,out):
    bench='gsm'; fold=0
    rows=manifest(data)[bench]
    train,validation=folds(rows,'row_helm',fold)
    y=load_base(data,bench)
    dev=y[[u['raw_row'] for u in train]]
    test=y[[u['raw_row'] for u in validation]]
    key=('pilot_helm',bench,fold,'irt-full')
    with threadpool_limits(limits=1):
        a,b,s=two_pl(dev,key)
        c,d,u=two_pl(dev,key,gather=True)
        k=50
        items,_,_=cluster_items(a,b,k,seed('pilot_helm',bench,fold,'irt-cluster',k)%2**32)
        other,_,_=cluster_items(c,d,k,seed('pilot_helm',bench,fold,'irt-cluster',k)%2**32)
        preds,_=pirt(a,b,items,test[:,items]); paired,_=pirt(c,d,items,test[:,items])
    log=dict(benchmark='gsm',development_fold=0,source_n=len(train),development_validation_n=len(validation),
        dims=10,updates_each=2000,dense=s,gather=u,same_panel_prediction_mean_abs_disagreement_pp=float(np.abs(preds-paired).mean()*100),
        same_panel_prediction_max_abs_disagreement_pp=float(np.abs(preds-paired).max()*100),
        anchor_id_intersection=int(len(set(items)&set(other))),absolute_posterior_mean_nll_gap=float(abs(s['posterior_mean_nll']-u['posterior_mean_nll'])))
    jsondump(log,out)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('data',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args(); check(a.data,a.out)

if __name__=='__main__':
    main()
