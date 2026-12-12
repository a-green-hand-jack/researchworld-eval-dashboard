"""Independently refit and validate delivered exact references on two audit rows per cell.

Direct encoded predictions (no cached layer deltas) and full weighted projection
(not the Shapley marginal-sum implementation) are used for low-dimensional cells.
For German use one small active donor table at a time and average by linearity.
"""
from argparse import ArgumentParser
import json
from math import comb
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from data import load, split, DATA_SEED
from models import fit_neural, fit_tree


def direct_projection(model, x, bg):
    d = len(x)
    if d > 10 and len(bg)>1:
        return np.mean([direct_projection(model,x,b[None,:]) for b in bg],axis=0)
    active = np.flatnonzero(np.any(bg != x[None,:],axis=0))
    k = len(active)
    result = np.zeros(d)
    if k==0:
        return result
    z = ((np.arange(1<<k,dtype=np.int32)[:,None] >> np.arange(k)) & 1).astype(bool)
    v = []
    for part in np.array_split(z,max(1,(len(z)*len(bg)+8191)//8192)):
        rows = np.broadcast_to(bg,(len(part),len(bg),d)).copy()
        rows[:,:,active] = np.where(part[:,None,:],x[active],bg[None,:,active])
        v.extend(model.predict(rows.reshape(-1,d)).reshape(len(part),-1).mean(axis=1))
    total, interior = v[-1]-v[0], np.asarray(v[1:-1])-v[0]
    if k==1:
        result[active] = total
        return result
    zs = z[1:-1,:]
    cent = zs.mean(axis=-1)
    weights = np.array([0]+[(k-1)/(comb(k,s)*s*(k-s)) for s in range(1,k)])[zs.sum(axis=-1)]
    # Full distribution centered Gram matrix equals (k-1)/k times the
    # projection onto sum-zero vectors, so no numerical solve is needed.
    rhs = (zs-cent[:,None]).T @ (weights*(interior-cent*total))
    result[active] = rhs*k/(k-1)+total/k
    return result


def main(a):
    out=[]
    for ds in DATA_SEED:
        x,y,ids,_,cat,_=load(a.data,ds)
        tr,va,cal,audit,bg=split(len(x),ds)
        for family in ('tree','neural'):
            seed=DATA_SEED[ds]+901
            model,_=(fit_tree(x,y,tr,va,seed) if family=='tree' else fit_neural(x,y,tr,va,cat,seed))
            with np.load(a.cases/f'{ds}-{family}.npz') as z:
                for i,which in enumerate((0,2)):
                    row=audit[i]
                    compare=z['ref'][len(cal)+i,which]
                    independent=direct_projection(model,x[row],x[bg[which]])
                    err=float(np.max(np.abs(compare-independent)))
                    assert z['row_id'][len(cal)+i] == ids[row] and err < 3e-5, (ds,family,err)
                    record=dict(dataset=ds,model=family,processed_row=int(ids[row]),background=which,max_abs_error=err)
                    print(record,flush=True); out.append(record)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(out,indent=2)+'\n')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=Path('data'))
    p.add_argument('--cases',type=Path,default=Path('results/cases'))
    p.add_argument('--out',type=Path,default=Path('results/verification.json'))
    with threadpool_limits(limits=1):
        main(p.parse_args())
