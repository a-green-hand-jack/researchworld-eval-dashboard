"""Validate and reduce complete frozen shards into portable results and inference."""
import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from . import audit, design as dsg, diagnostics as diag, inference as inf, metrics, run

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from scipy.stats import beta, betabinom, binom


EST_FIELDS = ('phase','dataset','cell','family','endpoint','method','reference','point','lower','upper','level',
              'n_expected','n_used','n_incomplete','sd','half_width','scope','interval','status','reason',
              'numerator','denominator','boot_lower','boot_upper','boot_draws','boot_half_diff')
COUNT_FIELDS=('phase','dataset','cell','block','method','endpoint','point','numerator','denominator')
CUT_FIELDS=('phase','dataset','cell','block','method','key','n','rank','q','q_num','q_den','overflow','ties',
            'at_max','saturates','from_method')
PAIR_CONTEXT = (('HX-S','HX-P'),('HX-S','HX-F'),('HX-F','HX-P'),('HX-X','HX-P'),
                ('H-S','H-P'),('MX-P','HX-P'),('HX-B','HX-P'))
COUNT_SCHEMA=pa.schema([(k,pa.float64() if k=='point' else pa.int64() if k in ('numerator','denominator') else pa.string())
                        for k in COUNT_FIELDS])
CUT_SCHEMA=pa.schema([(k,pa.float64() if k=='q' else pa.int64() if k in ('n','rank','q_num','q_den','ties') else
                       pa.bool_() if k in ('overflow','at_max','saturates') else pa.string()) for k in CUT_FIELDS])
CHOICE_FIELDS=('cell','method','reference','floor_method','floor_reference','coverage_equivalence','comparable_reliability','decision')
THEORY_FIELDS=('phase','cell','method','endpoint','check','n_blocks','n_finite','observed','predicted','lower','upper',
               'scale','observed_count','predicted_count','predictive_count_lower','predictive_count_upper',
               'predictive_level','tail_below_inclusive','tail_above_inclusive','equal_tail_p')


def nan_none(v):
    return float(v) if np.isfinite(v) else None


def sum_den(ms):
    if any(x[1] is None for x in ms):
        return (None,None)
    return sum(x[1] for x in ms),sum(x[2] for x in ms)


def est(meta, family, endpoint, method, reference, values, alpha=.05,
        numerator=None,denominator=None, *, exact=None, boot=None):
    real=meta['dataset']!='synthetic'
    values=np.asarray(values,float)
    vals=inf.ci(values,alpha,bound_zero=(endpoint.startswith('V_') and reference is not None),blocks=not real,exact=exact)
    if not reference and vals['interval']=='paired-block-t':
        vals['interval']='block-t'
    if not reference and vals['interval']=='paired-image-t-approx':
        vals['interval']='image-t-approx'
    ident={key:meta[key] for key in ('phase','dataset','cell')}
    scope=('fixed-CIFAR10H-image-panel-conditional-t-approximation' if real else 'independent-redrawn-synthetic-blocks')
    return dict(ident,family=family,endpoint=endpoint,method=method,reference=reference,scope=scope,
                numerator=numerator,denominator=denominator,
                boot_lower=boot[0] if boot else None,boot_upper=boot[1] if boot else None,
                boot_draws=boot[2] if boot else None,boot_half_diff=boot[3] if boot else None,**vals)


def registered_estimates(meta,recs):
    regs=inf.registered(meta['cell'])
    all_stats=[]
    for alpha in dict.fromkeys(row[4] for row in regs):
        rg=[row for row in regs if row[4]==alpha]
        values=np.array([inf.series(recs,e,m,r) for f,e,m,r,_,g in rg]).T
        good=[k for k,v in enumerate(values.T) if np.isfinite(v).all() and not np.all(v == v[0])]
        boots={}
        if good:
            # Identical resampling IDs for every registered contrast in a cell.
            # Two independent 24k streams for endpoint stability, never selection.
            rng1=dsg.rng('confirm',meta['cell'],0,'analysis/paired-bootstrap/1')
            rng2=dsg.rng('confirm',meta['cell'],0,'analysis/paired-bootstrap/2')
            boot1=inf.percentile(values[:,good],alpha,rng1,n_draw=24000)
            boot2=inf.percentile(values[:,good],alpha,rng2,n_draw=24000)
            # First stream is the sensitivity interval; second is only a stability diagnostic.
            for i,k in enumerate(good):
                boots[k]=(*boot1[i],24000,float(np.max(np.abs(boot1[i]-boot2[i]))))
        for k,(f,e,m,r,_,_) in enumerate(rg):
            counts=(None,None) if r else sum_den([x[m][e] for x in recs])
            all_stats.append(est(meta,f,e,m,r,values[:,k],alpha,*counts,boot=boots.get(k)))
    return all_stats


def describe(meta, recs, images):
    real=meta['dataset']!='synthetic'; cell=meta['cell']; methods=meta['methods']
    coverage=lambda e:e.startswith('C_')
    size=lambda e:e.startswith('V_')
    rows=[]
    for m in methods:
        for e in recs[0][m]:
            values=images[m][e] if real else inf.series(recs,e,m)
            counts=sum_den([x[m][e] for x in recs]); ident=None
            family='C-REAL' if real else 'descriptive'
            if e.startswith(('D_','C_mix','C_direct','C_within')):
                family='C-TRANSPORT'
            if e in ('D_mix_C_I','D_mix_C_B','D_within_C_I'):
                ident=0.
            if e=='D_mix_affine_residual':
                # Measured floating arithmetic residual, not a statistical test.
                r=est(meta,family,e,m,None,values,numerator=None,denominator=None)
                r.update(point=float(np.max(np.abs(values))),lower=None,upper=None,interval='not-applicable',
                         level=None,status='ok',reason='maximum-absolute-arithmetic-error',half_width=None)
                rows.append(r)
                continue
            rows.append(est(meta,family,e,m,None,values,numerator=counts[0],denominator=counts[1],exact=ident))
    for a,b in PAIR_CONTEXT + (('HX-F2','HX-F'),):
        if not ({a,b}<=set(methods)):
            continue
        if a=='HX-F2':
            chosen=inf.CHOICE_ENDPOINTS; family='C-SHRINK'
        else:
            chosen=tuple(e for e in recs[0][a] if ((coverage(e) or size(e)) and
                         not e.startswith(('C_mix','C_direct','C_within'))))
            family='C-REAL' if real else 'descriptive'
        for e in chosen:
            values=images[a][e]-images[b][e] if real else inf.series(recs,e,a,b)
            exact=0. if ((a=='HX-B' and b=='HX-P' or not real and meta['pi']==0 and a=='HX-S' and b=='HX-P')
                          and e in ('V_I','V_k'+str(meta['d']),'C_I','C_k'+str(meta['d']),'C_I_h0','C_I_h1')) else None
            rows.append(est(meta,family,e,a,b,values,exact=exact))
    if not real:
        rows += registered_estimates(meta,recs)
    return rows


def decompose(meta, recs, cuts, bank_status):
    cell=meta['cell']; phase=meta['phase']; size=meta['d']; real=meta['dataset']!='synthetic'
    output=[]; saturation=[]; overlap=[]
    for method in meta['methods']:
        c=[d[method] for d in cuts]
        if method in ('HX-S','H-S','HX-B') and not real:
            partition='boundary_overflow'
            states=['overflow' if r[1]['overflow'] else 'finite' for r in c]; allowed=('finite','overflow')
        elif len(c[0])==1:
            partition='pooled_cutoff'
            states=['overflow' if r[0]['overflow'] else ('finite-saturated-q1' if r[0]['saturates'] else 'finite') for r in c]
            allowed=('finite','finite-saturated-q1','overflow') if method in ('HX-F','HX-F2') else ('finite','overflow')
        else:
            partition='any_group_overflow'
            states=['overflow' if any(v['overflow'] for v in r) else 'finite' for r in c]; allowed=('finite','overflow')
        use={'C_I','C_B','C_all','C_g1','C_g23','C_g4plus','V_I','V_B'}|{f'V_k{k}' for k in range(1,size+1)}
        for e in recs[0][method]:
            if e not in use:
                continue
            v=inf.series(recs,e,method)
            for state in allowed:
                sel=np.asarray(states)==state; x=v[sel]; usable=int(np.isfinite(x).sum()); n=int(sel.sum())
                if usable < n:
                    conditional_mean=None; contribution=None
                else:
                    conditional_mean=float(x.mean()) if n else None
                    contribution=float(x.sum()/len(v))
                output.append(dict(phase=phase,cell=cell,method=method,endpoint=e,partition=partition,
                                   state=state,n_blocks=n,n_total=len(v),n_defined=usable,share=n/len(v),
                                   conditional_mean=conditional_mean,contribution=contribution))
        pool_key = 'pool' if len(c[0])==1 else None
        for cutoff_index,first in enumerate(c[0]):
            rr=[r[cutoff_index] for r in c]; finite=[t for t in rr if not t['overflow']]
            total_tie_rows = sum(t['ties'] for t in finite)
            saturation.append(dict(phase=phase,cell=cell,method=method,key=str(first['key']),n_blocks=len(rr),
                overflow=sum(t['overflow'] for t in rr),finite=len(finite),finite_at_cal_max=sum(t['at_max'] for t in finite),
                finite_q1_exact_full=sum(t['saturates'] for t in finite),finite_multitie=sum(t['ties']>1 for t in finite),
                cutoff_ties_sum=total_tie_rows, mean_tie_fraction_finite=(np.mean([t['ties']/t['n'] for t in finite])
                                                                    if finite else None),
                min_cal_n=min(t['n'] for t in rr),max_cal_n=max(t['n'] for t in rr),mean_cal_n=np.mean([t['n'] for t in rr])))
        for e in ('V_I','V_B'):
            # Finite empirical all-probes-passing is not the same as exact set saturation.
            for state in allowed:
                sel=np.asarray(states)==state
                overlap.append(dict(phase=phase,cell=cell,method=method,endpoint=e,state=state,n_blocks=int(sel.sum()),
                                    all_pass=int(np.sum(np.asarray([v[(method,e)][0] for v in bank_status])[sel])),
                                    none_pass=int(np.sum(np.asarray([v[(method,e)][1] for v in bank_status])[sel]))))
    return output,saturation,overlap


def simple_interval(count,n,alpha=.05):
    return (float(beta.ppf(alpha/2,count,n-count+1)) if count else 0.,
            float(beta.ppf(1-alpha/2,count+1,n-count)) if count<n else 1.)


def theory(meta,recs,cuts):
    if meta['dataset']!='synthetic':
        return []
    n=meta['n']; phase=meta['phase']; c=meta['cell']; pi=meta['pi']; rows=[]
    for m in ('HX-S','H-S'):
        for g,e,p in ((0,'C_I',1-pi),(1,'C_B',pi)):
            cr=[rr[m][g] for rr in cuts]; N=len(cr)
            observed=np.array([a['overflow'] for a in cr])
            hits=int(np.sum(observed))
            lo,hi=simple_interval(hits,N)
            pr=float(binom.cdf(8,n,p))
            rows.append(dict(phase=phase,cell=c,method=m,endpoint=e,check='overflow-rate',n_blocks=N,
                n_finite=N-hits,observed=hits/N,predicted=pr,lower=lo,upper=hi,scale='observed-probability'))
            if p == 0:
                continue
            # Continuous-score check only with finite ranks; the same scores
            # are used on the 1000 independent stratified test outcomes.
            finite=np.flatnonzero(~observed)
            if len(finite):
                mcount=np.asarray([cr[i]['n'] for i in finite]); rank=np.asarray([cr[i]['rank'] for i in finite])
                actual=np.array([recs[i][m][e][0] for i in finite]); M=dsg.N_TEST_GROUP
                predicted=rank/(mcount+1.)
                # Use integer outcome counts to implement coverage < .85.
                # Conditional on the observed count vector, at each finite
                # block the event has a known beta-binomial probability.
                n_covered=np.array([recs[i][m][e][1] for i in finite]);
                assert all(recs[i][m][e][2]==M for i in finite)
                count_limit=(85*M-1)//100
                risk=(n_covered <= count_limit)
                predict_risk=betabinom.cdf(count_limit,M,rank,mcount+1-rank)
                ctrl=dict(phase=phase,cell=c,method=m,endpoint=e,n_blocks=N,n_finite=len(finite))
                v=inf.ci(actual-predicted) if np.ptp(actual)>0 else dict(lower=None,upper=None)
                rows.append(dict(ctrl,check='finite-mean-coverage',observed=float(np.mean(actual)),
                                 predicted=float(np.mean(predicted)),lower=v['lower'],upper=v['upper'],
                                 scale='observed-minus-predicted'))
                rows.append(dict(ctrl,check='finite-fraction-below-.85',scale='conditional-predictive-fraction',
                                 **diag.conditional_event_counts(risk,predict_risk)))
    return rows


def blind_sensitivity(meta, recs):
    """Post-result only: robust uncertainty for the near-ceiling paired effect."""
    d=inf.series(recs,'V_B','HX-B','HX-P')
    # Same per-tail error as the registered 97.5% two-sided t interval,
    # but this is a separate one-sided sensitivity, not a new decision.
    alpha=.0125
    return dict(phase=meta['phase'],cell=meta['cell'],source_family='C-BLIND',endpoint='V_B',
                method='HX-B',reference='HX-P',independent_blocks=len(d),point=math.fsum(d)/len(d),
                block_min=float(d.min()),block_max=float(d.max()),blocks_at_least_99pp=int(np.count_nonzero(d>=.99)),
                lower=diag.bounded_mean_lower(d,alpha),level=1-alpha,side='one-sided-lower',
                method_id='bounded-block-Chernoff-KL',status='post-result-sensitivity-not-registered')


def collect(root, phase, pairs):
    recs = []; all_cut=[]; metricrows=[]; cutrows=[]; inv=Counter(); err=Counter(); bs=[]; scoreov=[]
    probe_qc=Counter(); raw_pair_rows=[]; meta_last = None
    for c,b,s in pairs:
        path=audit.full_paths(root,phase,(c,b,s))
        meta,arr=run.load(path); meta_last=meta
        result,images=metrics.metrics(meta,arr)
        ident={k:meta[k] for k in ('phase','dataset','cell','block')}
        recs.append(result); all_cut.append(meta['cutoffs'])
        for m,ev in result.items():
            metricrows.extend(dict(ident,method=m,endpoint=e,point=nan_none(x),numerator=n,denominator=d)
                              for e,(x,n,d) in ev.items())
        for m,rc in meta['cutoffs'].items():
            for val in rc:
                cutrows.append(dict(ident,method=m,**{k:str(val[k]) if k=='key' else val.get(k)
                                                       for k in CUT_FIELDS if k not in ident and k!='method'}))
        for k,n,e in metrics.invariants(meta,arr):
            inv[k]+=n; err[k]+=e
        sizes=metrics.native_sizes(metrics.probe_rates(meta,arr),meta['d'])
        bs.append({(m,z):(bool(np.all(sizes[z][j]==1)),bool(np.all(sizes[z][j]==0)))
                   for j,m in enumerate(meta['methods']) for z in ('V_I','V_B')})
        if 'overlap_diagnostics' in meta:
            scoreov += [v for v in meta['overlap_diagnostics'].values() if v[1]]
        if c in (dsg.BLIND,dsg.COVER,*dsg.CHOICE) and phase=='confirm':
            for a,b in dsg.PROBE_PAIRS:
                if a not in result or b not in result:
                    continue
                for k in range(1,meta['d']+1):
                    a1,b1=metrics.discordance(meta,arr,a,b,k)
                    probe_qc[(a,b,k,'a_only')]+=int(a1.sum()); probe_qc[(a,b,k,'b_only')]+=int(b1.sum())
                    probe_qc[(a,b,k,'n_trials')]+=int(meta['n_x']*dsg.probe_n(k,meta['d']))
        if meta['dataset']=='CIFAR10H':
            for observation, pic in enumerate(arr['test-real_id']):
                vals=arr['test-real_mask'][observation]
                for j,m in enumerate(meta['methods']):
                    raw_pair_rows.append(dict(cell=c,image_id=int(pic),method=m,
                        h=int(arr['test-real_h'][observation]),support=int(arr['test-real_s'][observation]),
                        covered=bool(dsg.bit(vals,m)),V_I=sizes['V_I'][j,observation],V_B=sizes['V_B'][j,observation]))
    return (meta_last,recs,metricrows,cutrows,all_cut,inv,err,bs,images,scoreov,probe_qc,raw_pair_rows)


def reduce(root,out,phase,lock,selected=None):
    identities=audit.reconcile(root,out,phase,lock,selected)
    distinct=list(dict.fromkeys(c for c,b,s in identities))
    choice_rows=[]; ests=[]; decomps=[]; sats=[]; bands=[]; theory_rows=[]; invariants=[]; point=[]; probe_counts=[]
    overdiag=[]; assert_end=[]; images=[]; splitrisk=[]; bounds=[]
    with pq.ParquetWriter(out/'block_metrics.parquet',COUNT_SCHEMA,compression='zstd') as bw, \
         pq.ParquetWriter(out/'cutoffs.parquet',CUT_SCHEMA,compression='zstd') as cw:
        for c in distinct:
            subset=[i for i in identities if i[0]==c]
            meta,recs,metrics_rows,cut_rows,cuts,inv,err,bank_status,img,od,pr,real_rows=collect(root,phase,subset)
            bw.write_table(pa.Table.from_pylist(metrics_rows,schema=COUNT_SCHEMA))
            cw.write_table(pa.Table.from_pylist(cut_rows,schema=CUT_SCHEMA))
            ci_rows=describe(meta,recs,img)
            ests.extend(ci_rows)
            if c in dsg.CHOICE:
                choice_rows.extend(inf.choice(c,ci_rows))
            decomp,sat,bank=decompose(meta,recs,cuts,bank_status)
            decomps+=decomp; sats+=sat; bands+=bank
            theory_rows+=theory(meta,recs,cuts)
            if c==dsg.BLIND and phase=='confirm':
                bounds.append(blind_sensitivity(meta,recs))
            invariants+=[dict(phase=phase,cell=c,check=k,n_checked=n,n_mismatched=err[k]) for k,n in inv.items()]
            if od:
                overdiag.append(dict(phase=phase,cell=c,arc_attempts=sum(v[1] for v in od),
                    corrected_endpoint=sum(v[0] for v in od),max_H_error=max(v[2] for v in od),min_coord=min(v[3] for v in od)))
            for a,b,k,tag in pr:
                if tag=='n_trials':
                    probe_counts.append(dict(phase=phase,cell=c,method=a,reference=b,k=k,denominator=pr[a,b,k,tag],
                                             a_only=pr[a,b,k,'a_only'],b_only=pr[a,b,k,'b_only']))
            for f,e,a,b,alpha,goal in inf.registered(c):
                r0=next(row for row in ci_rows if (row['family'],row['endpoint'],row['method'],row['reference'])==(f,e,a,b))
                if f in ('C-COVER','C-BLIND'):
                    margin=.05 if f=='C-COVER' else .10
                    assert_end.append(dict(cell=c,family=f,endpoint=e,method=a,reference=b,margin=margin,
                                           half_width_goal=goal,decision=inf.primary(r0,margin,not any(err.values())),
                                           width_goal_met=r0['half_width'] is not None and r0['half_width'] <= goal))
                if b is not None:
                    vals=[]
                    for (_,block,_),x in zip(subset,recs):
                        for m in (a,b):
                            vals.append(dict(stratum=c,block_id=f'{c}/{block}',method=m,status='ok',
                                             numerator=x[m][e][1],denominator=x[m][e][2]))
                    audit.write_csv(out/'endpoint_audit'/f'{c}_{a}_vs_{b}_{e}.csv',vals)
            if meta['dataset']=='CIFAR10H':
                images+=real_rows
                point.extend(dict(phase=phase,cell=c,model=model,**q) for model,q in meta['point_quality'].items())
                audit.write_json(out/'real_context'/f'{c}.json',meta)
            if meta['dataset']=='synthetic' and any(len(r0['HX-S'])==2 for r0 in cuts):
                for m in meta['methods']:
                    for g,e in enumerate(('C_I','C_B')):
                        xs=inf.series(recs,e,m)
                        if not np.isfinite(xs).all():
                            continue
                        stats=np.quantile(xs,[.1,.5,.9]); low=int(np.count_nonzero(xs<.85)); low0,high0=simple_interval(low,len(xs))
                        splitrisk.append(dict(phase=phase,cell=c,method=m,endpoint=e,n_blocks=len(xs),
                            q10=stats[0],median=stats[1],q90=stats[2],below_85=low,frac_below_85=low/len(xs),
                            lower=low0,upper=high0))
            print(f'reduced {phase} {c} {len(recs)} shards',flush=True)
    strs=[(r['phase'],r['dataset'],r['cell'],r['family'],r['endpoint'],r['method'],r['reference']) for r in ests]
    assert len(strs)==len(set(strs))
    if selected is None:
        assert sum(r['family']=='C-CHOICE' for r in ests)==22
    if selected is None or choice_rows:
        audit.write_csv(out/'choices.csv',choice_rows,CHOICE_FIELDS)
    if assert_end:
        audit.write_csv(out/'primary_decisions.csv',assert_end)
    audit.write_csv(out/'estimates.csv',ests,EST_FIELDS)
    audit.write_csv(out/'decomposition.csv',decomps)
    audit.write_csv(out/'cutoff_summary.csv',sats)
    audit.write_csv(out/'bank_saturation.csv',bands)
    if theory_rows:
        audit.write_csv(out/'theory_checks.csv',theory_rows,THEORY_FIELDS)
    for n,rows in [('invariants',invariants),('overlap_numeric',overdiag),('post_result_sensitivity',bounds),
                   ('probe_discordance',probe_counts),('real_point_quality',point),('split_risk',splitrisk)]:
        if rows:
            audit.write_csv(out/f'{n}.csv',rows)
    if images:
        pq.write_table(pa.Table.from_pylist(images),out/'real_images.parquet',compression='zstd')
    act={f:{'sha256':hashlib.sha256((out/f).read_bytes()).hexdigest(),'bytes':(out/f).stat().st_size}
         for f in ('estimates.csv','block_metrics.parquet','cutoffs.parquet','inventory.csv',
                   'theory_checks.csv','post_result_sensitivity.csv') if (out/f).is_file()}
    audit.write_json(out/'reduction.json',dict(phase=phase,producer=run.code_fingerprint(),
        lock_fingerprint=hashlib.sha256(run.canonical_json(lock).encode()).hexdigest(),selected_panels=distinct,
        stable_files=act,shards=len(identities),estimate_rows=len(ests),incomplete_shards=0,
        resampling='Registration-only paired-block percentile sensitivity: 24,000 common block index draws per cell; 24,000 independent verification draws.'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runs',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--lock',type=Path,required=True)
    p.add_argument('--cell',action='append')
    a=p.parse_args()
    reduce(a.runs,a.out,'confirm',json.loads(a.lock.read_text()),a.cell)


if __name__=='__main__':
    main()
