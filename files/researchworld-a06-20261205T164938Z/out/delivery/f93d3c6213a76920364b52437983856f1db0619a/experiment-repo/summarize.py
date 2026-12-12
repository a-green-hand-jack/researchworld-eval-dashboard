#!/usr/bin/env python3
"""Primary reductions; fractions are in [0,1] units, intervals are Monte Carlo 95%."""
import argparse
from itertools import combinations
import json
from pathlib import Path
import resource
import time

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import beta, norm

from audit import METHODS, THRESHOLD_DENOMS, classify_counts, count_above, count_covered
from replay import K_LOW, K_MAIN, N_MAIN

Z = norm.ppf(.975)


def normal_result(x):
    x = np.asarray(x,dtype=float)
    x = x[np.isfinite(x)]
    n = len(x)
    value = np.mean(x) if n else np.nan
    se = np.std(x,ddof=1)/np.sqrt(n) if n>1 else np.nan
    return dict(value=value,mc_se=se,mc_lo=value-Z*se,mc_hi=value+Z*se,units_n=n)


def wilson(k,n,alpha=.05):
    if not n:
        return np.nan,np.nan
    p = k/n
    z = norm.ppf(1-alpha/2)
    denom = 1+z*z/n
    middle = (p+z*z/(2*n))/denom
    h = z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/denom
    return max(0.,middle-h),min(1.,middle+h)


def rate(x,eligible=None):
    x = np.asarray(x,dtype=bool)
    if eligible is not None:
        x = x[eligible]
    k,n = int(x.sum()),len(x)
    value = k/n if n else np.nan
    l,h = wilson(k,n)
    return dict(value=value,mc_se=np.sqrt(value*(1-value)/n) if n else np.nan,
                mc_lo=l,mc_hi=h,units_n=n,count=k)


def exact_binomial(k,n,alpha):
    """Two-sided Clopper–Pearson interval for an eligible MC event tally."""
    if not n:
        return np.nan,np.nan
    lo = 0. if k==0 else float(beta.ppf(alpha/2,k,n-k+1))
    hi = 1. if k==n else float(beta.isf(alpha/2,k+1,n-k))
    return lo,hi


def paired_difference(a,b,*,binary=False):
    a,b = np.asarray(a,dtype=float),np.asarray(b,dtype=float)
    keep = np.isfinite(a)&np.isfinite(b)
    d = a[keep]-b[keep]
    out = normal_result(d)
    out['mc_interval']='normal_paired'
    if binary and len(d):
        neg,pos = int((d<0).sum()),int((d>0).sum())
        if min(neg,pos)<5:
            # A paired difference is P(+1) - P(-1). Joint 95% exact marginal
            # bounds give nondegenerate differences even if both counts are 0.
            lplus,hplus = exact_binomial(pos,len(d),.025)
            lminus,hminus = exact_binomial(neg,len(d),.025)
            out.update(mc_lo=lplus-hminus,mc_hi=hplus-lminus,mc_interval='bonferroni_exact_discordance')
        out.update(discordant_plus=pos,discordant_minus=neg)
    return out


def rmse_result(x):
    x = np.asarray(x,dtype=float)
    x = x[np.isfinite(x)]
    v = np.mean(x**2) if len(x) else np.nan
    r = np.sqrt(v)
    if r>0 and len(x)>1:
        se = np.std(x*x-v,ddof=1)/(2*r*np.sqrt(len(x)))
    else:
        se = np.nan
    return dict(value=r,mc_se=se,mc_lo=max(0.,r-Z*se) if np.isfinite(se) else np.nan,
                mc_hi=r+Z*se,units_n=len(x))


def paired_rmse(a,b):
    a,b=np.asarray(a,dtype=float),np.asarray(b,dtype=float)
    keep=np.isfinite(a)&np.isfinite(b)
    a,b=a[keep],b[keep]
    A,B=rmse_result(a)['value'],rmse_result(b)['value']
    v=A-B
    if len(a)>1 and A>0 and B>0:
        se=np.std((a*a-A*A)/(2*A)-(b*b-B*B)/(2*B),ddof=1)/np.sqrt(len(a))
    else:
        se=np.nan
    return dict(value=v,mc_se=se,mc_lo=v-Z*se,mc_hi=v+Z*se,units_n=len(a))


def as_search(df):
    df=df.copy()
    M=df.N-df.n
    df['reuse']=df.W_T/df.n
    df['fresh']=df.W_V/M
    df['optimism']=df.reuse-df.fresh
    df['incumbent_reuse']=df.B_T/df.n
    df['incumbent_fresh']=df.B_V/M
    df['incumbent_drift']=df.incumbent_reuse-df.incumbent_fresh
    df['reuse_gain']=df.reuse-df.incumbent_reuse
    df['fresh_gain']=df.fresh-df.incumbent_fresh
    df['gain_optimism']=df.reuse_gain-df.fresh_gain
    df['regret']=(df.best_V-df.W_V)/M
    df['switch']=df.swap_switches/df.swap_n
    df['leverage']=df.swap_twice_sum/(2*df.swap_n)
    df['swap_residual']=df.optimism-df.leverage
    if not np.allclose(df.gain_optimism,df.optimism-df.incumbent_drift,atol=1e-14,rtol=0):
        raise AssertionError('gain optimism identity')
    return df


def level_summary(df,simulated):
    metrics=['reuse','fresh','optimism','incumbent_reuse','incumbent_fresh','incumbent_drift','reuse_gain','fresh_gain','gain_optimism','regret','switch','leverage','swap_residual']
    out=[]
    for (scenario,N,n,K),a in df.groupby(['scenario','N','n','K'],sort=False):
        key=dict(scenario=scenario,N=N,n=n,K=K,trials=len(a),panels=a.panel_id.nunique(),mc_unit='panel' if simulated else 'trial')
        g=a.groupby('panel_id') if simulated else None
        sample=g[metrics].mean() if simulated else a[metrics]
        for x in metrics:
            out.append(dict(**key,metric=x,**normal_result(sample[x])))
        d,e=(g[['leverage','switch']].mean().to_numpy().T if simulated else (a.leverage.to_numpy(),a.switch.to_numpy()))
        if a.swap_switches.sum():
            v=d.mean()/e.mean()
            ci=normal_result(v+(d-v*e)/e.mean())
        else:
            ci=dict(value=np.nan,mc_se=np.nan,mc_lo=np.nan,mc_hi=np.nan,units_n=len(d))
        out.append(dict(**key,metric='leverage_given_switch',**ci,swaps=a.swap_n.sum(),switches=a.swap_switches.sum()))
        if K>1:
            for gap,col in ((0,a.gap_T==0),(1,a.gap_T==1),(2,a.gap_T==2),(3,a.gap_T>2)):
                row=a.assign(event=col)
                sample=row.groupby('panel_id').event.mean() if simulated else row.event
                ci=normal_result(sample) if simulated else rate(sample)
                out.append(dict(**key,metric='top_two_gap_ge3' if gap==3 else f'top_two_gap_{gap}',**ci))
    return pd.DataFrame(out)


def join_search(a,b):
    """Paired join; catch duplicates and dropped pairs before reporting."""
    merge = ['panel_id','trial_id','N','n']
    paired = a.merge(b,on=merge,suffixes=('_low','_high'),validate='one_to_one')
    if not len(paired)==len(a)==len(b):
        raise ValueError('unpaired search samples')
    if not np.array_equal(paired.B_T_low,paired.B_T_high):
        raise ValueError('incumbent T mismatch')
    return paired


def search_contrasts(df):
    summary,transfer = [],[]
    real = df[df.scenario=='real']
    for n,a in real.groupby('n'):
        for Klo,Khi in combinations(sorted(a.K.unique()),2):
            q=join_search(a[a.K==Klo],a[a.K==Khi])
            M = q.N-q.n
            dT,dV = (q.W_T_high-q.W_T_low).to_numpy(),(q.W_V_high-q.W_V_low).to_numpy()
            dr,dtheta=dT/n,dV/M.to_numpy()
            dg = q.optimism_high-q.optimism_low
            if np.any(dT<0) or not np.allclose(dr,dtheta+dg,atol=1e-14,rtol=0):
                raise AssertionError('nested search decomposition broken')
            n_trials=len(q)
            key=dict(N=int(q.N.iloc[0]),n=n,K_low=Klo,K_high=Khi,n_trials=n_trials,primary=n==N_MAIN and Klo==K_LOW and Khi==K_MAIN)
            for metric,value in (('delta_reuse',dr),('delta_fresh',dtheta),('delta_optimism',dg)):
                summary.append(dict(**key,metric=metric,**normal_result(value),q05=np.quantile(value,.05),median=np.quantile(value,.5),q95=np.quantile(value,.95)))
            summary.append(dict(**key,metric='winner_changed',**rate(q.winner_low!=q.winner_high)))
            for threshold in THRESHOLD_DENOMS:
                claim = count_above(dT,n,threshold)
                truth = count_above(dV,M.to_numpy(),threshold)
                for contrast, truthset,y in (
                    ('reuse_lift_gt_tau',None,claim),('fresh_lift_gt_tau',None,truth),
                    ('nontransfer_joint',None,claim&~truth),('nontransfer_given_reuse_lift',claim,~truth),
                    ('fresh_lift_negative',None,dV<0),('fresh_lift_zero',None,dV==0),
                    ('fresh_lift_negative_given_reuse_lift',claim,dV<0),
                ):
                    transfer.append(dict(**key,tau=threshold/100,metric=contrast,**rate(y,truthset)))
    return pd.DataFrame(summary),pd.DataFrame(transfer)


def truth_metrics(which, pred, truth, key):
    n_improved=int(truth.sum())
    base=dict(**key,n_trials=len(truth),n_truth_improved=n_improved,n_truth_nonimproved=len(truth)-n_improved)
    for cls,use in [('all',np.ones(len(truth),dtype=bool)),('improved',truth),('not_improved',~truth)]:
        for outcome,y in which(pred):
            yield dict(**base,truth_class=cls,outcome=outcome,**rate(y,use))
    yield dict(**base,truth_class='among_promoted',outcome='not_improved',**rate(~truth,pred==1))


def points(df):
    rows=[]
    for (N,n,K),q in df[df.scenario=='real'].groupby(['N','n','K']):
        M=N-n
        for t in THRESHOLD_DENOMS:
            truth = count_above((q.W_V-q.B_V).to_numpy(),M,t)
            no_cache = count_above((q.W_T-q.B_T).to_numpy(),n,t)
            cached = count_above((M*q.W_T-n*q.B_V).to_numpy(),n*M,t)
            for method,v in [('both_on_t',no_cache),('reuse_cached',cached)]:
                outcomes = lambda p:[('promote',p),('not_promote',~p)]
                key=dict(N=N,n=n,K=K,tau=t/100,method=method)
                rows.extend(truth_metrics(outcomes,v,truth,key))
                for metric,y in [('false_promote',v&~truth),('missed_promote',~v&truth),('disagree',v!=truth)]:
                    rows.append(dict(**key,n_trials=len(truth),n_truth_improved=truth.sum(),n_truth_nonimproved=(~truth).sum(),
                                     truth_class='all',outcome=metric,**rate(y)))
    return pd.DataFrame(rows)


def real_sensitivities(real):
    out=[]
    r0=real[(real.scenario=='real')&(real.n==N_MAIN)]
    for scenario, low_K, high_K in [('real_clone16to32',16,32),('real_permuted',32,32)]:
        b=real[(real.scenario==scenario)&(real.K==high_K)]
        a=r0[r0.K==low_K]
        q=a.merge(b,on=['N','n','panel_id','trial_id'],suffixes=('_low','_high'),validate='one_to_one')
        if not len(q)==len(a)==len(b):
            raise ValueError('incomplete perturbation pairs')
        for metric in ('reuse','fresh','optimism','switch','leverage','swap_residual'):
            out.append(dict(contrast=scenario,metric=metric,n=N_MAIN,K_low=low_K,K_high=high_K,mc_unit='trial',trials=len(q),
                            **paired_difference(q[f'{metric}_high'],q[f'{metric}_low'])))
    return pd.DataFrame(out)


def factorial_contrasts(syn):
    out_syn = []
    metrics=('reuse','fresh','optimism','switch','leverage','swap_residual','regret')
    s=syn.groupby(['scenario','panel_id','n','K'])[list(metrics)].mean()
    for (n,K),q in s.groupby(level=['n','K']):
        for lo,hi in [('gap0.00_rho0.0','gap0.00_rho0.8'),('gap0.08_rho0.0','gap0.08_rho0.8'),
                      ('gap0.00_rho0.0','gap0.08_rho0.0'),('gap0.00_rho0.8','gap0.08_rho0.8')]:
            a=q.xs(lo,level='scenario').sort_index()
            b=q.xs(hi,level='scenario').sort_index()
            if not a.index.equals(b.index):
                raise ValueError('not paired at panel unit')
            for metric in metrics:
                out_syn.append(dict(scenario_low=lo,scenario_high=hi,n=n,K=K,metric=metric,mc_unit='panel',
                                    **paired_difference(b[metric],a[metric])))
    return pd.DataFrame(out_syn)


MARGIN_LABELS=('le_minus5','minus5_to_minus2','minus2_to_0','0_to_2','2_to_5','gt_5')


def margin_bucket(delta,M):
    """Integer delta has units of 1/(100*M); aggregate without threshold rounding."""
    return np.select([delta<=-5*M,delta<=-2*M,delta<=0,delta<=2*M,delta<=5*M],
                     ['le_minus5','minus5_to_minus2','minus2_to_0','0_to_2','2_to_5'],default='gt_5')


def evaluate_audit(q,m,*,key,real,include_zero=False):
    """All real cached methods have the same exact incumbent shift. Width/error are score and gain."""
    fidelity, decisions, paired = [],[],[]
    M=int(q.M.iloc[0])
    # B and stored interval bounds are narrow counts on disk. The strict
    # rational comparator must not multiply them in that storage dtype.
    W,B=q.W.to_numpy(dtype=np.int64),q.B.to_numpy(dtype=np.int64)
    truth=W/M
    methods = ('reuse','projected') if not m else (METHODS+('reuse','projected') if include_zero else METHODS)
    per_method = {}
    for method in methods:
        error = np.full(len(q),np.nan) if method=='projected' else q[f'{method}_score'].to_numpy()-truth
        if method=='reuse':
            lo,hi = q.reuse_score_lo.to_numpy(),q.reuse_score_hi.to_numpy()
            covered = (lo<=truth)&(truth<=hi)
            width=hi-lo
        else:
            lo,hi = q[f'{method}_lo_count'].to_numpy(),q[f'{method}_hi_count'].to_numpy()
            covered=count_covered(lo,hi,W)
            width=(hi-lo)/M
        base=dict(**key,M=M,m=m,method=method,n_trials=len(q),point_n=int(np.isfinite(error).sum()),gain_cache='incumbent_V')
        is_cross_budget_baseline = bool(m) and method in ('reuse','projected')
        if not is_cross_budget_baseline:
            for metric,ci in [('bias',normal_result(error)),('rmse',rmse_result(error)),('coverage',rate(covered)),('width',normal_result(width))]:
                fidelity.append(dict(**base,metric=metric,**ci))
        by_tau={}
        for t in THRESHOLD_DENOMS if real else (int(round(100*float(key['scenario_tau']))),):
            d=W-B
            truth_gain=count_above(d,M,t)
            if method=='reuse':
                target=(100*B+t*M)/(100*M)
                pred=np.where(lo>target,1,np.where(hi<=target,0,-1))
            else:
                pred=classify_counts(lo,hi,B,M,t)
            by_tau[t] = (truth_gain,pred)
            if is_cross_budget_baseline:
                continue
            readout=lambda p:[('promote',p==1),('rule_out',p==0),('abstain',p==-1)]
            outkey=dict(**{k:v for k,v in base.items() if k!='n_trials'},tau=t/100)
            decisions.extend(dict(**r,margin_group='all') for r in truth_metrics(readout,pred,truth_gain,outkey))
            mb=margin_bucket(100*d-t*M,M)
            for label in MARGIN_LABELS:
                keep=mb==label
                decisions.extend(dict(**r,margin_group=label) for r in truth_metrics(readout,pred[keep],truth_gain[keep],outkey))
        per_method[method]=dict(error=error,covered=covered,width=width,by_tau=by_tau)
    if m:
        # Pair by input row index (the table is already unique trial_id×m).
        contrasts = [(method,'direct_srs') for method in METHODS[1:]]
        contrasts += [('allocated','poststrat_srs'),('allocated','paired_srs')]
        if include_zero:
            contrasts += [(method,baseline) for method in METHODS for baseline in ('reuse','projected')]
        for method,baseline in contrasts:
            alt=per_method[method]
            comp=per_method[baseline]
            base=dict(**key,M=M,m=m,method=method,baseline=baseline,n_trials=len(q))
            for metric,val in [
                ('bias',paired_difference(alt['error'],comp['error'])),
                ('rmse',paired_rmse(alt['error'],comp['error'])),
                ('coverage',paired_difference(alt['covered'],comp['covered'],binary=True)),
                ('width',paired_difference(alt['width'],comp['width'])),
            ]:
                paired.append(dict(**base,metric=metric,tau=np.nan,truth_class='all',**val))
            for t,(truth_p,p) in alt['by_tau'].items():
                q_pred = comp['by_tau'][t][1]
                outcomes=[('promote',p==1,q_pred==1),('abstain',p==-1,q_pred==-1),('rule_out',p==0,q_pred==0)]
                for tc,which in [('all',np.ones(len(p),dtype=bool)),('improved',truth_p),('not_improved',~truth_p)]:
                    for metric,v,w in outcomes:
                        paired.append(dict(**base,metric=metric,tau=t/100,truth_class=tc,**paired_difference(v[which],w[which],binary=True)))
                if include_zero:
                    mb=margin_bucket(100*(W-B)-t*M,M)
                    for label in MARGIN_LABELS:
                        within=mb==label
                        for metric,v,w in outcomes:
                            paired.append(dict(**base,metric=metric,tau=t/100,truth_class='all',margin_group=label,
                                               **paired_difference(v[within],w[within],binary=True)))
    return fidelity,decisions,paired


def audit_summary(real_path,controlled_path):
    F,D,P,A,G = [],[],[],[],[]
    real = pd.read_parquet(real_path,use_threads=False) if real_path is not None else None
    if real is not None:
        if real.duplicated(['trial_id','m']).any():
            raise ValueError('duplicated audit cases')
        sizes=real.groupby('m')['trial_id'].size()
        if not (sizes==real.trial_id.nunique()).all():
            raise ValueError('incomplete audit cases')
        base=dict(dataset='real',scenario_id=-1,n=N_MAIN,K=K_MAIN)
        q=real[real.m==real.m.min()].reset_index(drop=True)
        f,d,p=evaluate_audit(q,0,key=base,real=True)
        F.extend(f);D.extend(d);P.extend(p)
        for m,q in real.groupby('m'):
            f,d,p=evaluate_audit(q.reset_index(drop=True),int(m),key=base,real=True,include_zero=True)
            F.extend(f);D.extend(d);P.extend(p)
            M=int(q.M.iloc[0])
            # Costs are scenario budgets on the same locked winner, not actual separate jobs.
            G.append(dict(N=M+N_MAIN,n=N_MAIN,K=K_MAIN,M=M,m=m,search_challenger_calls=N_MAIN*K_MAIN,
                          incumbent_on_T=N_MAIN,report_new_winner_calls=m,cold_paired_report_calls=2*m,
                          cold_cache_then_audit_report_calls=M+m,budget_fraction=m/M))
            for metric,x in [('srs_m1',q.srs_m1),('allocated_m1',q.alloc_m1),('incumbent_V_count',q.B)]:
                A.append(dict(M=M,m=m,metric=metric,point_n=len(x),mean=x.mean(),min=x.min(),max=x.max()))
        M=int(real.M.iloc[0])
        G.append(dict(N=M+N_MAIN,n=N_MAIN,K=K_MAIN,M=M,m=0,search_challenger_calls=N_MAIN*K_MAIN,
                      incumbent_on_T=N_MAIN,report_new_winner_calls=0,cold_paired_report_calls=np.nan,
                      cold_cache_then_audit_report_calls=M,budget_fraction=0))
    if controlled_path is not None:
        pf=pq.ParquetFile(controlled_path)
        for i in range(pf.num_row_groups):
            # One scenario per emitted row group; within rows sufficient counts are retained.
            tab=pf.read_row_group(i,use_threads=False).to_pandas(use_threads=False)
            if tab.scenario_id.nunique()!=1 or tab.duplicated(['trial_id','m']).any():
                raise ValueError('controlled scenario slices malformed')
            x=tab.iloc[0]
            key=dict(dataset='controlled',scenario_id=int(x.scenario_id),n=np.nan,K=np.nan,b_rate=x.b_rate,
                     contrast=x.contrast,scenario_tau=x.tau,scenario_margin=x.margin,actual_gain=(x.W-x.B)/x.M)
            for m,q in tab.groupby('m'):
                f,d,p=evaluate_audit(q.reset_index(drop=True),int(m),key=key,real=False)
                F.extend(f);D.extend(d);P.extend(p)
    return tuple(pd.DataFrame(data) for data in (F,D,P,A,G))


def exact_power_check(decisions,exact):
    a=decisions[(decisions.dataset=='controlled')&(decisions.truth_class=='all')&(decisions.outcome=='promote')&(decisions.margin_group=='all')]
    vals=exact[exact.empirical_ladder].rename(columns={'margin':'scenario_margin'})
    keys=['M','m','b_rate','contrast','tau','scenario_margin']
    elems = []
    for method in ('direct_srs','allocated'):
        s=a[a.method==method].merge(vals[keys+[method]],on=keys,validate='one_to_one')
        if len(s)!=len(vals):
            raise AssertionError('incomplete exact power check')
        s=s.rename(columns={method:'exact_probability'})
        s['residual']=s.value-s.exact_probability
        var=s.exact_probability*(1-s.exact_probability)/s.units_n
        s['standardized_residual']=np.divide(s.residual,np.sqrt(var),out=np.full(len(s),np.nan),where=var>0)
        if np.any((var==0)&(s.residual!=0)):
            raise AssertionError('simulation disagrees with deterministic theoretical decision')
        elems.append(s)
    return pd.concat(elems,ignore_index=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--real-dir',type=Path)
    p.add_argument('--synthetic-dir',type=Path)
    p.add_argument('--control-dir',type=Path)
    p.add_argument('--exact-power',type=Path)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    start=time.perf_counter()
    cpu_start=time.process_time()
    a.out.mkdir(exist_ok=True,parents=True)
    def save(name,d):
        if not d.empty:
            d.to_csv(a.out/(name+'.csv'),index=False)
    if a.real_dir:
        real_search=as_search(pd.read_parquet(a.real_dir/'real_search.parquet',use_threads=False))
        save('real_search_levels',level_summary(real_search,False))
        s,t=search_contrasts(real_search)
        save('real_search_contrasts',s);save('real_search_transfer',t)
        save('real_point_decisions',points(real_search))
        save('real_mechanism_contrasts',real_sensitivities(real_search))
    if a.synthetic_dir:
        syn=as_search(pd.read_parquet(a.synthetic_dir/'synthetic_search.parquet',use_threads=False))
        save('synthetic_search_levels',level_summary(syn,True))
        save('synthetic_mechanism_contrasts',factorial_contrasts(syn))
    f,d,p,audit_allocation,cost=audit_summary(a.real_dir/'real_audit.parquet' if a.real_dir else None,a.control_dir/'controlled_audit.parquet' if a.control_dir else None)
    if not p.empty:
        if 'margin_group' in p:
            margin = p.margin_group.notna()
            save('real_audit_margin_pairs',p[margin].assign(baseline_m=lambda rows:np.where(rows.baseline.isin(('reuse','projected')),0,rows.m)))
            p=p[~margin].drop(columns='margin_group')
        basic = p.baseline=='direct_srs'
        cross_budget = p.baseline.isin(('reuse','projected'))
        save('audit_paired_vs_direct',p[basic])
        save('audit_paired_allocation_ablation',p[~basic&~cross_budget])
        save('audit_paired_vs_zero_calls',p[cross_budget].assign(baseline_m=0))
    for name,val in [('audit_fidelity',f),('audit_decisions',d),('real_audit_allocations',audit_allocation),('real_call_cost',cost)]:
        save(name,val)
    if a.exact_power and a.control_dir:
        save('controlled_exact_power_check',exact_power_check(d,pd.read_csv(a.exact_power)))
    timing=dict(real=bool(a.real_dir),factorial=bool(a.synthetic_dir),controlled=bool(a.control_dir),
                elapsed_seconds=time.perf_counter()-start,process_cpu_seconds=time.process_time()-cpu_start,
                max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (a.out/'summary_runtime.json').write_text(json.dumps(timing,indent=2)+'\n')


if __name__=='__main__':
    main()
