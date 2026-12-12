"""Matched allocation-only exact variance effects and selected-panel support."""
from collections import Counter

import numpy as np

from dataio import rng
from scorestats import draw_averaged_contrast, mean_or_nan, perturbation_interval, ratio


def exact_comparison(by, method_a, method_b, group_index, weights, drop=''):
    """Apply linked weights to per-case exact variance differences (not realized risk)."""
    ng = len(group_index)
    ans, boot = {}, {}
    for bm, ps in by.items():
        gs, pe, dv, dg = [], [], [], []
        n, q = 0, 0
        for p in ps:
            ix = np.array([group_index[g] for g in p.group])
            ok = p.group != drop if drop else np.ones(len(ix),dtype=bool)
            pq = ok[p.ii] & ok[p.jj]
            aa,bb = ix[p.ii[pq]],ix[p.jj[pq]]
            gs.append(ix[ok])
            pe.append(np.minimum(aa,bb)*ng+np.maximum(aa,bb))
            dv.append((p.mechanism[method_a+'__score_variance']-p.mechanism[method_b+'__score_variance'])[ok])
            dg.append((p.mechanism[method_a+'__gap_variance']-p.mechanism[method_b+'__gap_variance'])[pq])
            n += int(ok.sum())
            q += int(pq.sum())
        if ps:
            gs, dv, dg = np.concatenate(gs), np.concatenate(dv), np.concatenate(dg)
            edges, inverse = np.unique(np.concatenate(pe),return_inverse=True)
            a,b = edges//ng,edges%ng
            ew = weights[:,a] * np.where(a==b,1.,weights[:,b])
            es = ratio(weights@np.bincount(gs,weights=dv,minlength=ng),weights@np.bincount(gs,minlength=ng))
            eg = ratio(ew@np.bincount(inverse,weights=dg,minlength=len(edges)),ew@np.bincount(inverse,minlength=len(edges)))
            point = 10_000*np.array([ratio(dv.sum(),n),ratio(dg.sum(),q)])
        else:
            es = eg = np.full(len(weights),np.nan)
            point = np.full(2,np.nan)
        boot[bm] = 10_000*np.stack([es,eg])
        ans[bm] = dict(point=point,n_rows=n,n_pairs=q,n_panels=len(ps))
    boot['MACRO'] = mean_or_nan(list(boot.values()),axis=0)
    ans['MACRO'] = dict(point=mean_or_nan([x['point'] for x in ans.values()],axis=0),
                        **{k:sum(x[k] for x in ans.values()) for k in ('n_rows','n_pairs','n_panels')})
    return ans,boot


def allocation_effects(by, draws, budget):
    """Publisher-only: all panels, panels with different counts, and delete largest."""
    counts = Counter(g for ps in by.values() for p in ps for g in p.group)
    group_index = {g:i for i,g in enumerate(sorted(counts))}
    largest = sorted(counts,key=lambda g:(-counts[g],g))[0]
    bootstrap = rng('cluster-weights','publisher-primary').exponential(size=(4000,len(counts)))
    for resolution,prefix in [('fine','audit_'),('coarse','audit_coarse_')]:
        ref = prefix+'joint'
        if ref not in next(iter(by.values()))[0].pred:
            continue
        for companion in ('score','prop'):
            alt = prefix+companion
            switch = {bm:[p for p in ps if p.design['audit_designs'][ref]['counts']!=p.design['audit_designs'][alt]['counts']]
                      for bm,ps in by.items()}
            use = [('all',by,''),('changed_only',switch,'')]
            if budget==32:
                use.append(('delete_largest',by,largest))
            for population,ps,drop in use:
                ans,boot = exact_comparison(ps,ref,alt,group_index,bootstrap,drop)
                macro, realized, _ = draw_averaged_contrast(ps,ref,alt,draws,drop=drop)
                realized['MACRO'] = macro
                for bm,x in ans.items():
                    interval = perturbation_interval(boot[bm],(.025,.975))
                    j = [p for fold,ls in switch.items() if bm in (fold,'MACRO') for p in ls]
                    changed_n = sum(int((p.group!=drop).sum()) if drop else len(p.target) for p in j)
                    changed_q = sum(int(((p.group[p.ii]!=drop)&(p.group[p.jj]!=drop)).sum()) if drop else p.n_pairs for p in j)
                    yield dict(regime='publisher',benchmark=bm,budget=budget,resolution=resolution,
                               method_a=ref,method_b=alt,population=population,excluded_publisher=drop,draws=draws,
                               delta_score_var_pp2=x['point'][0],lo_score_var_pp2=interval[0,0],hi_score_var_pp2=interval[0,1],
                               delta_gap_var_pp2=x['point'][1],lo_gap_var_pp2=interval[1,0],hi_gap_var_pp2=interval[1,1],
                               n_rows=x['n_rows'],n_pairs=x['n_pairs'],n_panels=x['n_panels'],n_changed_panels=len(j),
                               n_changed_rows=changed_n,n_changed_pairs=changed_q,delta_rmse_pp=realized[bm][0],
                               delta_near_error_pp=realized[bm][1])
