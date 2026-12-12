"""HELM exact run joins and attainable score increments over observed item counts."""
import argparse
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

from census import ABS,BUDGET_PP,LEAD,check_witnesses,targets
from inputs import check_sources,parse_helm,subject_url
from solver import batch


def join_counts(root,b):
    ns=np.zeros(b.x.shape,dtype=int); good=np.zeros_like(ns); audit=[]; log=[]
    for j,slug in enumerate(b.tasks):
        file=root/'helm_subjects'/f'{slug}.json'
        blob=file.read_bytes(); a=json.loads(blob)
        log.append(dict(file=str(file.relative_to(root)),url=subject_url(slug),bytes=len(blob),sha256=sha256(blob).hexdigest()))
        h={c['value']:i for i,c in enumerate(a['header'])}
        assert a['title']=='subject: '+slug
        assert a['header'][h['EM']]['metadata']['metric']=='EM'
        assert a['header'][h['# eval']]['metadata']['metric']=='# eval'
        i_by=defaultdict(list)
        for ri,r in enumerate(a['rows']):
            i_by[tuple(r[0].get('run_spec_names',[]))].append((ri,r))
        for i,sp in enumerate(b.cells[:,j]):
            records=i_by.get((sp,),[])
            reason='verified'; n=m=None; ri=None; em=None
            if len(records)!=1:
                reason='missing_run' if len(records)==0 else 'ambiguous_run'
            else:
                ri,r=records[0]
                em=r[h['EM']]['value']; cnt=r[h['# eval']]['value']
                if not isinstance(cnt,(int,float)) or cnt<=0 or not float(cnt).is_integer(): reason='invalid_count'
                elif not isinstance(em,(int,float)) or abs(em-b.x[i,j])>1e-12: reason='inconsistent_em'
                elif abs(em*cnt-round(em*cnt))>1e-8: reason='em_not_on_lattice'
                else:
                    n,m=int(cnt),round(em*cnt)
                    assert 0<=m<=n
                    ns[i,j],good[i,j]=n,m
            audit.append(dict(id=b.ids[i],subject=slug,run_spec=sp,subject_table_row=ri,status=reason,
                              summary_em=b.x[i,j],joined_em=em,items=n,correct=m))
    return ns,good,pd.DataFrame(audit),log


def median_f(xs):
    s=sorted(xs); return s[len(s)//2]


def prefix(xs):
    p=[F(0)]
    for z in xs: p.append(p[-1]+z)
    return p


def lower_exact(row,cap,t):
    d=len(row); need=max(F(0),d*t[0]-sum(row))
    maxmean=prefix(sorted(cap,reverse=True))
    m=[need if c>=need else None for c in maxmean]
    g=[t[1]-x for x in row]
    spend=sorted(delta for delta,a in zip(g,cap) if 0<delta<=a)
    r=max(0,d//2+1-sum(delta<=0 for delta in g))
    med=[sum(spend[:r],F(0)) if r<=len(spend) and k>=r else None for k in range(d+1)]
    return m,med


def odd_exact(row,nn,cap,t):
    moves=[F(-((x-t)*int(n)).__floor__(),int(n)) for x,n in zip(row,nn)]
    eligible=sorted(y for y,a in zip(moves,cap) if 0<y<=a)
    r=max(0,len(row)//2+1-sum(x>=t for x in row))
    return [sum(eligible[:r],F(0)) if r<=len(eligible) and k>=r else None for k in range(len(row)+1)]


def run(raw,out):
    b=parse_helm(raw)
    count,correct,audit,log=join_counts(raw,b)
    chosen=(count>0).all(axis=1)
    assert b.x.shape[1]%2==1
    s,t,leaders,rank=targets(b.x)
    paired=~leaders[:,:2].any(axis=1); nr=rank<=(len(rank)+9)//10
    d=b.x.shape[1]
    idx=np.flatnonzero(chosen); x=b.x[idx]; ids=list(np.array(b.ids)[idx])
    out.mkdir(parents=True,exist_ok=True)
    audit.to_parquet(out/'item_joins.parquet',index=False)
    (out/'subject_sources.json').write_text(json.dumps(log,indent=2)+'\n')
    if len(idx)==0:
        raise ValueError('No rows with fully verified item counts')
    # Rival thresholds are those of the original complete HELM roster. The observed
    # all-row join permits exact rational reconstruction of every threshold.
    if not chosen.all():
        raise ValueError('Unverified rival accuracy counts: cannot assert exact rational rival threshold')
    xr=[[F(int(m),int(n)) for m,n in zip(mm,nn)] for mm,nn in zip(correct,count)]
    sc=np.asarray([[sum(r)/d,median_f(r)] for r in xr],dtype=object)
    tr=[[max(sc[j,q] for j in range(len(xr)) if j!=i)+F(1,10**6) for q in (0,1)] for i in idx]
    assert np.allclose(np.array(tr,dtype=float),t[idx,:2],atol=1e-12,rtol=0)
    bb=[None if not np.isfinite(q) else d*F(str(q))/100 for q in BUDGET_PP]
    cases=[]; sums=[]; verify_count=0
    for cap_index,c in enumerate(ABS):
        lim=np.minimum(count-correct,np.asarray([[int(F(str(c))*int(n)) for n in ns] for ns in count]))
        a=lim/count
        costs,w=batch(x,a,t[:,:2],np.array([0,1]))
        check_witnesses(x,a,t[:,:2],np.array([0,1]),costs,w)
        wc=np.clip(np.ceil(w*count[:,None,None,:]-2e-9).astype(np.int32),0,lim[:,None,None,:])
        support=(wc>0).sum(-1)
        assert np.all(support<=np.arange(d+1))
        continuous,w0=batch(x,np.minimum(1-x,c),t[:,:2],np.array([0,1]))
        check_witnesses(x,np.minimum(1-x,c),t[:,:2],np.array([0,1]),continuous,w0)
        lo=np.full(costs.shape,np.inf); hi=np.full_like(lo,np.inf); ex=np.full_like(lo,np.inf)
        states=np.full((len(x),2,d+1,len(bb)),2,dtype='int8') # 2 fail, 1 bounded ambiguous, 0 success
        exact_median_success=np.zeros((len(x),d+1,len(bb)),bool)
        verified_moves=np.zeros_like(wc)
        for i,nn in enumerate(count):
            caps=[F(int(a),int(n)) for a,n in zip(lim[i],nn)]
            x0=xr[i]
            lower=lower_exact(x0,caps,tr[i]); exactmed=odd_exact(x0,nn,caps,tr[i][1]);
            for q in (0,1):
                for k in range(d+1):
                    if lower[q][k] is None:
                        assert not np.isfinite(costs[i,q,k])
                        continue
                    lo[i,q,k]=float(lower[q][k]); assert abs(costs[i,q,k]-lo[i,q,k])<1e-10
                    verify_count+=1
                    # Use a strictly verified integer witness. If rounding near an
                    # integer left an exact gap, round positive edits outward, and
                    # ultimately use the witness's whole support with cap gains.
                    for rounded in [wc[i,q,k],np.minimum(lim[i],np.ceil(w[i,q,k]*nn+2e-9).astype(int))*(w[i,q,k]>0),lim[i]*(w[i,q,k]>0)]:
                        lift=[F(int(o),int(n)) for o,n in zip(rounded,nn)]
                        y=[v+e for v,e in zip(x0,lift)]
                        actual=(sum(y)/d if q==0 else median_f(y))
                        if actual>=tr[i][q]: break
                    assert actual>=tr[i][q], (i,q,k)
                    assert 0<=sum(o>0 for o in rounded)<=k and np.all(rounded<=lim[i])
                    verified_moves[i,q,k]=rounded
                    upper=sum(lift,F(0)); hi[i,q,k]=float(upper)
                    if q==1:
                        assert exactmed[k] is not None and lower[q][k]<=exactmed[k]<=upper, (i,k,tr[i][q],lower[q][k],exactmed[k],upper)
                        ex[i,q,k]=float(exactmed[k])
                    for j,B in enumerate(bb):
                        states[i,q,k,j]=0 if B is None or upper<=B else 2 if lower[q][k]>B else 1
                        if q==1:
                            exact_median_success[i,k,j]=(B is None or exactmed[k]<=B)
        assert np.array_equal(np.isfinite(lo),np.isfinite(costs))
        assert np.array_equal(np.isfinite(hi),np.isfinite(costs))
        assert (lo<=hi).all() and (continuous<=lo+1e-10).all()
        np.savez_compressed(out/f'item_witnesses_{cap_index}.npz',gained_correct=verified_moves,max_gain_items=lim)
        for k in range(d+1):
            for bp_i,bp in enumerate(BUDGET_PP):
                word=np.array(['success','ambiguous','failure'])
                state=states[:,:,k,bp_i]
                base=np.isfinite(continuous[:,:,k]) & (continuous[:,:,k]<=(np.inf if bb[bp_i] is None else float(bb[bp_i]))+1e-12)
                cases.append(pd.DataFrame(dict(id=ids,d=d,k=k,cap=c,budget_avg_pp=bp,paired=paired[idx],near=nr[idx],
                    discrete_mean=word[state[:,0]],discrete_median=word[state[:,1]],
                    original_mean=base[:,0],original_median=base[:,1],mean_lower=lo[:,0,k],median_lower=lo[:,1,k],
                    mean_upper=hi[:,0,k],median_upper=hi[:,1,k],median_exact=ex[:,1,k],
                    median_exact_success=exact_median_success[:,k,bp_i])))
                for cohort,m in [('all',paired[idx]),('near',(paired&nr)[idx])]:
                    a0,a1=base[m].T; q0,q1=state[m].T
                    sums.append(dict(cohort=cohort,n=int(m.sum()),d=d,k=k,cap=c,budget_avg_pp=bp,
                        cont_both=int((a0&a1).sum()),cont_mean_only=int((a0&~a1).sum()),cont_median_only=int((a1&~a0).sum()),
                        cont_neither=int((~a0&~a1).sum()),
                        cert_both=int(((q0==0)&(q1==0)).sum()),cert_mean_only=int(((q0==0)&(q1==2)).sum()),
                        cert_median_only=int(((q1==0)&(q0==2)).sum()),cert_neither=int(((q1==2)&(q0==2)).sum()),
                        ambiguous=int(((q0==1)|(q1==1)).sum()),ambiguous_mean=int((q0==1).sum()),ambiguous_median=int((q1==1).sum()),
                        exact_median_reach=int(exact_median_success[m,k,bp_i].sum())))
        print('discrete cap',c,'done',flush=True)
    pd.concat(cases,ignore_index=True).to_parquet(out/'item_cases.parquet',index=False)
    pd.DataFrame(sums).to_csv(out/'item_grid.csv',index=False)
    res=dict(scope='HELM original roster; all cells jointly verified',n_verified_targets=int(chosen.sum()),
             n_runs=int((count>0).sum()),rejected_or_unmatched=int((count==0).sum()),
             min_n=int(count.min()),max_n=int(count.max()),distinct_subject_counts=int((np.ptp(count,axis=0)>0).sum()),
             independent_rational_checks=verify_count)
    (out/'item_overview.json').write_text(json.dumps(res,indent=2)+'\n')


def main():
    p=argparse.ArgumentParser(__doc__); p.add_argument('--data',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); check_sources(a.data); run(a.data,a.out)


if __name__=='__main__':
    main()
