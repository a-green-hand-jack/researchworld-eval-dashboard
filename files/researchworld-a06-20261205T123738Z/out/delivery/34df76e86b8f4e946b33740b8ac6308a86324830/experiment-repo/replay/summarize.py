"""Generate all display inputs from immutable per-case data; all rates are proportions."""
import argparse
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta

from audit import METHODS, SEQUENTIAL, costs, exceeds
from efficiency import efficiency_gate, gate_anchor
from run import PROTOCOL

N_BOOT = 2000


class Bootstrap:
    """Uniform iid episode bootstrap within each fixed synthetic panel.

    Real menu paths stay in the same episode cluster. Shapes within a case
    group are (replay episode, fixed menu path). Independent synthetic panels
    are contiguous strata with fixed sample sizes.
    """
    def __init__(self, panel, seed):
        rng=np.random.default_rng(seed)
        self.W=np.empty((N_BOOT,len(panel)),dtype=np.float32)
        for z in np.unique(panel):
            mask=panel==z
            n=mask.sum()
            self.W[:,mask]=rng.multinomial(n,np.full(n,1/n),size=N_BOOT)

    def linear(self, *arrays):
        return self.W @ np.column_stack([a.sum(axis=1) for a in arrays]).astype(np.float32)


def interval(x):
    x=x[np.isfinite(x)]
    lo,hi=np.quantile(x,[.025,.975]) if len(x) else (np.nan,np.nan)
    return float(lo),float(hi)


def divide(a,b):
    return a/b if b else float('nan')


def vector_div(a,b):
    return np.divide(a,b,out=np.full(a.shape,np.nan),where=b>0)


def tag(k,ci):
    return {k+'_lo':ci[0],k+'_hi':ci[1]}


@lru_cache(maxsize=50000)
def exact_interval(x,n,err=.05):
    if n==0:
        return 0.,1.
    return (float(beta.ppf(err/2,x,n-x+1)) if x else 0.,
            float(beta.ppf(1-err/2,x+1,n-x)) if x<n else 1.)


def proportion(x, panels, denom=None):
    # Real multi-path or synthetic stratified views: for a single proportion,
    # average simultaneous per-stratum/path bounds. Conditional power/false
    # share uses their ratio-of-marginals bounds when paths/panels are pooled.
    is_ratio=denom is not None
    ps=np.unique(panels)
    is_single=len(ps)==1 and x.shape[1]==1
    if is_single:
        return exact_interval(int(x.sum()),x.size if not is_ratio else int(denom.sum())) if (
            not is_ratio or denom.any()) else (np.nan,np.nan)
    if is_ratio and not denom.any():
        return np.nan,np.nan
    adj=.05/(len(ps)*x.shape[1]*(2 if is_ratio else 1))
    low=high=dl=dh=0.
    for p in ps:
        choose=panels==p
        n=int(choose.sum())
        for j in range(x.shape[1]):
            lo,hi=exact_interval(int(x[choose,j].sum()),n,adj)
            low+=n*lo; high+=n*hi
            if is_ratio:
                lo,hi=exact_interval(int(denom[choose,j].sum()),n,adj)
                dl+=n*lo; dh+=n*hi
    if not is_ratio:
        return low/x.size,high/x.size
    return low/dh if dh else 0., min(1.,high/dl) if dl else 1.


def linear_normal(x,panels):
    # Finite-panel Monte Carlo precision conditional on the matrices;
    # cluster menus first and use the independent strata variance formula.
    g=x.mean(axis=1)
    se=np.sqrt(sum(len(g[panels==p])*g[panels==p].var(ddof=1) for p in np.unique(panels)))/len(g)
    return float(g.mean()-1.959964*se),float(g.mean()+1.959964*se)


def cluster(cases, key):
    return np.stack([x[key] for x in cases],axis=1)


def metadata(m,path=None):
    return dict(cell=m['name'] if path!=-1 else f"real_n{m['n']}_k{m['K']}_avg",
                domain=m['domain'], family=m.get('family','real'), N=m['N'], n=m['n'], K=m['K'],
                path=m.get('path',-1) if path is None else path, q=m.get('q',np.nan),
                gain_profile='/'.join(str(x) for x in m.get('profile',[])),
                gain_nominal=max(m.get('profile',[np.nan])), dependence=m.get('dependence',np.nan))


def reuse_report(m,cases,base,boot):
    n,R=m['n'],m['N']-m['n']
    sj=cluster(cases,'search_correct'); s0=cluster(cases,'search_default_correct')
    oj=cluster(cases,'oracle_correct'); o0=cluster(cases,'oracle_default_correct')
    a=sj/n-oj/R
    g=(sj-s0)/n-(oj-o0)/R
    panels=cases[0]['panel']
    stat=dict(**base,permutations=len(sj),case_count=sj.size,paths=sj.shape[1],
              search_accuracy=sj.mean()/n,oracle_accuracy=oj.mean()/R,
              default_search_accuracy=s0.mean()/n,default_oracle_accuracy=o0.mean()/R,
              search_gain=(sj-s0).mean()/n,oracle_gain=(oj-o0).mean()/R,
              default_wins=int((cluster(cases,'winner')==0).sum()))
    for k,v in [('search_accuracy',sj/n),('oracle_accuracy',oj/R),
                ('search_gain',(sj-s0)/n),('oracle_gain',(oj-o0)/R)]:
        stat.update(tag(k,linear_normal(v,panels)))
    for name,x in [('accuracy',a),('gain',g)]:
        shape={'bias':x,'mae':np.abs(x)}
        for ty,v in shape.items():
            stat[f'{name}_{ty}']=v.mean()
            stat.update(tag(f'{name}_{ty}',linear_normal(v,panels)))
        stat[f'{name}_rmse']=np.sqrt(np.mean(x*x))
        for p,v in zip((10,50,90),np.quantile(x,[.1,.5,.9])):
            stat[f'{name}_gap_p{p}']=v
    if not m['score_sizes']:
        return stat,[]
    f=[]
    for t in m['score_sizes']:
        ac=cluster(cases,f'fixed_audit_correct_{t}')/t-oj/R
        ga=cluster(cases,f'fixed_audit_gain_count_{t}')/t-(oj-o0)/R
        lo=cluster(cases,f'fixed_acc_lo_count_{t}'); hi=cluster(cases,f'fixed_acc_hi_count_{t}')
        coverage=(lo<=oj)&(oj<=hi)
        blind=((cluster(cases,'reuse_acc_lo')<=oj/R)&(oj/R<=cluster(cases,'reuse_acc_hi')))
        fstat=dict(**base,t=t,permutations=len(sj),case_count=sj.size,
                   fresh_accuracy_coverage_count=int(coverage.sum()), fresh_accuracy_coverage=coverage.mean(),
                   fresh_accuracy_width=(hi-lo).mean()/R, reuse_accuracy_coverage=blind.mean(),
                   reuse_accuracy_coverage_count=int(blind.sum()),
                   fresh_accuracy_calls=t,
                   fresh_paired_report_calls=(t*(2-(cluster(cases,'winner')==0).astype(int))).mean())
        fstat.update(tag('fresh_accuracy_coverage',proportion(coverage,panels)))
        fstat.update(tag('reuse_accuracy_coverage',proportion(blind,panels)))
        diffs=[]
        for metric,fresh,old in [('accuracy',ac,a),('gain',ga,g)]:
            fstat.update({f'{metric}_reuse_bias':old.mean(),f'{metric}_reuse_mae':np.abs(old).mean(),
                          f'{metric}_fresh_bias':fresh.mean(),f'{metric}_fresh_mae':np.abs(fresh).mean()})
            fstat.update(tag(f'{metric}_fresh_bias',linear_normal(fresh,panels)))
            fstat.update(tag(f'{metric}_fresh_mae',linear_normal(np.abs(fresh),panels)))
            diffs.append(np.abs(fresh)-np.abs(old))
            fstat[f'{metric}_mae_diff']=diffs[-1].mean()
        samples=boot.linear(*diffs)/sj.size
        for k, b in zip(('accuracy','gain'), samples.T):
            fstat.update(tag(f'{k}_mae_diff',interval(b)))
        f.append(fstat)
    return stat,f


def cert_stats(base, panels, method, first, alt, zero, cap):
    cert=(first>=0)&(first<=cap)
    true=cert&alt
    false=cert&~alt
    if first.shape[1] == 1:
        c=costs(first.ravel(),zero.ravel(),method,cap)[:,None]
    else:
        c=np.column_stack([costs(first[:,p],zero[:,p],method,cap) for p in range(first.shape[1])])
    n_cases=alt.size
    a=int(alt.sum()); num=int(cert.sum()); tp=int(true.sum()); fp=int(false.sum())
    ret=dict(**base,method=method,cap=cap,permutations=len(alt),episode_count=n_cases,
             oracle_null=n_cases-a,oracle_alternative=a,certificates=num,abstentions=n_cases-num,
             false_certificates=fp,true_certificates=tp, false_joint=fp/n_cases,true_joint=tp/n_cases,
             power=divide(tp,a),false_cond_null=divide(fp,n_cases-a),false_share=divide(fp,num),
             cert_fraction=num/n_cases,mean_audit_rows=c.mean(),mean_audit_calls=2*c.mean(),
             mean_total_calls=base['n']*base['K']+2*c.mean(),
             mean_audit_calls_true=divide(2*c[true].sum(),tp),mean_audit_calls_false=divide(2*c[false].sum(),fp),
             mean_audit_calls_null=divide(2*c[~alt].sum(),n_cases-a),
             mean_audit_calls_alt=divide(2*c[alt].sum(),a),
             alternative_misses=a-tp,alternative_miss_rate=divide(a-tp,a),
             alternative_miss_joint=(a-tp)/n_cases)
    for k,x,d in [('false_joint',false,None),('true_joint',true,None),('cert_fraction',cert,None),
                  ('power',true,alt),('false_cond_null',false,~alt),('false_share',false,cert)]:
        ret.update(tag(k,proportion(x,panels,d)))
    ret.update(tag('mean_audit_calls',linear_normal(2*c,panels)))
    return ret,c,cert


def contrasts(base, boot, alt, cap, result):
    out=[]
    hC,hY=result['hybrid']
    for method in ('audit','pooled','exact_group','exact_fixed'):
        bC,bY=result[method]
        DC=2*(hC.astype(float)-bC.astype(float))
        DY=hY.astype(float)-bY.astype(float)
        DYT=alt*DY
        DYF=(~alt)*DY
        b=boot.linear(DC,DYT,DYF,alt,DC*alt,DC*(~alt),~alt)
        bN=alt.size
        truth=alt.sum()
        n0=bN-truth
        diff=dict(**base,method='hybrid',baseline=method,cap=cap,
                  episode_count=bN,oracle_alternative=truth,oracle_null=n0,
                  hybrid_only_true=int(((DY>0)&alt).sum()),baseline_only_true=int(((DY<0)&alt).sum()),
                  hybrid_only_false=int(((DY>0)&~alt).sum()),baseline_only_false=int(((DY<0)&~alt).sum()),
                  mean_audit_calls_diff=DC.mean(),power_diff=divide(DYT.sum(),truth),
                  true_joint_diff=DYT.mean(),false_joint_diff=DYF.mean(),
                  mean_audit_calls_diff_alt=divide((DC*alt).sum(),truth),
                  mean_audit_calls_diff_null=divide((DC*(~alt)).sum(),n0),
                  power_finite_bootstrap_reps=int(np.sum(b[:,3]>0)))
        for k,v in (('mean_audit_calls_diff',b[:,0]/bN),('power_diff',vector_div(b[:,1],b[:,3])),
                    ('true_joint_diff',b[:,1]/bN),('false_joint_diff',b[:,2]/bN),
                    ('mean_audit_calls_diff_alt',vector_div(b[:,4],b[:,3])),
                    ('mean_audit_calls_diff_null',vector_div(b[:,5],b[:,6]))):
            diff.update(tag(k,interval(v)))
        out.append(diff)
    return out


def adoption(m, cases, base, boot):
    panels=cases[0]['panel']; looks=m['looks']; cap=looks[-1]
    zero=cluster(cases,'winner')==0
    searchgain=cluster(cases,'search_correct')-cluster(cases,'search_default_correct')
    g=cluster(cases,'oracle_correct')-cluster(cases,'oracle_default_correct')
    out,contr,mech,decision_diag,psens=[],[],[],[],[]
    for den in m['threshold_denominators']:
        tau=1/den if den else 0
        tagden=f'_d{den}'
        b=dict(**base,tau=tau,alpha=m['alpha'])
        alt=exceeds(g,m['N']-m['n'],den)
        result={}
        for method in METHODS:
            first=cluster(cases,method+tagden)
            caps=[0,*looks] if method in SEQUENTIAL else [cap]
            for t in caps:
                s,c,y=cert_stats(b,panels,method,first,alt,zero,t)
                out.append(s)
                if t==cap:
                    result[method]=c,y
                    if m['domain']=='synthetic':
                        for z in np.unique(panels):
                            sub=panels==z
                            v,_,_=cert_stats(b,panels[sub],method,first[sub],alt[sub],zero[sub],t)
                            psens.append(dict(**v,panel=int(z),panel_seed=m['panels'][z]['seed']))
        contr.extend(contrasts(b,boot,alt,cap,result))
        app=exceeds(searchgain,m['n'],den)
        fp=app&~alt; fn=~app&alt
        diagnostic=dict(**b,episode_count=alt.size,naive_adopts=app.sum(),oracle_alternative=alt.sum(),
                        apparent_only=fp.sum(),fresh_only=fn.sum(),apparent_only_rate=fp.mean(),
                        fresh_only_rate=fn.mean(),apparent_only_of_naive=divide(fp.sum(),app.sum()))
        diagnostic.update(tag('apparent_only_rate',proportion(fp,panels)))
        diagnostic.update(tag('fresh_only_rate',proportion(fn,panels)))
        diagnostic.update(tag('apparent_only_of_naive',proportion(fp,panels,app)))
        if 'control_oracle_gain_count' in cases[0]:
            cf=cluster(cases,'control_t_bound')>tau
            ctr_alt=exceeds(cluster(cases,'control_oracle_gain_count'),m['N']-m['n'],den)
            control_false=cf&~ctr_alt
            diagnostic.update(control_false_joint=control_false.mean(),control_oracle_alternative=ctr_alt.sum(),
                              control_false_certificates=control_false.sum())
            diagnostic.update(tag('control_false_joint',proportion(control_false,panels)))
        decision_diag.append(diagnostic)
        for t,ix in [(0,0),(cap,-1)]:
            L=cluster(cases,'log_pooled'+tagden)[:,:,ix]-cluster(cases,'log_audit'+tagden)[:,:,ix]
            S=cluster(cases,'log_search_credit_stakes'+tagden)
            gains=np.zeros(zero.shape,dtype=int) if t==0 else cluster(cases,'audit_gain_count')[:,:,ix]
            deterministic=exceeds(gains-(m['N']-m['n']-t),m['N']-m['n'],den)&~zero
            z=~zero&~deterministic
            v=L[z]
            st=np.max(S,axis=2)[z]
            if len(v):
                lo,mid,hi=np.quantile(v,[.1,.5,.9]); sf=np.mean(st>0); pos=np.mean(v>0)
                selected_d=cluster(cases,'winner_delta')[z]
                selected_q=cluster(cases,'winner_q')[z]
            else:
                lo=mid=hi=sf=pos=np.nan
                selected_d=selected_q=np.array([])
            mech.append(dict(**b,look=t,episode_count=alt.size,nondefault_cases=int((~zero).sum()),
                             known_default_cases=int(zero.sum()), deterministic_support_cases=int(deterministic.sum()),
                             evidence_cases=int(z.sum()),
                             log_full_to_audit_p10=lo,log_full_to_audit_p50=mid,log_full_to_audit_p90=hi,
                             credit_over_one_fraction=pos,any_stake_pays_logK_fraction=sf,
                             log_search_penalty=np.log(m['K']),
                             selected_delta_mean=selected_d.mean() if len(selected_d) else np.nan,
                             selected_q_mean=selected_q.mean() if len(selected_q) else np.nan))
    return out,contr,mech,decision_diag,psens


def nested_and_reuse_contrasts(real, boot, cfg):
    d=cfg['real']; N=d['size']; search=d['search_sizes']; ks=d['menu_sizes']
    nests=[]; reuse=[]
    for n in search:
        for k1,k2 in list(zip(ks,ks[1:]))+[(ks[0],ks[-1])]:
            path_rows=[]; deltas=[]
            for p in range(d['menu_paths']):
                a=real[n,k1,p]; b=real[n,k2,p if k2<ks[-1] else 0]
                appear=b['search_correct']-a['search_correct']
                fresh=b['oracle_correct']-a['oracle_correct']
                if np.any(appear<0):
                    raise ValueError('nested menu search score decreased')
                path_rows.append((appear,fresh))
            for p in range(-1,len(path_rows)):
                a,f=map(np.column_stack, zip(*(path_rows if p<0 else [path_rows[p]])))
                cases=a.size
                both=(a>0)&(f<0)
                rep=boot.linear(a,f,both)/cases
                stats=dict(n=n,K_small=k1,K_large=k2,path=p,episode_count=cases,
                           strictly_improves_search=int((a>0).sum()),search_ties=int((a==0).sum()),
                           loses_fresh=int((f<0).sum()),wins_fresh=int((f>0).sum()),
                           ties_fresh=int((f==0).sum()),joint_reversals=int(both.sum()),
                           fresh_change=f.mean()/(N-n),search_change=a.mean()/n,joint_rate=both.mean())
                for k,v in [('search_change',rep[:,0]/n),('fresh_change',rep[:,1]/(N-n)),('joint_rate',rep[:,2])]:
                    stats.update(tag(k,interval(v)))
                nests.append(stats)
    def gaps(n,k):
        paths=[real[n,k,p] for p in range(d['menu_paths'] if k<ks[-1] else 1)]
        units=[]
        for out in paths:
            a=out['search_correct']/n-out['oracle_correct']/(N-n)
            g=a-out['search_default_correct']/n+out['oracle_default_correct']/(N-n)
            units.append(np.stack([a,g,np.abs(a),np.abs(g)],axis=1))
        return np.mean(units,axis=0)
    pairs = [((n,k1),(n,k2)) for n in search for k1,k2 in zip(ks,ks[1:])]
    pairs += [((n1,k),(n2,k)) for k in ks for n1,n2 in zip(search,search[1:])]
    pairs += [((n,ks[0]),(n,ks[-1])) for n in search]
    for (n1,k1),(n2,k2) in pairs:
        dx=gaps(n2,k2)-gaps(n1,k1)
        reps=boot.W@dx.astype(np.float32)/len(dx)
        stat=dict(n_1=n1,n_2=n2,K_1=k1,K_2=k2,permutations=len(dx))
        for i,k in enumerate(('accuracy_bias_diff','gain_bias_diff','accuracy_mae_diff','gain_mae_diff')):
            stat[k]=dx[:,i].mean();stat.update(tag(k,interval(reps[:,i])))
        reuse.append(stat)
    return nests,reuse


def summarize(inputs,out,cfg):
    out.mkdir(parents=True,exist_ok=True)
    tables={k:[] for k in ('reuse','reports','decisions','decision_contrasts','nested','reuse_contrasts',
                            'mechanism','naive_reversals','synthetic_panel_decisions','synthetic_panels',
                            'efficiency','efficiency_strata','anchor_gains')}
    real={}; metas={}; boot={}
    def handle(m,cs,base):
        domain=m['domain']; panels=cs[0]['panel']
        if domain not in boot:
            seed=cfg['real' if domain=='real' else 'simulation']['bootstrap_seed']
            boot[domain]=Bootstrap(panels,seed)
        b=boot[domain]
        r,f=reuse_report(m,cs,base,b)
        tables['reuse'].append(r); tables['reports'].extend(f)
        d,c,me,na,p=adoption(m,cs,base,b)
        for key,val in zip(('decisions','decision_contrasts','mechanism','naive_reversals','synthetic_panel_decisions'),
                           (d,c,me,na,p)):
            tables[key].extend(val)
        if base['path']==m.get('path',-1) and gate_anchor(m,cfg):
            gate,strata=efficiency_gate(m,cs[0],base,cfg)
            tables['efficiency'].extend(gate)
            tables['efficiency_strata'].extend(strata)
            if domain=='real':
                s,r=m['n'],m['N']-m['n']
                x=cs[0]; a=x['search_correct']-x['search_default_correct']; f=x['oracle_correct']-x['oracle_default_correct']
                tables['anchor_gains'].extend(pd.DataFrame(dict(episode=x['episode'],winner=x['winner'],
                    search_gain_count=a,oracle_gain_count=f,search_gain=a/s,oracle_gain=f/r,n=s,R=r,K=m['K'])).to_dict('records'))
    for folder in inputs:
        for path in sorted(folder.glob('*.json')):
            m=json.loads(path.read_text())
            if 'domain' not in m:
                continue
            with np.load(path.with_suffix('.npz')) as data:
                cs=dict(data)
            if m['domain']=='real':
                key=m['n'],m['K'],m['path']
                real[key]=cs; metas[key]=m
            handle(m,[cs],metadata(m))
            if m['domain']=='synthetic':
                for z, sp in enumerate(m['panels']):
                    tables['synthetic_panels'].append(dict(**metadata(m), panel=z, seed=sp['seed'],
                        realized_gain_min=min(sp['realized_delta']),realized_gain_max=max(sp['realized_delta']),
                        realized_q_min=min(sp['realized_q']),realized_q_max=max(sp['realized_q']),
                        paired_difference_corr=sp['paired_difference_corr'],
                        win_flip_corr=sp['win_flip_corr'],loss_flip_corr=sp['loss_flip_corr']))
    if real:
        d=cfg['real']
        for n in d['search_sizes']:
            for k in d['menu_sizes']:
                P=d['menu_paths'] if k<max(d['menu_sizes']) else 1
                cs=[real[n,k,p] for p in range(P)]
                m=metas[n,k,0]
                handle(m,cs,metadata(m,path=-1))
        nests,comp=nested_and_reuse_contrasts(real,boot['real'],cfg)
        tables['nested']=nests; tables['reuse_contrasts']=comp
    for key,rows in tables.items():
        if rows:
            pd.DataFrame(rows).to_csv(out/(key+'.csv'),index=False,float_format='%.10g')


def main():
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    p.add_argument('input',nargs='+',type=Path)
    p.add_argument('--protocol',type=Path,default=PROTOCOL)
    a=p.parse_args()
    summarize(a.input,a.output,json.loads(a.protocol.read_text()))


if __name__=='__main__':
    main()
