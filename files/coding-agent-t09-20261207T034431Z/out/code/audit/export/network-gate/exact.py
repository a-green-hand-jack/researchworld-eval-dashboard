#!/usr/bin/env python3
"""Outcome-free exact lower bound on HT-100 population RMSE from independent unit noise."""
import argparse
import csv
from pathlib import Path

import numpy as np
from scipy.special import bdtrc, logsumexp
from simulate import P, graph


def main():
    cmd=argparse.ArgumentParser(); cmd.add_argument('--out',type=Path,required=True); a=cmd.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for idx,g in enumerate(P['graphs']):
        _,_,degree,counts,own,meta=graph(idx)
        for d,exponent in [('Individual',1+degree),('Cluster',1+np.diff(counts.indptr)-(own>0))]:
            v=(np.log(2)+logsumexp(exponent*np.log(2)))/2 - np.log(len(degree)) + np.log(P['sigma'])
            rows.append(dict(graph=g[0],design=d,max_exponent=max(exponent),log10_rmse_floor=v/np.log(10)))
    with (a.out/'ht_floor.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    with (a.out/'exact.tex').open('w') as f:
        for r in rows:
            if r['graph']=='Stanford3':
                f.write(f"\\newcommand{{\\htFloor{r['design'][0]}}}{{{r['log10_rmse_floor']:.2f}}}\n")
    # Calculate expected pool composition without reading outcomes or simulation draws.
    i = next(i for i,r in enumerate(P['graphs']) if r[0]=='Stanford3')
    _,_,deg,_,_,_ = graph(i)
    tail = bdtrc((4*deg+4)//5-1,deg,.5)
    low = deg<=20
    with (a.out/'exposure_composition.csv').open('w',newline='') as f:
        w=csv.writer(f); w.writerow(['graph','design','low_cutoff','low_node_pct','upper_expected_count','upper_low_pct'])
        w.writerow(['Stanford3','Individual',20,100*low.mean(),tail.sum(),100*tail[low].sum()/tail.sum()])
    with (a.out/'exact.tex').open('a') as f:
        f.write(f"\\newcommand{{\\lowNodePct}}{{{100*low.mean():.1f}}}\n")
        f.write(f"\\newcommand{{\\upperCount}}{{{tail.sum():.1f}}}\n")
        f.write(f"\\newcommand{{\\upperLowPct}}{{{100*tail[low].sum()/tail.sum():.1f}}}\n")
    print('Computed',len(rows),'exact HT independent-noise floors; Stanford3 exposure composition.')

if __name__=='__main__':
    main()
