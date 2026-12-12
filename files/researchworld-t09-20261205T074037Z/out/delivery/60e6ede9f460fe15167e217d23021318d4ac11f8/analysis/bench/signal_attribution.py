"""Descriptive degree decomposition of the frozen all-draw fixed-bump signal.

This is an exploratory explanatory diagnostic, not a new model or decision test.
No outcomes are generated and no assignment not in the overlap panel is used.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

from .graphs import SPECS, load_graph, rng

CUTS = (4,15,63,255)
NAMES = ('1–4','5–15','16–63','64–255','256+')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--confirm',type=Path,required=True)
    p.add_argument('--topup',type=Path,required=True)
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    cases=[]
    for spec in SPECS:
        if not spec.core:continue
        g=load_graph(spec,a.archive)
        fit=[pd.read_parquet(path,columns=['design','phase','draw','shuffle','assign_sha','bump_norm_0p25'])
             for path in sorted((a.confirm/spec.name).glob('*/cases.parquet'))]
        f=pd.concat(fit)
        top=a.topup/spec.name/'topup.parquet'
        if top.exists():
            f=pd.concat([f,pd.read_parquet(top,columns=list(f.columns))])
        assert not f.duplicated(['phase','draw','design']).any() and f.groupby(['phase','draw']).size().eq(3).all()
        assert len(f)==4096*3
        strata=np.searchsorted(CUTS,g.d,side='left')
        nstr=np.bincount(strata,minlength=len(NAMES))
        for (phase,draw),res in f.groupby(['phase','draw']):
            sh = int(rng(spec,int(phase),int(draw),1).integers(8))
            labels=rng(spec,int(phase),int(draw),2).integers(0,2,24,dtype=np.int32)
            nbits=rng(spec,int(phase),int(draw),3).integers(0,2,len(g.d),dtype=np.int32)
            z=dict(node=nbits,aligned=labels[g.partitions[1].labels],shuffled=labels[g.partitions[2+sh].labels])
            for r in res.itertuples():
                asg=z[r.design]
                assert sh==r.shuffle and hashlib.sha256(np.packbits(asg).tobytes()).hexdigest()==r.assign_sha
                s=g.adj@asg
                u=np.where(asg,g.d-s,s)/g.d
                b2=4*np.maximum(.25-u,0.)**4
                var=np.bincount(strata,weights=b2,minlength=len(NAMES))
                assert np.isclose(var.sum(),r.bump_norm_0p25**2,rtol=2e-12,atol=1e-13)
                end=np.bincount(strata[u==0],minlength=len(NAMES)); near=np.bincount(strata[u<.25],minlength=len(NAMES))
                for k,band in enumerate(NAMES):
                    cases.append((spec.name,r.design,phase,draw,sh,band,int(nstr[k]),int(end[k]),int(near[k]),var[k]))
    a.out.mkdir(parents=True,exist_ok=True)
    v=pd.DataFrame(cases,columns=['graph','design','phase','draw','shuffle','degree_bin','n_bin','exact_count','near_count','bump_signal2'])
    v.to_parquet(a.out/'degree_signal.parquet',index=False,compression='zstd')
    u=v.groupby(['graph','design','degree_bin']).agg(draws=('draw','size'),vertices=('n_bin','first'),
            mean_endpoint_count=('exact_count','mean'),mean_near_count=('near_count','mean'),mean_signal2=('bump_signal2','mean')).reset_index()
    total=u.groupby(['graph','design']).mean_signal2.transform('sum')
    u['fraction_mean_signal2']=u.mean_signal2/total
    u.to_csv(a.out/'degree_signal_summary.csv',index=False,float_format='%.15g')


if __name__=='__main__':main()
