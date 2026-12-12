"""Run the locked continuous-score census and produce paired views."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from inputs import check_sources, parse_helm, parse_hf
from solver import TOL, RULES, scores, batch, batch_cost

LEAD = 1e-6
ABS = (0.01,0.025,0.05,0.10,0.20,0.40,1.)
PROP = (0.1,0.25,0.50,1.)
BUDGET_PP = (0.25,0.5,1.,2.5,5.,10.,np.inf)
NEAR_TOL = 1e-12
NUM_BRACKET = 1e-11
MODES = ('actual','mean_gap','median_gap')
LABEL = ('neither','mean_only','other_only','both')


def targets(x, eps=LEAD):
    s = scores(x)
    j = np.argmax(s,axis=0)
    top = s[j,np.arange(s.shape[1])]
    rival = np.broadcast_to(top,s.shape).copy()
    for q in range(s.shape[1]):
        rival[j[q],q]=np.max(np.delete(s[:,q],j[q]))
    leaders = s >= top-NEAR_TOL
    rank = 1+len(x)-np.searchsorted(np.sort(s[:,0]),s[:,0]+NEAR_TOL,side='right')
    return s,rival+eps,leaders,rank


def threshold_modes(s, t):
    g = t-s
    return (t, np.column_stack((t[:,0],s[:,1]+g[:,0])), np.column_stack((s[:,0]+g[:,1],t[:,1])))


def bounds(x,c,law='absolute'):
    return (1-x)*c if law == 'proportional' else np.minimum(c,1-x)


def passes(cost, d, bp):
    return np.isfinite(cost) & (cost <= d * (bp/100) + TOL)


def keys(d):
    return sorted({(d+9)//10,(d+3)//4,(d+1)//2,d})


def outcome(z):
    return z[...,0].astype(np.int8)+2*z[...,1].astype(np.int8)


def check_witnesses(x, a, t, ids, c, w):
    # Recalculate in NumPy rather than the JIT routine, on the witness itself.
    d=x.shape[1]
    assert np.isfinite(w).all() and (w >= -TOL).all()
    finite = np.isfinite(c)
    assert (w <= a[:,None,None,:]+TOL).all()
    assert (np.sum(w > TOL,axis=-1) <= np.arange(d+1)[None,None,:]).all()
    assert (np.abs(w.sum(axis=-1)[finite]-c[finite]) <= 2*d*TOL).all()
    yy = x[:,None,None,:]+w
    zz = np.sort(yy,axis=-1)
    agg = (yy.mean(axis=-1),(zz[...,d//2]+zz[...,(d-1)//2])/2,zz[...,(d+3)//4-1])
    achieved=np.stack([agg[r][:,j] for j,r in enumerate(ids)],axis=1)
    slack = achieved-t[:,:,None]
    assert (slack[finite] >= -4*TOL).all()
    assert np.all(c[:,:,1:] <= c[:,:,:-1]+TOL)
    assert np.array_equal(finite[:,:,0],t <= scores(x)[:,ids]+TOL)
    assert np.array_equal(finite[:,:,-1],t <= scores(x+a)[:,ids]+TOL)
    assert (w[~finite] == 0).all()
    return float(np.max(np.maximum(0.,-slack[finite]), initial=0.)), int(finite.sum())


def case_frame(board, k, c, mode, law, compar, ids, ix, member, near, valid, t, costs):
    take=np.repeat(ix,len(k))
    krow=np.tile(k,len(ix))
    return pd.DataFrame(dict(board=board, comparison=compar, mode=mode, cap_law=law,
        cap=c, d=costs.shape[-1]-1, k=krow, row=take,
        id=np.asarray(ids)[take], paired=member[take], near=near[take], valid=valid[take],
        t_mean=t[take,0], t_other=t[take,1], above_mean=t[take,0]>1,
        above_other=t[take,1]>1, cost_mean=costs[take,0,krow], cost_other=costs[take,1,krow]))


def counts(mask, fin, zs):
    diff=100*(fin[mask,1][np.isfinite(fin[mask]).all(axis=1)] - fin[mask,0][np.isfinite(fin[mask]).all(axis=1)])
    if len(diff):
        q=np.quantile(diff,[0.1,.5,.9]).tolist()
    else:
        q=[None]*3
    hits=np.bincount(zs[mask],minlength=4)
    return dict(n=int(mask.sum()), **dict(zip(LABEL,hits)), n_finite_pairs=len(diff),
                diff_pp_q10=q[0], diff_pp_q50=q[1], diff_pp_q90=q[2])


def calc_rows(board, compar, mode, law, c, klist, membership, costs, low=None, high=None):
    d=costs.shape[-1]-1
    for k in klist:
        f=costs[:,:,k]
        for bp in BUDGET_PP:
            z=outcome(passes(f,d,bp))
            ambiguous=np.zeros(len(z),bool) if low is None else (
                outcome(passes(low[:,:,k],d,bp)) != outcome(passes(high[:,:,k],d,bp)))
            for cohort,mask in membership.items():
                yield dict(board=board,cohort=cohort,comparison=compar,mode=mode,d=d,cap_law=law,cap=c,
                           k=k,budget_avg_pp=bp,ambiguous_rows=int((ambiguous & mask).sum()),**counts(mask,f,z))


def save_census(board, out):
    b=board.name; x=board.x; n,d=x.shape
    s,t,l,rank=targets(x)
    ts=threshold_modes(s,t)
    fixed=~l[:,:2].any(axis=1)
    lowtail=~l[:,[0,2]].any(axis=1)
    near=rank <= (n+9)//10
    valid = (np.max(np.concatenate(ts[1:],axis=1),axis=1) <= 1)
    memberships=dict(all=fixed,near=fixed & near,valid=fixed & valid,valid_near=fixed & near & valid)
    lmembers=dict(all=lowtail,near=lowtail & near)
    out.mkdir(parents=True,exist_ok=True)
    board.roster.to_parquet(out/'roster.parquet',index=False)
    tr=pd.DataFrame({'id':board.ids,'row':np.arange(n),'rank_mean':rank,'paired_median':fixed,
                     'paired_quartile':lowtail,'near':near,'valid':valid})
    for q,r in enumerate(RULES):
        tr['base_'+r]=s[:,q]; tr['t_'+r]=t[:,q]; tr['g_'+r]=t[:,q]-s[:,q]; tr['leader_'+r]=l[:,q]
    tr['t_mean_median_gap']=ts[2][:,0]; tr['t_median_mean_gap']=ts[1][:,1]
    tr.to_parquet(out/'targets.parquet',index=False)
    result={'board':b,'n_tasks':d,'task_names':board.tasks,'n_source':len(board.roster),'n_eligible':n,
            'excluded':board.roster.loc[~board.roster.included,['id','exclusion']].to_dict('records'),
            'max_abs_reconciliation_pp':float(board.roster.reconciliation_pp.abs().max()),
            'n_paired_median':int(fixed.sum()),'n_paired_quartile':int(lowtail.sum()),'n_near_rank_cutoff':(n+9)//10,
            'n_near_paired_median':int((near&fixed).sum()),'n_near_paired_quartile':int((near&lowtail).sum()),
            'n_common_valid':int((valid&fixed).sum()),'n_valid_near':int((valid&fixed&near).sum()),
            'above_mean_median_gap':int(((ts[2][:,0]>1)&fixed).sum()),
            'above_median_mean_gap':int(((ts[1][:,1]>1)&fixed).sum()),
            'leaders':{r:[dict(id=board.ids[i],score=float(s[i,q]),strict_already=bool(s[i,q]>=t[i,q]-TOL))
                          for i in np.flatnonzero(l[:,q])] for q,r in enumerate(RULES)},
            'max_witness_shortfall':0.,'n_witnesses':0}
    cases=[]; rows=[]; transitions=[]; breadth=[]
    comparer=[('median','actual',np.array([0,1]),ts[0][:,:2],fixed,memberships),
              ('median','mean_gap',np.array([0,1]),ts[1],fixed,memberships),
              ('median','median_gap',np.array([0,1]),ts[2],fixed,memberships),
              ('lower_quartile','actual',np.array([0,2]),ts[0][:,[0,2]],lowtail,lmembers)]
    for cap_index,c in enumerate(ABS):
        a=bounds(x,c)
        saved={}; per_anchor={}
        for cmp,mode,rules,th,mem,group in comparer:
            cc,w=batch(x,a,th,rules)
            safemin,n_wit=check_witnesses(x,a,th,rules,cc,w)
            result['max_witness_shortfall']=max(result['max_witness_shortfall'],safemin)
            result['n_witnesses']+=n_wit
            below=batch_cost(x,a,th-NUM_BRACKET,rules)
            above=batch_cost(x,a,th+NUM_BRACKET,rules)
            # No duplicated source score matrices in delivered results. Acquire x through inputs.py.
            prefix=cmp+'_'+mode
            saved[prefix+'_delta']=w
            saved[prefix+'_lo']=below
            saved[prefix+'_hi']=above
            cases.append(case_frame(b,np.arange(d+1),c,mode,'absolute',cmp,board.ids,np.arange(n),mem,near,
                                    valid if cmp=='median' else np.ones(n,bool),th,cc))
            rows.extend(calc_rows(b,cmp,mode,'absolute',c,range(d+1),group,cc,below,above))
            if cmp=='median':
                per_anchor[mode]=cc
                if mode=='actual':
                    for bp in BUDGET_PP:
                        reach=passes(cc,d,bp)
                        mk=np.where(reach.any(axis=-1),reach.argmax(axis=-1),-1)
                        breadth.append(pd.DataFrame(dict(board=b,id=board.ids,cap=c,budget_avg_pp=bp,
                            paired=fixed,near=near,min_k_mean=mk[:,0],min_k_median=mk[:,1])))
        np.savez_compressed(out/f'witnesses_{cap_index}.npz', **saved)
        for k in range(d+1):
            for bp in BUDGET_PP:
                za,zm,zd=(outcome(passes(per_anchor[m][:,:,k],d,bp)) for m in MODES)
                history=za*16+zm*4+zd
                for cohort,mask in memberships.items():
                    hist=np.bincount(history[mask],minlength=64)
                    for j in np.flatnonzero(hist):
                        transitions.append(dict(board=b,cohort=cohort,d=d,k=k,cap=c,budget_avg_pp=bp,n=int(mask.sum()),
                            actual=LABEL[j//16],mean_gap=LABEL[j//4%4],median_gap=LABEL[j%4],count=hist[j]))
    pd.concat(cases,ignore_index=True).to_parquet(out/'cases.parquet',index=False)
    pd.concat(breadth,ignore_index=True).to_parquet(out/'min_breadth.parquet',index=False)
    pd.DataFrame(rows).to_csv(out/'paired_grid.csv',index=False)
    pd.DataFrame(transitions).to_csv(out/'transitions.csv',index=False)
    (out/'cohort.json').write_text(json.dumps(result,indent=2)+'\n')
    print(b,'checked',result['n_witnesses'],'finite witnesses',flush=True)


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    log=check_sources(a.data)
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/'primary_sources.json').write_text(json.dumps(log,indent=2)+'\n')
    for b in (parse_helm(a.data),parse_hf(a.data)):
        save_census(b,a.out/b.name)


if __name__ == '__main__':
    main()
