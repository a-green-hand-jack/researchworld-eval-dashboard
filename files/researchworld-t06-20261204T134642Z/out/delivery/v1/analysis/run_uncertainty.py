"""Synthetic relabeling Monte Carlo, Arena row bootstrap and paired MT question bootstrap."""
import argparse
from itertools import combinations
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd
from scipy.stats import beta

from .audit import Auditor, grid
from .bt import BT
from .data import load

N_TRIALS = 2000
MC_SEED = 1589689
BOOT_SEED = 4872691
N_BOOT = 2000
MC_INTERVAL_PROCEDURE = {'display': 'pointwise_equal_tail_95_cp_bound_over_ambiguous_counts',
                         'separate_upper_only': 'pointwise_upper_95_cp_at_events_plus_ambiguous'}


def targets(aud,full):
    sc=aud.sc
    leader,status=aud.leading()
    winner={tuple(sorted((leader,v))) for v in aud.rank[1:]} if status=='strict' else set()
    adjacent={tuple(sorted((u,v))) for u,v in zip(aud.rank[:5],aud.rank[1:5])}
    ids=list(combinations(range(len(sc.models)),2)) if full else sorted(winner|adjacent)
    ix=np.array(ids,dtype=int).reshape(-1,2)
    bs=[aud.b.sign(aud.s,aud.f,u,v) for u,v in ids]
    rows=[dict(decision='pair',model_x=sc.models[u],model_y=sc.models[v],
               orientation=s,is_top5_adjacent=(u,v) in adjacent,is_winner_challenger=(u,v) in winner,
               baseline_gap=float(aud.f.theta[u]-aud.f.theta[v])) for (u,v),s in zip(ids,bs)]
    rows.append(dict(decision='winner',model_x=sc.models[leader] if status=='strict' else None,model_y=None,
                     orientation=1 if status=='strict' else None,is_top5_adjacent=False,is_winner_challenger=False,
                     baseline_gap=float(aud.f.theta[aud.rank[0]]-aud.f.theta[aud.rank[1]])))
    return ix,rows,leader,status


def classify(aud,s,f,ix,rows,leader,status):
    gaps=f.theta[ix[:,0]]-f.theta[ix[:,1]]
    raw=np.sign(gaps).astype(np.int8)
    near=np.flatnonzero(abs(gaps) <= aud.b.fit_error(f))
    for k in near:
        sign=aud.b.sign(s,f,*ix[k]); raw[k] = -9 if sign is None else sign
    events=np.full((len(rows),2),-1,dtype=np.int8) # strict, loss of uniqueness / pair strict order
    for q,r in enumerate(rows[:-1]):
        if r['orientation'] not in (-1,1):
            continue  # no baseline strict order to reverse
        a=raw[q]
        if a != -9:
            events[q] = (a*r['orientation']<0,a*r['orientation']<=0)
    if status=='strict':
        pick=[events[q] for q,r in enumerate(rows[:-1]) if r['is_winner_challenger']]
        assert len(pick)==len(aud.sc.models)-1
        for j in range(2):
            a=[p[j] for p in pick]
            events[-1,j]=1 if 1 in a else (-1 if -1 in a else 0)
    return events


def add_mc_intervals(frame):
    """Use the same equal-tail envelope at every nonzero budget, including at zero events.

    Keep the distinct one-sided procedure as its own column; don't choose the
    confidence procedure using the observed event count.
    """
    frame = frame.drop(columns=['ci_lo','ci_hi','ci_upper_only_95','ci_type'],errors='ignore').copy()
    evaluated = frame.status == 'evaluated'
    fixed = evaluated & (frame.k == 0)
    random = evaluated & (frame.k > 0)
    d = frame.loc[random,'events'].to_numpy(int)
    a = frame.loc[random,'ambiguous'].to_numpy(int)
    n = frame.loc[random,'trials'].to_numpy(int)
    m = d + a
    if not (np.all((n>0)&(d>=0)&(a>=0)&(m<=n)) and
            (frame.loc[fixed,['events','ambiguous']]==0).all().all()):
        raise ValueError('Invalid Monte Carlo counts')
    frame['ci_lo'] = np.nan
    frame['ci_hi'] = np.nan
    frame['ci_upper_only_95'] = np.nan
    frame['ci_type'] = pd.Series(None,index=frame.index,dtype='object')
    frame.loc[fixed,['ci_lo','ci_hi','ci_upper_only_95']] = 0.
    frame.loc[fixed,'ci_type'] = 'deterministic_baseline'
    # Mask the endpoints for invalid Beta shape zero (the limits are defined there).
    lo=np.zeros(len(d)); hi=np.ones(len(d)); upper=np.ones(len(d))
    interior_lo=d>0; interior_hi=m<n
    lo[interior_lo]=beta.ppf(.025,d[interior_lo],n[interior_lo]-d[interior_lo]+1)
    hi[interior_hi]=beta.ppf(.975,m[interior_hi]+1,n[interior_hi]-m[interior_hi])
    upper[interior_hi]=beta.ppf(.95,m[interior_hi]+1,n[interior_hi]-m[interior_hi])
    frame.loc[random,'ci_lo'] = lo
    frame.loc[random,'ci_hi'] = hi
    frame.loc[random,'ci_upper_only_95'] = upper
    frame.loc[random,'ci_type'] = np.where(a>0,'clopper_pearson_unknown_envelope','clopper_pearson')
    return frame


def refresh_mc_intervals(root):
    """Recompute interval columns from persisted counts, without resimulating."""
    dirs = [p.parent for p in sorted(root.glob('*/mc_summary.parquet'))]
    if not dirs:
        raise ValueError(f'No Monte Carlo summaries under {root}')
    for path in dirs:
        summary = path/'mc_summary.parquet'
        add_mc_intervals(pd.read_parquet(summary)).to_parquet(summary,index=False,compression='zstd')
        meta = path/'run.json'
        data = json.loads(meta.read_text())
        data['mc_intervals'] = MC_INTERVAL_PROCEDURE
        meta.write_text(json.dumps(data,indent=2)+'\n')
        print(f'{path.name}: updated interval columns without changing draws/counts',flush=True)


def alt_uniform(rng,old):
    r=rng.integers(0,2,len(old),dtype=np.int8)
    return r+(r>=old)


def refit_replacements(aud,sel,new):
    sc=aud.sc
    delta=(new-sc.y[sel])*.5
    s=aud.s+(np.bincount(sc.i[sel],delta,minlength=aud.b.m)-np.bincount(sc.j[sel],delta,minlength=aud.b.m))
    f=aud.b.fit(s,initial=aud.f.theta)
    return s,f


def monte_carlo(sc, idx, out, replacement=None):
    aud=Auditor(sc)
    ix,rows,leader,lead_status=targets(aud,full=sc.name!='arena')
    if replacement is not None:
        elig=np.flatnonzero(replacement!=sc.y)
    else:
        elig=np.arange(len(sc))
    laws=['A_uniform_all'] if replacement is None else ['A_uniform_all','B_uniform_discordant','C_recorded_discordant']
    agg=[]
    ledger=[]
    for k,p in grid(len(sc)).items():
        count=1 if k==0 else N_TRIALS
        available = [law for law in laws if law=='A_uniform_all' or k<=len(elig)]
        cube={law:np.empty((count,len(rows),2),dtype=np.int8) for law in available}
        rng_a=np.random.default_rng(np.random.SeedSequence([MC_SEED,idx,k,0]))
        rng_d=np.random.default_rng(np.random.SeedSequence([MC_SEED,idx,k,1]))
        for t in range(count):
            if k==0:
                res=classify(aud,aud.s,aud.f,ix,rows,leader,lead_status)
                for law in available:
                    cube[law][t]=res
                continue
            pa=rng_a.choice(len(sc),size=k,replace=False)
            sa,fa=refit_replacements(aud,pa,alt_uniform(rng_a,sc.y[pa]))
            cube['A_uniform_all'][t]=classify(aud,sa,fa,ix,rows,leader,lead_status)
            if 'B_uniform_discordant' in available:
                picks=rng_d.choice(elig,size=k,replace=False)
                old=sc.y[picks]
                for law,new in (('B_uniform_discordant',alt_uniform(rng_d,old)),('C_recorded_discordant',replacement[picks])):
                    s,f=refit_replacements(aud,picks,new)
                    cube[law][t]=classify(aud,s,f,ix,rows,leader,lead_status)
        shared=dict(schedule=sc.name,n=len(sc),k=k,achieved_fraction=k/len(sc),nominal_p_units='|'.join(map(str,p)),
                    baseline_winner_status=lead_status,seed=MC_SEED,dataset_seed_index=idx)
        for law in laws:
            n_eligible=len(sc) if law=='A_uniform_all' else len(elig)
            for q,row in enumerate(rows):
                desc=dict(shared,law=law,eligible_rows=n_eligible,decision_id=q,**row)
                if law not in available or row['orientation'] not in (-1,1):
                    agg.append(dict(desc,event=None,trials=0,status='ineligible_budget' if law not in available else 'no_baseline_strict_order'))
                    continue
                arr=cube[law][:,q]
                for t in range(count):
                    ledger.append((k,law,t,q,int(arr[t,0]),int(arr[t,1])))
                for j,event in enumerate(('strict_overtake','loss_of_strict_order')):
                    known=int(np.sum(arr[:,j]==1)); unknown=int(np.sum(arr[:,j]==-1))
                    agg.append(dict(desc,event=event,trials=count,events=known,ambiguous=unknown,
                                    fraction=known/count if unknown==0 else None,
                                    bound_point_lo=known/count,bound_point_hi=(known+unknown)/count,
                                    status='evaluated'))
        print(f'{sc.name} Monte Carlo k={k} completed',flush=True)
    df=add_mc_intervals(pd.DataFrame(agg))
    df.to_parquet(out/'mc_summary.parquet',index=False,compression='zstd')
    pd.DataFrame(ledger, columns=['k','law','trial','decision_id','strict_event','nonstrict_event']).to_parquet(
        out/'mc_trials.parquet',index=False,compression='zstd')
    b=pd.DataFrame(rows); b['decision_id']=np.arange(len(rows)); b.to_parquet(out/'mc_targets.parquet',index=False,compression='zstd')


def bootstrap_arena(sc,out):
    aud=Auditor(sc)
    ix,rows,leader,status=targets(aud,full=False)
    base=aud.b
    raw=base.inverse*3+sc.y
    counts=np.bincount(raw,minlength=3*len(base.n))
    probs=counts[counts>0]/len(sc)
    ed,labels=np.divmod(np.flatnonzero(counts),3)
    rng=np.random.default_rng(np.random.SeedSequence([BOOT_SEED,0]))
    score=[]; gaps=[]
    for r in range(N_BOOT):
        # Each row draw is i.i.d.; aggregate draws by sufficient (dyad,label) buckets.
        draw=rng.multinomial(len(sc),probs)
        b=BT(base.m,base.i[ed],base.j[ed],weights=draw)
        f=b.fit(b.outcome(labels),initial=aud.f.theta)
        gaps.append(f.theta[ix[:,0]]-f.theta[ix[:,1]])
        score.append(f.theta)
    write_boot(out, [('arena',gaps)],rows, [x['baseline_gap'] for x in rows[:-1]],n=len(sc),units=len(sc),scheme='iid_row_multinomial')
    pd.DataFrame(np.asarray(score),columns=sc.models).rename_axis('replicate').reset_index().to_parquet(out/'bootstrap_arena_scores.parquet',index=False,compression='zstd')


def bootstrap_mt(h,g,out):
    ah,ag=Auditor(h),Auditor(g)
    ix,rows,_,_=targets(ah,full=True)
    questions,qinv=np.unique(h.question,return_inverse=True)
    Q,E=len(questions),len(ah.b.n)
    cluster_edge=qinv*E+ah.b.inverse
    count=np.bincount(cluster_edge,minlength=Q*E).reshape(Q,E)
    hs=np.bincount(cluster_edge,h.y*.5,minlength=Q*E).reshape(Q,E)
    gs=np.bincount(cluster_edge,g.y*.5,minlength=Q*E).reshape(Q,E)
    rng=np.random.default_rng(np.random.SeedSequence([BOOT_SEED,1]))
    mult=rng.multinomial(Q,np.full(Q,1/Q),size=N_BOOT)
    hg,gg,n_draw=[],[],[]
    for w in mult:
        n=w@count
        b=BT(ah.b.m,ah.b.i,ah.b.j,weights=n)
        f1=b.fit(b.divergence(w@hs),initial=ah.f.theta)
        f2=b.fit(b.divergence(w@gs),initial=ag.f.theta)
        hg.append(f1.theta[ix[:,0]]-f1.theta[ix[:,1]])
        gg.append(f2.theta[ix[:,0]]-f2.theta[ix[:,1]])
        n_draw.append(int(n.sum()))
    hd=ah.f.theta[ix[:,0]]-ah.f.theta[ix[:,1]]
    gd=ag.f.theta[ix[:,0]]-ag.f.theta[ix[:,1]]
    write_boot(out,[('common_human',hg),('common_gpt',gg),('common_human_minus_gpt',np.asarray(hg)-np.asarray(gg))],
               rows,[hd,gd,hd-gd],n=len(h),units=Q,scheme='paired_question_cluster',n_draw=n_draw)
    pd.DataFrame(mult,columns=[f'question_{q}' for q in questions]).rename_axis('replicate').reset_index().to_parquet(
        out/'bootstrap_mt_clusters.parquet',index=False,compression='zstd')


def write_boot(out, blocks,rows,base,n,units,scheme,n_draw=None):
    s=[]; l=[]
    for j,(stream,val) in enumerate(blocks):
        val=np.asarray(val)
        lo,hi=np.quantile(val,[.025,.975],axis=0,method='linear')
        for q,r in enumerate(rows[:-1]):
            raw=base[q] if len(blocks)==1 else float(base[j][q])
            key=dict(stream=stream,model_x=r['model_x'],model_y=r['model_y'])
            s.append(dict(key,baseline_gap=raw,draws=len(val),n=n,n_resampling_units=units,seed=BOOT_SEED,
                          uncertainty=scheme,ci_lo=lo[q],ci_hi=hi[q],ci_method='pointwise_percentile_linear'))
            for i in range(len(val)):
                l.append((stream,r['model_x'],r['model_y'],i,val[i,q],n if n_draw is None else n_draw[i]))
    pd.DataFrame(s).to_parquet(out/'bootstrap_summary.parquet',index=False,compression='zstd')
    pd.DataFrame(l,columns=['stream','model_x','model_y','replicate','gap','n_rows']).to_parquet(
        out/'bootstrap_gaps.parquet',index=False,compression='zstd')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',default='data'); p.add_argument('--out',type=Path)
    parts=['arena','mt_human','mt_gpt','common_human','common_gpt','bootstrap_arena','bootstrap_mt']
    p.add_argument('--part',choices=parts)
    p.add_argument('--refresh-mc-intervals',type=Path,metavar='UNCERTAINTY_DIR',
                   help='recompute only the confidence columns from stored counts')
    a=p.parse_args()
    if a.refresh_mc_intervals is not None:
        if a.part is not None or a.out is not None:
            p.error('--refresh-mc-intervals cannot be combined with --part/--out')
        refresh_mc_intervals(a.refresh_mc_intervals)
        return
    if a.part is None or a.out is None:
        p.error('--part and --out are required to run the uncertainty analysis')
    t=time.monotonic(); a.out.mkdir(parents=True,exist_ok=True)
    native,mt,_=load(a.data)
    h,g=mt.streams()
    if a.part=='bootstrap_arena':
        bootstrap_arena(native['arena'],a.out)
    elif a.part=='bootstrap_mt':
        bootstrap_mt(h,g,a.out)
    else:
        schedules=dict(native,common_human=h,common_gpt=g)
        monte_carlo(schedules[a.part],parts.index(a.part),a.out,g.y if a.part=='common_human' else None)
    dt=time.monotonic()-t
    run=dict(part=a.part,elapsed_seconds=dt,n_mc=N_TRIALS,mc_seed=MC_SEED,
             n_boot=N_BOOT,boot_seed=BOOT_SEED,primary_human_draw=0)
    if not a.part.startswith('bootstrap_'):
        run['mc_intervals'] = MC_INTERVAL_PROCEDURE
    (a.out/'run.json').write_text(json.dumps(run,indent=2)+'\n')
    print(f'{a.part} uncertainty completed in {dt:.1f} s',flush=True)


if __name__=='__main__':
    main()
