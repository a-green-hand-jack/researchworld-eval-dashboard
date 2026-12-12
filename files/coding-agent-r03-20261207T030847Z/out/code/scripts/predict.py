"""CLI for Trace on a custom wide score matrix; no leaderboard-specific assumptions."""
import argparse
import json
import numpy as np
import pandas as pd
from methods import moments,base_corr,shrink,choose,condition

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('matrix',help='CSV: first column model ID; subsequent columns tasks; missing blanks; scores in [0,1]')
    p.add_argument('--budget',type=int,required=True)
    p.add_argument('--targets',nargs='+',help='optional pre-protected targets; default: all unmeasured tasks')
    p.add_argument('--allow',nargs='+',help='optional feasible probe list; default: all non-protected tasks')
    p.add_argument('--shrinkage',type=float,default=.15,help='validate on historical models where possible')
    p.add_argument('--observations',help='JSON mapping from selected task names to measured scores; omit for panel only')
    a=p.parse_args(); df=pd.read_csv(a.matrix,index_col=0); tasks=list(df.columns); x=df.to_numpy(float)
    if not tasks or not df.index.is_unique or not df.columns.is_unique or np.isinf(x).any() or not (((x>=0)&(x<=1))|np.isnan(x)).all(): p.error('invalid matrix')
    def ids(ls):
        if not set(ls)<=set(tasks): p.error(f'unknown tasks: {set(ls)-set(tasks)}')
        return np.array([i for i,t in enumerate(tasks) if t in ls],dtype=int)
    t=ids(a.targets or tasks); allowed=ids(a.allow or tasks)
    if a.targets: allowed=np.setdiff1d(allowed,t)
    if not 0<=a.budget<=len(allowed) or (not a.targets and a.budget==len(tasks)): p.error('infeasible budget or no targets left')
    if not 0<a.shrinkage<=1: p.error('shrinkage must be in (0,1]')
    mu,sd,r,n=moments(x); cov=shrink(base_corr(r,n,20),sd,a.shrinkage)
    s=choose(cov,allowed,t,a.budget,'trace'); picked=[tasks[i] for i in s]; result={'selected':picked}
    if a.observations:
        yy=json.loads(a.observations)
        if set(yy)!=set(picked) or not all(isinstance(v,(int,float)) and 0<=v<=1 for v in yy.values()): p.error('observations must be scores for exactly the selected probes')
        t=np.setdiff1d(t,s)
        b,_=condition(cov,s,t)
        preds=np.clip(mu[t]+(np.array([yy[q] for q in picked])-mu[s])@b,0,1)
        result['inferred']={tasks[i]:float(v) for i,v in zip(t,preds)}
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
