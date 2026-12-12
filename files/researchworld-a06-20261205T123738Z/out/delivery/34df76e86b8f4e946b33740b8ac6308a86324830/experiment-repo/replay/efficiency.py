"""Prospective six-comparison efficiency gate (not a policy error guarantee)."""
import numpy as np
from scipy.stats import beta

from audit import costs


def gate_anchor(meta,cfg):
    eff=cfg['efficiency']
    if meta['domain']=='real':
        return (meta['n']==cfg['real']['primary_search_size'] and
                meta['K']==max(cfg['real']['menu_sizes']) and meta['path']==0)
    return (meta['family']=='power' and meta['n'] in eff['synthetic_search_sizes'] and
            meta['K']==eff['synthetic_menu_size'] and meta['q']==eff['synthetic_nominal_q'] and
            meta['profile']==[eff['synthetic_nominal_gain']] and meta['dependence']==eff['synthetic_rank_fraction'])


def lower(k,n,tail):
    return float(beta.ppf(tail,k,n-k+1)) if k>0 else 0.


def upper(k,n,tail):
    return float(beta.ppf(1-tail,k+1,n-k)) if k<n else 1.


def upper_cost_bounds(diff,panel,eff):
    # Resample the same entire permutations for both comparator columns,
    # separately within each fixed panel. Cost is unconditional over episodes.
    rng=np.random.default_rng(eff['bootstrap_seed'])
    total=eff['bootstrap_reps']; boot=np.zeros((total,diff.shape[1]))
    for p in np.unique(panel):
        d=diff[panel==p]
        n=len(d)
        v=np.full(n,1/n)
        for s in range(0,total,500):
            w=rng.multinomial(n,v,size=min(500,total-s)).astype(np.float32)
            boot[s:s+len(w)]+=w@d.astype(np.float32)
    return np.quantile(boot/len(diff),1-eff['family_alpha']/eff['endpoints'],axis=0)


def efficiency_gate(meta,ep,base,cfg):
    eff=cfg['efficiency']; tail=eff['family_alpha']/eff['endpoints']
    cap=meta['looks'][-1]
    alt=ep['oracle_correct']>ep['oracle_default_correct']
    win=ep['winner']
    panel=ep['panel']
    panels=np.unique(panel[alt]); P=len(panels)
    truth=int(alt.sum())
    def decisions_costs(method):
        f=ep[method+'_d0']
        return (f>=0)&(f<=cap),2.*costs(f,win==0,method,cap)
    hY,hC=decisions_costs('hybrid')
    baselines=[decisions_costs(k) for k in eff['baselines']]
    cost_diff=np.stack([hC-bC for bY,bC in baselines],axis=1)
    c_up=upper_cost_bounds(cost_diff,panel,eff)
    out=[]; strata=[]
    for idx,(baseline,(bY,bC)) in enumerate(zip(eff['baselines'],baselines)):
        pplus=hY&~bY&alt
        pminus=bY&~hY&alt
        ptrue=bY&alt
        plo=alo=0. if truth else np.nan
        for p in np.unique(panel):
            sub=panel==p
            a=int(np.sum(alt[sub])); w=a/truth if truth else 0.
            up=int(pplus[sub].sum()); down=int(pminus[sub].sum()); true=int(ptrue[sub].sum())
            pdiff=lower(up,a,tail/(2*P))-upper(down,a,tail/(2*P)) if a else np.nan
            blo=lower(true,a,tail/P) if a else np.nan
            if a:
                plo+=w*pdiff
                alo+=w*blo
            strata.append(dict(**base,method='hybrid',baseline=baseline,cap=cap,tau=0.,panel=int(p),
                               episode_count=int(sub.sum()),oracle_alternative=a,conditional_weight=w,
                               hybrid_only_true=up,baseline_only_true=down,comparator_true=true,
                               power_diff_conditional_lower=pdiff,baseline_power_conditional_lower=blo))
        passes=(truth>0 and c_up[idx]<0 and plo>-eff['noninferiority_margin'] and alo>=eff['minimum_comparator_power'])
        out.append(dict(**base,method='hybrid',baseline=baseline,cap=cap,tau=0.,
                        endpoint_tail=tail,paired_bootstrap_reps=eff['bootstrap_reps'],
                        episode_count=len(win),oracle_alternative=truth,oracle_null=len(win)-truth,
                        hybrid_only_true=int(pplus.sum()),baseline_only_true=int(pminus.sum()),
                        hybrid_true=int((hY&alt).sum()),comparator_true=int(ptrue.sum()),
                        hybrid_false=int((hY&~alt).sum()),comparator_false=int((bY&~alt).sum()),
                        mean_audit_calls_diff=cost_diff[:,idx].mean(),mean_audit_calls_diff_upper=c_up[idx],
                        power_diff=(pplus.sum()-pminus.sum())/truth if truth else np.nan,
                        power_diff_lower=plo,comparator_power=ptrue.sum()/truth if truth else np.nan,
                        comparator_power_lower=alo,positive_power_strata=P,passes_gate=bool(passes)))
    return out,strata
