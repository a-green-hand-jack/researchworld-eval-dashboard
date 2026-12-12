"""Rebuild exhibit inputs from verified confirmatory shards and top-up rows."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from collections import defaultdict, Counter

import numpy as np
import pandas as pd
from scipy.special import logsumexp

from .graphs import SPECS, T_GRID, write_json
from .inference import exact_binomial, loss, root_diff, stratified
from .precision import DESIGNS, PAIRS
from .run import METHODS
from .topup import OVERLAP_N

MAIN_Q = 'q_0p25_sd0p5'


def read_confirm(confirm, topup, counts):
    cases, estimates, overlap, topo, runs = {}, {}, {}, {}, []
    for spec in SPECS:
        node = spec.name
        cf, ef, info, arch = [], [], None, []
        for p in sorted((confirm/node).glob('*/run.json')):
            r = json.loads(p.read_text())
            arch.append(r)
            assert r['stage']=='confirm' and r['graph']['name']==node and r['phase']==67
            for name,digest in r['parquet_sha256'].items():
                assert hashlib.sha256((p.parent/name).read_bytes()).hexdigest()==digest,(p.parent,name)
            cc = pd.read_parquet(p.parent/'cases.parquet'); ee = pd.read_parquet(p.parent/'estimates.parquet')
            assert len(cc)==r['cases'] and len(ee)==r['estimates']
            cf.append(cc); ef.append(ee)
            current = json.loads((p.parent/'topology.json').read_text())
            assert info is None or info==current, p.parent
            info = current
        c = pd.concat(cf,ignore_index=True).sort_values(['draw','design'])
        e = pd.concat(ef,ignore_index=True).sort_values(['draw','design','dgp'])
        assert set(c.draw) == set(range(counts[node])),node
        assert c.groupby('draw').size().eq(3).all() and e.groupby(['draw','design']).size().eq(9 if spec.stress else 7).all()
        assert not c.duplicated(['draw','design']).any() and not e.duplicated(['draw','design','dgp']).any()
        assert c.groupby('draw').label_mask.nunique().eq(1).all() and c.groupby('draw').shuffle.nunique().eq(1).all()
        for m in METHODS:
            success = e[m+'_status'].eq('ok')
            assert np.array_equal(success,np.isfinite(e[m+'_est'].to_numpy(float))), (node,m)
        topo[node]=info
        cases[node], estimates[node] = c,e
        x = c[c.draw<OVERLAP_N]
        if spec.core:
            p = topup/node
            t = json.loads((p/'topup.json').read_text())
            assert t['fit_prefix']+t['draws']==OVERLAP_N and t['fit_prefix']==x.draw.nunique()
            assert t['phase']==97 and t['graph_sha']==info['graph_sha']
            if t['draws']:
                f = p/'topup.parquet'
                assert hashlib.sha256(f.read_bytes()).hexdigest()==t['parquet_sha256']
                extra = pd.read_parquet(f)
                assert len(extra)==3*t['draws'] and set(extra.draw)==set(range(t['draws'])) and extra.phase.eq(97).all()
                x = pd.concat([x,extra],ignore_index=True)
        overlap[node]=x.sort_values(['phase','draw','design'])
        runs.extend(arch)
    return cases, estimates, overlap, topo, runs


def declared_entities(cases):
    bycell = defaultdict(list)
    for s in SPECS:
        if s.name not in cases: continue
        yield dict(entity=s.name,level='graph',cell=s.cell), [s.name]
        if s.cell!=s.name:
            bycell[s.cell].append(s.name)
    for cell,names in bycell.items():
        yield dict(entity=cell,level='cell',cell=cell), names


def ordered(d, design):
    return d[d.design==design].sort_values(['phase','draw'])


def esub(e,design,dgp):
    return e[(e.design==design)&(e.dgp==dgp)].sort_values('draw')


def errors(e,method):
    return e[method+'_est'].to_numpy(float)-e.truth.to_numpy(float)


def stats(g):
    """Graph-equal quantiles of the fixed graph mixture; values constant in each graph have no SE claim."""
    arr = [np.asarray(x,dtype=float) for x in g if len(x)>0]
    if not arr:
        return dict(n=0,mean=np.nan,q05=np.nan,median=np.nan,q95=np.nan)
    vals = np.concatenate(arr)
    w = np.concatenate([np.full(len(x),1/(len(x)*len(arr))) for x in arr])
    ix = np.argsort(vals)
    qq = vals[ix][np.minimum(len(vals)-1,np.searchsorted(np.cumsum(w[ix]),[.05,.5,.95]))]
    return dict(n=len(vals),mean=float(np.dot(vals,w)),q05=qq[0],median=qq[1],q95=qq[2])


def practical(lo,hi,margin):
    if hi < -margin: return 'meaningful_decrease'
    if lo > margin: return 'meaningful_increase'
    if lo > -margin and hi < margin: return 'inside_margin'
    return 'unresolved'


def overlap_summaries(entity, x, e, c, core):
    levels, matched, bank = [], [], []
    for t in T_GRID:
        for sd in (.5,1.):
            tag = str(t).replace('.','p'); stag = str(sd).replace('.','p')
            q = f'q_{tag}_sd{stag}'
            logq = f'log_q_{tag}_sd{stag}'
            inv = f'invisible_{tag}'
            basic = entity | dict(bump_t=t, noise_sd=sd)
            ps = {}
            for d in DESIGNS:
                rows = [ordered(a,d) for a in x]
                qv = [r[q].to_numpy(float) for r in rows]
                n = [len(v) for v in qv]
                p = float(np.mean([v.mean() for v in qv]))
                ps[d] = p
                lg = (logsumexp([logsumexp(r[logq].to_numpy(float)) - np.log(len(r)) for r in rows])-np.log(len(rows)))/np.log(10)
                ki = [int(r[inv].sum()) for r in rows]
                pc = np.mean(np.array(ki)/n)
                # Bonferroni-stratified conservative level for the equal-graph event rate.
                prob = np.array([exact_binomial(k,j,1-.05/len(n)) for k,j in zip(ki,n)]).mean(axis=0)
                sv = stats([r[f'bump_norm_{tag}'].to_numpy(float)/sd for r in rows])
                levels.append(basic|dict(design=d,n=sum(n),mean_q=p,log10_mean_q=lg,
                             mean_q_bstar2=p*(4*t*t)**2,n_invisible=sum(ki),invisible_rate=pc,
                             invisible_lo=prob[0],invisible_hi=prob[1],signal_sd_q05=sv['q05'],
                             signal_sd_median=sv['median'],signal_sd_q95=sv['q95']))
            n = [len(ordered(r,'aligned')) for r in x]
            # Weighted Hoeffding across all independent graph/block draws; within an entity every graph has equal weight.
            ci = .975 if core else .95
            h = np.sqrt(2*np.log(2/(1-ci))*sum(1/k for k in n))/len(n)
            diff = ps['aligned']-ps['shuffled']
            lo,hi = max(-1.,diff-h),min(1.,diff+h)
            matched.append(basic|dict(subset='all',n=sum(n),left=ps['aligned'],right=ps['shuffled'],diff=diff,
                       lo=lo,hi=hi,halfwidth=h,level_ci=ci,interval='hoeffding',decision=practical(lo,hi,.10)))
            # Conditional information is not the confirmatory all-assignment decision.
            qo = []
            for ci_rows, ee in zip(c,e):
                a,b = ordered(ci_rows,'aligned'),ordered(ci_rows,'shuffled')
                chk = [esub(ee,des,dgp)['full_status'].eq('ok').to_numpy() for des in ('aligned','shuffled') for dgp in ('bump_plus','bump_minus')]
                keep = np.logical_and.reduce(chk)
                qo.append(np.column_stack([a[q].to_numpy(),b[q].to_numpy()])[keep])
            pr = stratified(qo,signs=(1,-1),ci=.95)
            matched.append(basic|dict(subset='joint_full_bumps',n=sum(map(len,qo)),left=pr['levels'][0],right=pr['levels'][1],
                         **{k:pr[k] for k in ('diff','lo','hi','halfwidth')},level_ci=.95,interval='paired_mcse',decision='diagnostic'))
    if entity['level']=='graph':
        xx, ee, cc = x[0], e[0], c[0]
        for j in range(8):
            a = ordered(xx,'aligned').query('shuffle==@j')
            s = ordered(xx,'shuffled').query('shuffle==@j')
            fit_x = ordered(cc,'shuffled').query('shuffle==@j')
            n = len(a)
            ka,ks = int(a.invisible_0p25.sum()),int(s.invisible_0p25.sum())
            alo,ahi = exact_binomial(ka,n); slo,shi = exact_binomial(ks,n)
            aa,ss = a[MAIN_Q].mean(),s[MAIN_Q].mean()
            ev = ee[ee.shuffle==j]
            bm = np.column_stack([errors(esub(ev,des,dgp),'full') for des in ('aligned','shuffled') for dgp in ('bump_plus','bump_minus')])
            bm = loss(bm[np.isfinite(bm).all(1)])
            comp = root_diff([np.column_stack([bm[:,:2].mean(axis=1),bm[:,2:].mean(axis=1)])])
            bank.append(entity|dict(shuffle=j,n=n,fit_n=len(fit_x),mean_q_aligned=aa,mean_q_shuffled=ss,
                     delta_q=aa-ss,n_invisible_aligned=ka,n_invisible_shuffled=ks,invisible_aligned_lo=alo,
                     invisible_aligned_hi=ahi,invisible_shuffled_lo=slo,invisible_shuffled_hi=shi,
                     fit_joint_n=len(bm),bump_rmse_aligned=comp['left'],bump_rmse_shuffled=comp['right'],
                     bump_rmse_delta=comp['diff'],bump_rmse_delta_lo=comp['lo'],bump_rmse_delta_hi=comp['hi']))
    return levels,matched,bank


def bump_accuracy(entity,e,c):
    groups, bysign, mid, change, invisible, avail_a, avail_s = [],[],[],[],[],[],[]
    n_sched = 0
    for ee, cc in zip(e,c):
        j = np.column_stack([errors(esub(ee,des,dgp),'full') for des in ('aligned','shuffled') for dgp in ('bump_plus','bump_minus')])
        n_sched+=len(j)
        avail_a.append(int(np.isfinite(j[:,:2]).all(1).sum())); avail_s.append(int(np.isfinite(j[:,2:]).all(1).sum()))
        keep = np.isfinite(j).all(1)
        b = j[keep]
        bysign.append(b)
        l = loss(b)
        groups.append(np.column_stack([l[:,:2].mean(1),l[:,2:].mean(1)]))
        mid.append(loss((b[:,[0,2]]+b[:,[1,3]])/2))
        change.append(loss((b[:,[0,2]]-b[:,[1,3]])/2))
        invisible.append(np.column_stack([ordered(cc,d).invisible_0p25.to_numpy() for d in ('aligned','shuffled')])[keep])
        np.testing.assert_allclose(groups[-1],mid[-1]+change[-1],atol=1e-13)
        np.testing.assert_allclose(change[-1][invisible[-1]],.25**2,atol=1e-9)
    ci = .975 if entity['entity']=='stanford3' else .95
    d = entity|dict(scheduled=n_sched,n=sum(map(len,groups)),available_aligned=sum(avail_a),available_shuffled=sum(avail_s))|root_diff(groups,ci=ci)
    d['decision'] = practical(d['lo'],d['hi'],.05)
    if all(len(g) for g in groups):
        bias = np.mean([g.mean(axis=0) for g in bysign],axis=0)
        mse = np.mean([loss(g).mean(axis=0) for g in bysign],axis=0)
        for i,name in enumerate(('a_plus','a_minus','s_plus','s_minus')):
            d.update({name+'_bias':bias[i],name+'_rmse':np.sqrt(mse[i]),name+'_sd':np.sqrt(max(0.,mse[i]-bias[i]**2))})
        for i,name in enumerate(('a','s')):
            d.update({name+'_signed_mean':float((bias[2*i]+bias[2*i+1])/2),
                      name+'_center_mse':float(np.mean([q[:,i].mean() for q in mid])),
                      name+'_target_change_mse':float(np.mean([q[:,i].mean() for q in change])),
                      name+'_invisible_joint_n':sum(q[:,i].sum() for q in invisible)})
    return d


def empirical_accuracy(entity,e):
    accu, contrasts, interaction, wins = [],[],[],[]
    names = sorted(set.intersection(*(set(q.dgp) for q in e)))
    for design in DESIGNS:
        for dgp in names:
            er = [esub(q,design,dgp) for q in e]
            count = sum(map(len,er))
            basic = entity|dict(design=design,dgp=dgp,scheduled=count)
            active = [m for m in METHODS if not (m=='map2' and dgp!='twohop_affine')]
            for method in active:
                k = method+'_status'
                ex = [errors(q,method) for q in er]
                good = [np.isfinite(v) for v in ex]
                avail = sum(x.sum() for x in good)
                v = [x[ok,None] for x,ok in zip(ex,good)]
                rmse = stratified([loss(x) for x in v],root=True)
                br = stratified(v)
                log_stat = math_log10_mean([loss(x[:,0]) for x in v])
                sd = np.sqrt(max(0.,rmse['diff']**2-br['diff']**2)) if np.isfinite(rmse['diff']) else np.nan
                failed = Counter()
                for row in er: failed.update(row.loc[row[k]!='ok',k])
                fact = method+'_factual_mean_mse'
                cv = method+'_cv_mse'
                f = np.sqrt(np.mean([q.loc[ok,fact].mean() for q,ok in zip(er,good)])) if fact in er[0] else np.nan
                c = np.mean([q.loc[ok,cv].mean() for q,ok in zip(er,good)]) if cv in er[0] else np.nan
                ab = stats([np.abs(x[:,0]) for x in v])
                sq = [np.sort(loss(x[:,0])) for x in v if len(x)]
                tail01 = np.mean([x[-max(1,int(np.ceil(.01*len(x)))):].sum()/len(x) for x in sq],dtype=np.longdouble) if sq else np.nan
                allsq = np.mean([x.mean() for x in sq],dtype=np.longdouble) if sq else np.nan
                accu.append(basic|dict(method=method,n=avail,available=avail/count,
                        rmse=rmse['diff'],rmse_lo=max(0.,rmse['lo']) if method!='ht' and np.isfinite(rmse['lo']) else np.nan,
                        rmse_hi=rmse['hi'] if method!='ht' else np.nan,bias=br['diff'],bias_lo=br['lo'] if method!='ht' else np.nan,
                        bias_hi=br['hi'] if method!='ht' else np.nan,sd=sd,log10_sample_mse=log_stat,
                        abs_median=ab['median'],abs_p95=ab['q95'],abs_max=max((float(np.sqrt(x.max())) for x in sq),default=np.nan),
                        fraction_mse_top1pct=float(tail01/allsq) if allsq>0 else np.nan,
                        factual_rmse=f,mean_cv_mse=c,failed=json.dumps(failed,sort_keys=True)))
                if method in ('win','mix','cvwin','win0','mix0','win8','mix8','flex','rich'):
                    cols = [method+'_'+k for k in (('family','alpha') if method in ('flex','rich') else ('h0','h1'))]
                    se = Counter()
                    for row,ok in zip(er,good):
                        se.update(tuple(v) for v in row.loc[ok,cols].to_numpy())
                    for ix,n in se.items():
                        wins.append(basic|dict(method=method,n=n,h0=ix[0] if method not in ('flex','rich') else None,
                                   h1=ix[1] if method not in ('flex','rich') else None,
                                   family=ix[0] if method in ('flex','rich') else None,alpha=ix[1] if method in ('flex','rich') else None))
            pairs = PAIRS + ([('map2','full'),('rich','map2')] if dgp=='twohop_affine' else [])
            for f,g in pairs:
                ex = [np.column_stack([errors(q,m) for m in (f,g)]) for q in er]
                keep = [np.isfinite(q).all(1) for q in ex]
                eg = [loss(q[ok]) for q,ok in zip(ex,keep)]
                pg = [q.loc[ok,[m+'_factual_mean_mse' for m in (f,g)]].to_numpy(float) for q,ok in zip(er,keep)]
                p = root_diff(pg)
                dc = root_diff(eg)
                contrasts.append(basic|dict(left_method=f,right_method=g,n=sum(map(len,eg)),
                      left_factual_rmse=p['left'],right_factual_rmse=p['right'],factual_diff=p['diff'],
                      factual_lo=p['lo'],factual_hi=p['hi'],decision=practical(dc['lo'],dc['hi'],.05))|dc)
        both = []
        n_sched = 0
        for ee in e:
            ar = np.column_stack([errors(esub(ee,design,dgp),m) for dgp in ('opposite','affine') for m in ('win','full')])
            n_sched += len(ar)
            both.append(loss(ar[np.isfinite(ar).all(1)]))
        d = root_diff(both,signs=(1,-1,-1,1))
        got = stratified(both,root=True,signs=(1,-1,-1,1))['levels']
        sq = stratified(both,signs=(1,-1,-1,1))['levels']
        interaction.append(entity|dict(design=design,scheduled=n_sched,n=sum(map(len,both)),decision=practical(d['lo'],d['hi'],.05))|d|
                           dict(left=got[0]-got[1],right=got[2]-got[3],left_mse=sq[0]-sq[1],right_mse=sq[2]-sq[3],
                                rmse_win_opposite=got[0],rmse_full_opposite=got[1],rmse_win_affine=got[2],rmse_full_affine=got[3]))
    return accu, contrasts, interaction, wins


def math_log10_mean(g):
    return float(np.log10(np.mean([x.mean() for x in g]))) if all(len(x) for x in g) and any((x>0).any() for x in g) else np.nan


def case_summaries(entity,c,e,t):
    support, bracket, expo = [],[],[]
    for d in DESIGNS:
        cc = [ordered(q,d) for q in c]
        n = sum(map(len,cc))
        co = [q[q.var_full_sd05.notna()] for q in cc]
        for m in [k for k in cc[0].columns if k.startswith(('onehop_','twohop_')) and not k.endswith(('_n0','_n1'))]+['frac_treated']:
            support.append(entity|dict(design=d,metric=m,scheduled=n)|stats([q[m].dropna().to_numpy() for q in cc]))
        key = ['var_full_sd05','b_gap','b_ols','minimax_lb','minimax_ub','minimax_width','mean_bias_affine','mean_bias_opposite','mean_bias_same','ols_noise_shock']
        for m in key:
            bracket.append(entity|dict(design=d,metric=m,scheduled=n)|stats([q[m].to_numpy() for q in co]))
        curves = {'affine':lambda r:r.ols_noise_shock**2,'opposite':lambda r:(r.ols_noise_shock+r.b_ols)**2,
                  'same':lambda r:(r.ols_noise_shock+r.mean_bias_same)**2}
        for g,err in curves.items():
            empirical = [err(q).to_numpy() for q in co]
            predicted = [(q.var_full_sd05+q['mean_bias_'+g].pow(2)).to_numpy() for q in co]
            for v,x in [('empirical_mse_',empirical),('conditional_mse_',predicted)]:
                bracket.append(entity|dict(design=d,metric=v+g,scheduled=n)|stats(x))
            dif = stratified([np.column_stack([u,v]) for u,v in zip(empirical,predicted)],signs=(1,-1))
            bracket.append(entity|dict(design=d,metric='calibration_mse_diff_'+g,scheduled=n)|stats([u-v for u,v in zip(empirical,predicted)])|
                           dict(lo=dif['lo'],hi=dif['hi']))
        expcts, logs = [], []
        for gi in t:
            parts = [p for p in gi['partitions'] if p['name']==d or (d=='shuffled' and p['name'].startswith('shuffle'))]
            expcts.append(np.mean([p['expected_exact_each_arm'] for p in parts]))
            logs.append(logsumexp([p['log10_ht_residual_mse_lower']*np.log(10) for p in parts])-np.log(len(parts)))
        h = [esub(v,d,'affine') for v in e]
        ex = [loss(errors(v,'ht')) for v in h]
        ex = [v[np.isfinite(v)] for v in ex]
        u = stratified([v[:,None] for v in ex],root=True)
        both_av = sum((q['hajek_status']=='ok').sum() for q in h)
        y_av = sum((q['ht_status']=='ok').sum() for q in h)
        expo.append(entity|dict(design=d,scheduled=n,expected_each_arm=np.mean(expcts),
                    realized_each_arm_mean=np.mean([(q.exposed0+q.exposed1).mean()/2 for q in cc]),
                    realized_0_mean=np.mean([q.exposed0.mean() for q in cc]),realized_1_mean=np.mean([q.exposed1.mean() for q in cc]),
                    empty_both=sum(((q.exposed1==0)&(q.exposed0==0)).sum() for q in cc),
                    empty_one=sum(((q.exposed1==0)^(q.exposed0==0)).sum() for q in cc),
                    hajek_available=both_av, ht_available=y_av, ht_numeric_failures=n-y_av,
                    log10_ht_residual_mse_lower=(logsumexp(logs)-np.log(len(logs)))/np.log(10),
                    ht_affine_sample_rmse=u['diff'],ht_affine_sample_log10_mse=math_log10_mean(ex)))
        # Correctly compute max across both arms; no-exposure is missing, not -infinity shown as a weight.
        pool = pd.concat([q[['log2_weight_max0','log2_weight_max1']].stack() for q in cc],ignore_index=True)
        expo[-1]['max_realized_log2_weight'] = pool.max() if len(pool) else np.nan
    return support,bracket,expo


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--confirm',required=True,type=Path)
    p.add_argument('--topup',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--counts',type=Path,default=Path('plan/counts.json'))
    a = p.parse_args()
    counts = json.loads(a.counts.read_text())['confirm_draws']
    c,e,x,t,runs = read_confirm(a.confirm,a.topup,counts)
    out = defaultdict(list)
    for label,keys in declared_entities(c):
        cc,ee,xx,tt = ([b[k] for k in keys] for b in (c,e,x,t))
        core = all(g['core'] for g in tt)
        q,mat,bank = overlap_summaries(label,xx,ee,cc,core)
        out['overlap_levels'] += q
        out['overlap_matched'] += mat
        out['shuffle_audit'] += bank
        out['bump_matched'].append(bump_accuracy(label,ee,cc))
        acc,con,curv,wins = empirical_accuracy(label,ee)
        out['accuracy'] += acc; out['paired_accuracy'] += con; out['curvature_interaction'] += curv; out['selection'] += wins
        sup,br,exp = case_summaries(label,cc,ee,tt)
        out['support'] += sup; out['bracket'] += br; out['exposure'] += exp
    a.out.mkdir(parents=True,exist_ok=True)
    for k,data in out.items():
        pd.DataFrame(data).to_csv(a.out/(k+'.csv'),index=False,float_format='%.15g')
    for g in t.values():
        write_json(a.out/('topology_'+g['graph']+'.json'),g)
    write_json(a.out/'aggregate_manifest.json',dict(graphs=len(t),fixed_graph_counts=counts,confirm_cases=sum(map(len,c.values())),
                confirm_estimates=sum(map(len,e.values())),confirm_cpu_s=sum(q['process_cpu_s'] for q in runs),
                confirm_shard_wall_s=sum(q['wall_s'] for q in runs),git_revisions=sorted({q['revision'] for q in runs}),
                confirm_run_code_hashes=runs[0]['file_sha256'],summary_files=sorted(path.name for path in a.out.glob('*.csv'))))
    print(f'{len(t)} graphs, {sum(map(len,c.values()))} confirmatory cases, {sum(map(len,e.values()))} estimate rows aggregated',flush=True)


if __name__=='__main__':
    main()
