"""Independent reader for release evidence; does not import the production reducer."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from math import comb
import json
import os
os.environ['OPENBLAS_NUM_THREADS'] = os.environ['OMP_NUM_THREADS'] = '1'
import numpy as np


def reasons(phi):
    sorted_j = sorted(range(len(phi)), key=lambda i: -abs(phi[i]))
    third, fourth = (abs(phi[sorted_j[i]]) for i in (2,3))
    if third <= 1e-10 or third-fourth <= 1e-10:
        return None
    return {(i, 1 if phi[i]>0 else -1) for i in sorted_j[:3]}


def get_raw(path):
    with np.load(path, allow_pickle=False) as d:
        return {key:d[key] for key in d.files}


def replay(a, b):
    l, r = get_raw(a), get_raw(b)
    assert l.keys()==r.keys()
    for k in l:
        if k == 'timing_ms':
            continue
        if l[k].dtype.kind=='f':
            np.testing.assert_allclose(l[k],r[k],atol=2e-13,rtol=0,err_msg=k)
        else:
            np.testing.assert_array_equal(l[k],r[k],err_msg=k)
    print('Replay: exact match of keys/IDs/schedules, attributions and predictions within 2e-13; timing not compared.')


def verify(run, summary):
    s=json.loads(summary.read_text())
    entries={(x['data'],x['model'],x['budget'],x['method']):x for x in s['results']}
    keys = (run/'COMPLETE').read_text().splitlines()
    for ix,k in enumerate(keys):
        path=run/(k+'.npz')
        d,m = k.split('_')
        assert sha256(path.read_bytes()).hexdigest()==s['meta'][ix]['sha256']
        raw=get_raw(path)
        z,phi=raw['estimate'],raw['reference']
        nc,_,nb,_,nr,p=z.shape
        ids = raw['test_ids']
        assert len(set(ids))==nc==96 and not (set(ids)&set(raw['pilot_ids']))
        assert set(ids) <= set(raw['heldout_ids'])
        assert set(raw['bg_ids']) <= set(raw['train_ids']) and len(raw['bg_ids'])==16
        np.testing.assert_allclose(z.sum(axis=-1)-raw['f_x'][:,None,None,None,None]+raw['base'],0,rtol=0,atol=1e-11)
        counts=np.zeros((nc,nb,6),int)
        elig=np.zeros(nc, dtype=bool)
        for i, target in enumerate(phi):
            t = reasons(target)
            norm = sum(abs(target))
            if t is None or norm<=1e-10:
                continue
            elig[i] = True
            for b in range(nb):
                for r in range(nr):
                    a, q = z[i,0,b,:,r]
                    rev = z[i,1,b,0,r]
                    pm = (a+q)*.5
                    t1,t2 = reasons(a),reasons(q)
                    yes = (t1==t) and (sum(abs(a-target)) <= .2*norm)
                    yes_rev = (reasons(rev)==t) and (sum(abs(rev-target)) <= .2*norm)
                    pool = (reasons(pm)==t) and (sum(abs(pm-target)) <= .2*norm)
                    agreement = t1 is not None and t1==t2
                    counts[i,b] += [yes,yes_rev,pool,agreement,agreement and not yes,agreement and t1!=t]
        totals=counts.sum(axis=0)
        n=elig.sum(); denom=n*nr
        for b, budget in enumerate(raw['budget']):
            a,v,u,c,g,w=totals[b]
            i,j=entries[d,m,budget,'iid'],entries[d,m,budget,'reverse']
            assert i['eligible']==j['eligible']==n
            for row,col,cnt,nn in [(i,'joint',a,denom),(j,'joint',v,denom),(j,'delta_vs_iid',v-a,denom),
                                   (i,'pooled_joint',u,denom),(i,'gate_coverage',c,denom),
                                   (i,'gate_fail',g,c),(i,'gate_signed_fail',w,c)]:
                z0=row[col]
                assert z0['denom']==nn and z0['num']==cnt and z0['value']==(cnt/nn if nn else None)
            assert i['rows']==(budget*(p-1)+1)*16+1
        # Independent bootstrap calculation for the two key contrasts and gate risk.
        rng=np.random.default_rng([s['boot_seed'],ix])
        draws=[]
        for _ in range(s['boot']):
            wt=rng.multinomial(nc,[1/nc]*nc)
            cal=lambda b,j: sum(int(a)*int(c) for a,c in zip(wt,counts[:,b,j]))
            n0=nr*sum(int(a) for a,ok in zip(wt,elig) if ok)
            draws.append([(cal(1,1)-cal(1,0))/n0,(cal(3,0)-cal(1,0))/n0,cal(1,4)/cal(1,3)])
        cis=np.percentile(draws,[2.5,97.5],axis=0).T
        vals=[entries[d,m,8,'reverse']['delta_vs_iid'],entries[d,m,128,'iid']['dose_vs_8'],entries[d,m,8,'iid']['gate_fail']]
        np.testing.assert_allclose(cis,[[z0['lo'],z0['hi']] for z0 in vals],atol=2e-15,rtol=0)
        print(f"{k}: audit case keys, all pass/gate/pool counts, two paired contrasts and gate interval verified.")


def exact_check(run, raw_dir):
    # Independent entire RF game for a German test case. For a single background row,
    # exactly equal feature values are dummy players. Directly evaluate all remaining
    # vertices with sklearn, and weight each paired difference by the subset coefficient.
    from datasets import setup, fit
    saved=get_raw(run/'german_forest.npz')
    ids0=int(saved['test_ids'][0]); truth=saved['reference'][0]
    x,y,ids,cols,cats,train,_,_,bi,_ = setup(raw_dir,'german')
    rf=fit('german','forest',x,y,cols,cats,train)
    point=x[np.flatnonzero(ids==ids0)[0]]
    tot=np.zeros(len(point))
    queried=0
    for bg in x[bi]:
        vary=np.flatnonzero(point!=bg)
        p=len(vary)
        if p==0:
            continue
        vv=np.arange(1<<p, dtype=np.int32)
        vals=np.empty(len(vv))
        for a in range(0,len(vv),8192):
            az=vv[a:a+8192]
            t=np.broadcast_to(bg,(len(az),len(bg))).copy()
            t[:,vary]=np.where((az[:,None]&(1<<np.arange(p)))!=0,point[vary],bg[vary])
            vals[a:a+len(az)]=rf.predict_proba(t)[:,1]
        queried+=len(vv)
        for z,j in enumerate(vary):
            bit=1<<z
            low=vv[(vv&bit)==0]
            coef=np.fromiter((1/(p*comb(p-1,int(t).bit_count())) for t in low),float,len(low))
            tot[j]+=np.dot(vals[low+bit]-vals[low],coef)
    tot/=len(bi)
    np.testing.assert_allclose(tot,truth,atol=2e-13,rtol=0)
    print(f"German RF direct reference verification (first row {ids0}): {queried} sklearn hybrid rows; max discrepancy {max(abs(tot-truth)):.3g}.")


if __name__=='__main__':
    ap=ArgumentParser()
    ap.add_argument('--run',type=Path,default=Path('results/confirm'))
    ap.add_argument('--summary',type=Path,default=Path('results/summary/summary.json'))
    ap.add_argument('--raw',type=Path,default=Path('data/raw'))
    ap.add_argument('--exact',action='store_true')
    ap.add_argument('--replay',type=Path)
    a=ap.parse_args()
    verify(a.run,a.summary)
    if a.exact:
        exact_check(a.run,a.raw)
    if a.replay:
        replay(a.run/'pima_logistic.npz',a.replay/'pima_logistic.npz')
