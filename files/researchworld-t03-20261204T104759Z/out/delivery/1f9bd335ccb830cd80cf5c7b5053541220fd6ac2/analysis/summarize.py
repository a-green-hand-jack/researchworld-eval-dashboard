"""Rebuild analysis-owned results from completed per-case measured records only."""
import os
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'
import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from data import seed
from estimators import METHODS, PAIRS, PRECISION, cap
from inference import (EVAL, array, bstats, counts, cp, decision, difference, fields, interval,
                       matrix, mode, pair_events, ratio, resamples, useful)
from lock import accept, checksum, read, threshold
from models import MODELS
from study import ORACLE_ATOL, PROXY_SEEDS


KEYS = ['dataset','model','scale']
LABELS = {'always': 'Always display', 'split_half': 'Split-half agreement', 'contrast': 'Min. contrast (matched)',
          'contrast_65': 'Min. contrast (65% cal.)', 'raw_margin': 'Raw margin (matched)', 'max_se': 'Margin / max SE (matched)',
          'random': 'Random (matched)', 'gh_membership': 'Rank verification', 'gh_signed': 'Rank + sign screen'}


def one_shot(ev, meta, n, bs):
    f = matrix(ev,'failure_to_deliver',n)
    em = matrix(ev,'emittable',n)
    wrong = matrix(ev,'wrong_signed',n)
    n1 = np.ones(n)
    a, a0 = bstats(f)
    assert np.array_equal(f, (~em) | wrong)
    est = cp(a0,n)
    out = dict(meta, n_cases=n, eval_reps=len(EVAL), attempted=len(ev), nonemission=int((~em).sum()),
               wrong_signed=int(wrong.sum()), failures=int(f.sum()), dedicated_n=n, dedicated_failures=a0,
               dedicated_nonemission=int((~em[:,0]).sum()), dedicated_wrong_signed=int(wrong[:,0].sum()),
               decision_10=decision(est[1],est[2],.10), decision_05=decision(est[1],est[2],.05),
               decision_20=decision(est[1],est[2],.20))
    out.update(fields('dedicated_failure',est,'clopper_pearson'))
    pt, kind = interval(a,n1,bs,a0,n)
    out.update(fields('repeat_failure',pt,kind))
    for target, b in {'wrong_only': wrong, 'nonemission_rate': ~em, 'unsigned_failure': (~em)|matrix(ev,'wrong_unsigned',n),
                      'fail_tol_01': ~matrix(ev,'right_tol_01',n), 'fail_tol_05': ~matrix(ev,'right_tol_05',n),
                      'top1_signed_failure': ~matrix(ev,'top1_signed_correct',n)}.items():
        v, v0 = bstats(b)
        point, kind = interval(v,n1,bs,v0,n)
        out.update(fields(target,point,kind))
    for col in ('l1','norm_l1','linf','vector_l2','additivity_abs'):
        z = ev[col].dropna().to_numpy() if col in ev else np.array([])
        out.update({col+'_mean': float(z.mean()) if len(z) else np.nan, col+'_median': float(np.median(z)) if len(z) else np.nan,
                    col+'_max': float(z.max()) if len(z) else np.nan, col+'_n': len(z)})
    for col in ('estimate_boundary_tie','estimate_selected_zero'):
        out[col+'_n'] = int(ev[col].fillna(False).sum())
    return out


def two_run(ev, meta, n, bs, case):
    sign = array(ev.signed.to_numpy(),n)
    wrong = matrix(ev,'wrong_signed',n)
    agree = np.array([pair_events(s,w) for s,w in zip(sign,wrong)])
    a,w,a0,w0 = agree.T
    assert np.all((w<=a) & (w0<=a0))
    r = np.ones(n)
    z = dict(meta, n_cases=n, eval_runs=len(ev), all_distinct_pairs=int(n*len(EVAL)*(len(EVAL)-1)/2),
             agree_pairs=int(np.rint(a.sum()*len(EVAL)*(len(EVAL)-1)/2)),
             wrong_agree_pairs=int(np.rint(w.sum()*len(EVAL)*(len(EVAL)-1)/2)),
             agree_cases=int((a>0).sum()), wrong_agree_cases=int((w>0).sum()),
             dedicated_agree=int(a0.sum()), dedicated_wrong_agree=int(w0.sum()),
             dedicated_case_count=n)
    for name,x,y,u,v in [('agreement',a,r,a0,r),('wrong_agreement',w,r,w0,r),('right_agreement',a-w,r,a0-w0,r),
                         ('wrong_given_agree',w,a,w0,a0)]:
        est, method = interval(x,y,bs,u.sum(),v.sum())
        z.update(fields(name,est,method))
        z.update(fields('dedicated_'+name,cp(u.sum(),v.sum()),'clopper_pearson'))
    case_data = [dict(meta,case=j,agreement=x,wrong_agreement=y,dedicated_agree=bool(aa),dedicated_wrong_agree=bool(ww))
                 for j,(x,y,aa,ww) in zip(case,agree)]
    return z, case_data


def modality(ev, pr, cases, meta, n):
    em = matrix(ev,'emittable',n)
    ev_signed = array(ev.signed.to_numpy(),n)
    ev_unsigned = array(ev.unsigned.to_numpy(),n)
    if 'gh_membership' in ev:
        gh = matrix(ev,'gh_membership',n) & em
    else:
        gh = np.zeros_like(em)
    pr_signed = array(pr.signed.to_numpy(),n,len(PROXY_SEEDS))
    pr_unsigned = array(pr.unsigned.to_numpy(),n,len(PROXY_SEEDS))
    ref_s, ref_u = cases.exact_signed.to_numpy(), cases.exact_unsigned.to_numpy()
    summary, case_rows = [], []
    proxy_out = {}
    for label, x, y, ref in [('signed',pr_signed,ev_signed,ref_s),('unsigned',pr_unsigned,ev_unsigned,ref_u)]:
        v = [mode(row) for row in x]
        exists = np.array([r[0] is not None for r in v])
        modes = [r[0] for r in v]
        tie = np.array([r[1] for r in v])
        votes = np.array([r[2] for r in v])
        mode_wrong = np.array([(k is not None) and (k != tuple(r)) for k,r in zip(modes,ref)])
        right = np.array([[(k is not None) and (j is not None) and (tuple(j)==k) for j in row] for k,row in zip(modes,y)])
        proxy_out[label] = dict(modes=modes,exists=exists,tie=tie,votes=votes,mode_wrong=mode_wrong)
        if not np.any(exists):
            continue
        error = ~right
        exact = matrix(ev,'wrong_'+label,n)
        pairs = [('signed_displays',em,em)] if label=='signed' else [
                 ('verified_unsigned_risk',gh,gh),('verified_unsigned_joint',gh,np.ones_like(gh))]
        if label=='unsigned' and meta['method'] != 'antithetic':
            # Do not imply a missing verifier has zero wrong-and-verified loss.
            pairs = []
        boot = resamples(int(exists.sum()), meta['dataset'], (meta['model'],meta['scale'],meta['p'],'mode'))
        for metric, num_mask, den_mask in pairs:
            x1, x2, den = (error & num_mask)[exists], (exact & num_mask)[exists], den_mask[exists]
            v1,k1 = bstats(x1)
            v2,k2 = bstats(x2)
            denv,n0 = bstats(den)
            est, meth = difference(v1,denv,v2,denv,boot,k1,n0,k2,n0)
            pt1,meth1 = interval(v1,denv,boot,k1,n0)
            pt2,meth2 = interval(v2,denv,boot,k2,n0)
            support = dict(n_cases=n, vote_valid_cases=int(exists.sum()), proxy_no_vote_cases=int((~exists).sum()),
                           tied_mode_cases=int(tie.sum()), mode_wrong_cases=int(mode_wrong.sum()),
                           vote_min=int(votes[exists].min()), vote_max=int(votes.max()),
                           eval_attempts=int(exists.sum()*len(EVAL)), verified_or_emitted=int(num_mask[exists].sum()),
                           denominator=int(den.sum()), wrong_vs_proxy=int(x1.sum()), wrong_vs_exact=int(x2.sum()),
                           dedicated_denominator=n0, dedicated_proxy_wrong=k1, dedicated_exact_wrong=k2)
            summary.append(dict(meta,metric=metric,**support,**fields('delta',est,meth),
                                **fields('proxy_risk',pt1,meth1),**fields('exact_risk',pt2,meth2)))
    for i,j in enumerate(cases.case):
        case_rows.append(dict(meta,case=j,**{f'{k}_{field}': arr[i] for k,data in proxy_out.items() for field,arr in data.items()}))
    return summary, case_rows


def policy_stats(ev, meta, n, bs, rules, curve_levels):
    em = ev.emittable.to_numpy()
    acceptances = dict(always=em, split_half=em & ev.split_half.fillna(False).to_numpy(dtype=bool),
                       gh_membership=em & ev.gh_membership.fillna(False).to_numpy(dtype=bool),
                       gh_signed=em & ev.gh_signed.fillna(False).to_numpy(dtype=bool))
    for pol, rule in rules['rules'].items():
        column = 'contrast' if pol=='contrast_65' else pol
        acceptances[pol] = accept(ev[column] if column != 'random' else None, em, ev.case, ev.repeat, pol,
                                  meta['dataset'], meta['model'], meta['p'], rule)
    attempted = np.ones(n)
    wrong = matrix(ev,'wrong_signed',n)
    unsigned = matrix(ev,'wrong_unsigned',n)
    base = dict(meta, n_cases=n, attempted=len(ev), independent_attempted=n, case_reps=len(EVAL))
    points, contr, curves, decisions = [], [], [], ev[['case','repeat']].copy()
    cache = {}
    for pol, mask in acceptances.items():
        acc = array(mask,n)
        err = acc & wrong
        uerr = acc & unsigned
        a,a0 = bstats(acc)
        w,w0 = bstats(err)
        u,u0 = bstats(uerr)
        cov, risk = cp(a0,n), cp(w0,a0)
        z = dict(base, policy=pol, accepted=counts(acc), wrong=counts(err), wrong_unsigned=counts(uerr),
                 accepted_cases=int((a>0).sum()), cases_with_wrong=int((w>0).sum()),
                 independent_accepted=a0, independent_wrong=w0, independent_wrong_unsigned=u0,
                 decision=useful(cov,risk),
                 unavailable_requests=int((~em).sum()), deliberate_abstentions=int(np.sum(em & ~mask)))
        z.update(fields('dedicated_coverage',cov,'clopper_pearson'))
        z.update(fields('dedicated_risk',risk,'clopper_pearson' if a0 else 'undefined_zero_acceptance'))
        z.update(fields('dedicated_unsigned_risk',cp(u0,a0),'clopper_pearson' if a0 else 'undefined_zero_acceptance'))
        z.update(fields('dedicated_unsigned_joint',cp(u0,n),'clopper_pearson'))
        if pol in rules['rules']:
            rr = rules['rules'][pol]
            z.update(cal_expected_coverage=rr['calibrated_coverage'],cal_accepted=rr['calibration_realized_frozen_pass'],
                     threshold=rr['cut'],tie_accept_prob=rr['equal_accept_prob'],rule_kind=rr['rule'])
        elif pol=='split_half':
            z.update(cal_expected_coverage=rules['split_half_coverage'],cal_accepted=rules['split_half_passes'],rule_kind='native')
        else:
            z['rule_kind'] = 'native'
        for nm,num,den,k,m in [('coverage',a,attempted,a0,n),('risk',w,a,w0,a0),('unsigned_risk',u,a,u0,a0),
                               ('unsigned_joint',u,attempted,u0,n),('signed_joint',w,attempted,w0,n)]:
            est, method = interval(num,den,bs,k,m)
            z.update(fields(nm,est,method))
        cache[pol] = (a,w,a0,w0)
        points.append(z)
        decisions[pol] = mask
    for pol in ('contrast','raw_margin','max_se','random','gh_membership','gh_signed','contrast_65'):
        a,w,a0,w0 = cache[pol]
        b,v,b0,v0 = cache['split_half']
        coverage, c_kind = difference(a,attempted,b,attempted,bs,a0,n,b0,n)
        risk, r_kind = difference(w,a,v,b,bs,w0,a0,v0,b0)
        verdict = 'not_demonstrated'
        if coverage[1]>=-.05 and coverage[2]<=.05:
            verdict = 'lower_risk_comparable_coverage' if risk[2]<0 else (
                      'higher_risk_comparable_coverage' if risk[1]>0 else 'comparable_coverage_risk_unresolved')
        elif coverage[1]>.05 or coverage[2]<-.05:
            verdict = 'different_coverage'
        contr.append(dict(base,policy=pol,reference_policy='split_half',result=verdict,
                          **fields('coverage_delta',coverage,c_kind),**fields('risk_delta',risk,r_kind)))
    for pol in ('contrast','raw_margin','max_se'):
        for target in (0.,*curve_levels,1.):
            rule = threshold(ev[pol],len(ev),target)
            mask = accept(ev[pol],em,ev.case,ev.repeat,pol+'_curve',meta['dataset'],meta['model'],meta['p'],rule)
            ac = array(mask,n)
            er = ac & wrong
            a,a0 = bstats(ac)
            w,w0 = bstats(er)
            curves.append(dict(base,policy=pol,descriptive_target=target,
                               accepted=int(ac.sum()),wrong=int(er.sum()),coverage=ac.mean(),risk=ratio(w,a)))
    for key in ['dataset','model','scale','method','p']:
        decisions[key] = meta[key]
    return points, contr, curves, decisions


def costs(all_runs, meta):
    ans = dict(meta, uncached_requests=len(all_runs), failed=int((~all_runs.emittable).sum()))
    for field in ('wall_ms','cpu_ms','predictor_rows','unique_masks','endpoint_rows','unused_booked_masks',
                  'reused_mask_requests','active_fields','endpoint_ms','all_gates_ms'):
        if field not in all_runs:
            continue
        x = all_runs[field].dropna()
        if len(x):
            ans.update({field+'_mean': x.mean(),field+'_min':x.min(),field+'_max':x.max(),
                        field+'_p50':x.quantile(.5),field+'_p95':x.quantile(.95)})
    if 'all_gates_ms' in all_runs and all_runs['all_gates_ms'].notna().any():
        x = all_runs.wall_ms-all_runs.all_gates_ms
        ans.update(base_wall_ms_p50=x.quantile(.5),base_wall_ms_p95=x.quantile(.95))
    if 'design_rank' in all_runs:
        ans['leverage_design_rank_min'] = all_runs.design_rank.min()
    return ans


def mechanism(ev, cs, meta, cuts):
    n = len(cs)
    qs = np.array(cuts)
    bins = np.searchsorted(qs, cs.true_margin.to_numpy(), side='right')
    f = matrix(ev,'failure_to_deliver',n)
    mstar = cs.true_margin.to_numpy()
    v = array(ev.linf.to_numpy(),n)
    # Diagnostic theorem is strict in exact arithmetic; subtract extra room for
    # rounding to score quantum and oracle precision when asserting empirically.
    satisfies = np.isfinite(v) & ((v+2*PRECISION) < mstar[:,None])
    assert not np.any(satisfies & f)
    out = []
    for b in range(4):
        here = bins == b
        bad = f[here,:]
        value = v[here,:]
        yes = satisfies[here,:]
        z = dict(meta, bin=b+1, margin_low=-np.inf if b==0 else qs[b-1],
                 margin_high=np.inf if b==3 else qs[b], n_cases=int(here.sum()), n_runs=bad.size,
                 sufficient_condition_cases=int(yes.any(axis=1).sum()), sufficient_condition_runs=int(yes.sum()),
                 exact_boundary_tie_cases=int(cs.textbook_tie_abs_1e12[here].sum()),
                 exact_selected_zero_cases=int(cs.selected_zero[here].sum()))
        if bad.size:
            z.update(failure=bad.mean(), linf_median=float(np.nanmedian(value)), margin_median=np.median(mstar[here]),
                     **fields('dedicated_failure',cp(bad[:,0].sum(),len(bad)),'clopper_pearson'))
        out.append(z)
    return out


def same_fit(raw, pr, raw_cs, pr_cs):
    r = raw[(raw.method=='antithetic') & (raw.p==8) & raw.repeat.isin(EVAL) & raw.case.isin(pr.case)].sort_values(['case','repeat'])
    z = pr[pr.repeat.isin(EVAL)].sort_values(['case','repeat'])
    assert np.array_equal(r.case,z.case) and np.array_equal(r.seed,z.seed) and np.array_equal(r.unique_masks,z.unique_masks)
    nc = z.case.nunique()
    a = matrix(r,'failure_to_deliver',nc)
    b = matrix(z,'failure_to_deliver',nc)
    ca,ka = bstats(a)
    cb,kb = bstats(b)
    bs = resamples(nc,'acs','score_scale')
    one = np.ones(nc)
    r0 = raw_cs.set_index('case').loc[sorted(set(z.case))]
    p0 = pr_cs.set_index('case').loc[r0.index]
    changed = np.array([not np.array_equal(i,j) for i,j in zip(r0.exact_signed,p0.exact_signed)])
    tst = cp(changed.sum(),nc)
    d = dict(dataset='acs',model='boost',raw_scale='raw_margin',alternative_scale='probability',p=8,method='antithetic',
             n_paired_cases=nc,n_eval_runs=len(z),changed_oracle_signed=int(changed.sum()),
             raw_exact_margin_median=float(np.median(r0.true_margin)),prob_exact_margin_median=float(np.median(p0.true_margin)))
    for nm,v,m in [('raw_fail',ca,ka),('prob_fail',cb,kb)]:
        pt, how = interval(v,one,bs,m,nc)
        d.update(fields(nm,pt,how))
        d.update(fields('dedicated_'+nm,cp(m,nc),'clopper_pearson'))
    dif, how = difference(cb,one,ca,one,bs,kb,nc,ka,nc)
    d.update(fields('prob_minus_raw_failure',dif,how))
    d.update(fields('oracle_change_rate',tst,'clopper_pearson'))
    return d


def model_summary(root, stem, tb, cs, mi):
    co = mi['data']['counts']
    p = mi['performance']
    model = mi['model']
    eval_scale = cs.scale.iloc[0]
    other = cs.groupby('reference_route').size().to_dict()
    assert len(other) == 1
    run = mi['study_run_seconds']
    return {'dataset': cs.dataset.iloc[0], 'model': cs.model.iloc[0], 'scale': eval_scale,
            'd': len(mi['data']['fields']), 'fit': co['fit'], 'calibration': co['cal'], 'test': len(cs),
            'test_independent_units': len(set(cs.unit)), 'background': co['background'],
            'positive_label': mi['data']['positive_class'], 'threshold': model['decision_threshold'],
            'test_positive_fraction': p['positive_fraction'], 'test_auroc': p['auroc'],
            'test_balanced_accuracy': p['balanced_accuracy'], 'exact_route': next(iter(other)),
            'tolerance_scale': model['tolerance_scale'], 'fit_seconds': model['fit_seconds_including_preprocess'],
            'oracle_structure_setup_seconds': model['oracle_structure_setup_seconds'],
            'compute_cpu_seconds': run['cpu_seconds_compute_and_io'],
            'sum_shard_wall_seconds': run['wall_seconds_compute_and_io'],
            'sampler_runs': len(tb), 'max_oracle_efficiency_abs': cs.additivity_abs.max(),
            'max_grouped_exhaustive_abs': cs.grouped_leaf_coordinate_max_abs.max() if 'grouped_leaf_coordinate_max_abs' in cs else np.nan,
            'numeric_ties_n': cs.textbook_tie_abs_1e12.sum(), 'float_exact_ties_n': cs.binary_float_exact_tie.sum(),
            'reference_validation_window_cases': (cs.true_margin <= ORACLE_ATOL).sum(),
            'selected_zero_n': cs.selected_zero.sum(), 'near_boundary_within_01_n': (cs.boundary_mag_gap <= .01*model['tolerance_scale']).sum(),
            'near_boundary_within_05_n': (cs.boundary_mag_gap <= .05*model['tolerance_scale']).sum(),
            'normalized_l1_undefined_runs': int((tb.emittable & tb.norm_l1.isna()).sum())}


def estimator_contrasts(evv, key, n, bs):
    rows = []
    one = np.ones(n)
    methods = list(evv)
    for method in ('kernel_default','kernel_wls','leverage_fixed'):
        if method not in methods:
            continue
        aa = matrix(evv[method],'failure_to_deliver',n)
        a,k = bstats(aa)
        targets = ['antithetic'] + (['kernel_default'] if method == 'kernel_wls' else [])
        for target in targets:
            bb = matrix(evv[target],'failure_to_deliver',n)
            b,j = bstats(bb)
            value, meth = difference(a,one,b,one,bs,k,n,j,n)
            rows.append(dict(key,method=method,reference=target,paired_cases=n,**fields('failure_delta',value,meth)))
    return rows


def summarize(raw_root, out, proto, cells=None):
    out.mkdir(parents=True,exist_ok=True)
    z = read(proto)
    cal = read(raw_root/'calibration_lock.json')
    assert cal['experiment_lock_sha256'] == checksum(proto)
    assert tuple(z['eval_seeds']) == EVAL
    assert tuple(z['proxy_seeds']) == PROXY_SEEDS
    prob = 'acs_boost_probability'
    crossed = [f'{d}_{m}' for d in MODELS for m in MODELS[d]]
    deriv = out/'per_case'
    deriv.mkdir(exist_ok=True)
    outrows = defaultdict(list)
    same = {}
    for stem in (*crossed,prob):
        if cells is not None and stem not in cells:
            continue
        tb = pd.read_parquet(raw_root/'test'/f'{stem}_runs.parquet').sort_values(['case','p','method','repeat'])
        cs = pd.read_parquet(raw_root/'test'/f'{stem}_case.parquet').sort_values('case').reset_index(drop=True)
        mi = read(raw_root/'test'/f'{stem}_model.json')
        assert mi['study_lock_sha256'] == checksum(proto)
        n = len(cs)
        assert len(set(cs.case)) == len(set(cs.unit)) == n
        dataset,model,scale = (cs[k].iloc[0] for k in KEYS)
        assert n == (128 if stem==prob else z['cohorts'][dataset]['counts']['test'])
        d = len(z['cohorts'][dataset]['fields'])
        expect = len(METHODS)*len(PAIRS) if stem!=prob else 1
        assert len(tb) == expect*n*(len(EVAL)+len(PROXY_SEEDS)) == mi['total_requests']
        assert ((tb.unique_masks <= tb.booked_masks) & (tb.predictor_rows >= tb.endpoint_rows)).all()
        assert not tb.duplicated(['case','method','p','repeat']).any()
        outrows['models'].append(model_summary(raw_root,stem,tb,cs,mi))
        label = dict(zip(KEYS,(dataset,model,scale)))
        ref_stats = {**label,'n_cases':len(cs),'primary_route':cs.reference_route.iloc[0],
                     'primary_rows_p50':cs.predictor_rows.median(),'primary_ms_p50':cs.wall_ms.quantile(.5),
                     'primary_ms_p95':cs.wall_ms.quantile(.95),'coordinate_max_abs_grouped':np.nan,
                     'primary_black_box_masks': ((1<<d) if cs.reference_route.iloc[0]=='exhaustive' else np.nan)}
        if 'grouped_leaf_ms' in cs:
            ref_stats.update(grouped_ms_p50=cs.grouped_leaf_ms.quantile(.5),grouped_ms_p95=cs.grouped_leaf_ms.quantile(.95),
                             coordinate_max_abs_grouped=cs.grouped_leaf_coordinate_max_abs.max())
        outrows['oracle_cost'].append(ref_stats)
        bs = resamples(n,dataset,(model,scale,'main'),z['cutoffs']['bootstrap_case_replicates'])
        agreement_cases, mode_cases, policy_decisions = [], [], []
        if stem in ('acs_boost',prob):
            same[stem] = (tb,cs)
        if stem != prob:
            dbl = pd.read_parquet(raw_root/'test'/f'{stem}_double_timing.parquet')
            assert len(dbl) == 32*len(PAIRS)*2
            for (p,shared),a in dbl.groupby(['p','endpoints_shared']):
                bb = dbl[(dbl.p==p) & (~dbl.endpoints_shared)].sort_values('case')
                aa = a.sort_values('case')
                assert np.array_equal(aa.agrees,bb.agrees) and np.all(bb.predictor_rows.to_numpy()-aa.predictor_rows.to_numpy() == int(shared)*33)
                outrows['double_cost'].append(dict(label,p=p,endpoints_shared=shared,n_cases=len(a),booked_masks=int(a.booked_masks.iloc[0]),
                                                   rows_p50=a.predictor_rows.quantile(.5), rows_p95=a.predictor_rows.quantile(.95),
                                                   wall_ms_p50=a.wall_ms.quantile(.5),wall_ms_p95=a.wall_ms.quantile(.95)))
        for p, g in tb.groupby('p'):
            byr = {}
            for method,w in g.groupby('method'):
                meta = dict(label,method=method,p=p,booked_masks=cap(d,p))
                assert w.booked_masks.eq(cap(d,p)).all()
                per_seed = w.repeat.to_numpy().reshape(n,-1)
                assert np.all(per_seed == np.array(PROXY_SEEDS+EVAL))
                ev = w[w.repeat.isin(EVAL)]
                pr = w[w.repeat.isin(PROXY_SEEDS)]
                assert np.array_equal(ev.case.iloc[::len(EVAL)],cs.case)
                byr[method] = ev
                acc = one_shot(ev,meta,n,bs)
                co = costs(w,meta)
                outrows['accuracy'].append(acc)
                outrows['cost'].append(co)
                if z['latency_tier'][stem]['picked_p'][method]==p:
                    tier = z['latency_tier'][stem]
                    outrows['tier'].append(dict(meta,tier_ms=tier['tier_ms'],pilot_p95_ms=tier['pilot_uncached_p95_ms_by_method'][method][str(p)],
                                                realized_p95_ms=co['wall_ms_p95'],within_pilot_tier=co['wall_ms_p95'] <= tier['tier_ms'],
                                                **{k:vv for k,vv in acc.items() if k.startswith('dedicated_failure') or k.startswith('decision_')}))
                a, ac = two_run(ev,meta,n,bs,cs.case)
                outrows['agreement'].append(a)
                agreement_cases.extend(ac)
                a,m = modality(ev,pr,cs,meta,n)
                outrows['modal'].extend(a)
                mode_cases.extend(m)
                if stem != prob:
                    cc = cal['settings'][stem]
                    if method == 'antithetic':
                        po,cont,cur,dc = policy_stats(ev,meta,n,bs,cc['caps'][str(p)],z['cutoffs']['descriptive_curve_target_coverages'])
                        outrows['policy_points'].extend(po)
                        outrows['policy_contrasts'].extend(cont)
                        outrows['policy_curves'].extend(cur)
                        policy_decisions.append(dc)
                    outrows['mechanism'].extend(mechanism(ev,cs,meta,cc['oracle_margin_quartiles']))
                # Preserve warnings and exceptions individually in raw; here count their prevalence.
                notes = [(str(t), kind) for t, kind in zip(w.failure, np.where(w.emittable,'success','error')) if t]
                notes += [(str(msg),'warning') for msgs in w.warnings for msg in msgs]
                if notes:
                    for (msg,kind), num in pd.Series(notes).value_counts().items():
                        outrows['numerical_messages'].append(dict(meta,diagnostic=kind,message=msg,n=num))
            outrows['estimator_contrasts'].extend(estimator_contrasts(byr,dict(label,p=p,booked_masks=cap(d,p)),n,bs))
        pd.DataFrame(agreement_cases).to_parquet(deriv/f'{stem}_agreement.parquet',index=False,compression='zstd')
        pd.DataFrame(mode_cases).to_parquet(deriv/f'{stem}_mode.parquet',index=False,compression='zstd')
        if policy_decisions:
            pd.concat(policy_decisions,ignore_index=True).to_parquet(deriv/f'{stem}_policy_decisions.parquet',index=False,compression='zstd')
        print('Summarized',stem,len(tb),'measured requests',flush=True)
    if 'acs_boost' in same and prob in same:
        outrows['scale'] = [same_fit(same['acs_boost'][0],same[prob][0],same['acs_boost'][1],same[prob][1])]
    for table in (*outrows,):
        pd.DataFrame(outrows[table]).to_csv(out/f'{table}.csv',index=False)
    if 'numerical_messages' not in outrows:
        pd.DataFrame(columns=[*KEYS,'method','p','booked_masks','diagnostic','message','n']).to_csv(out/'numerical_messages.csv',index=False)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--raw',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--lock',type=Path,required=True)
    ap.add_argument('--cells',nargs='+',help='Selected completed cells for QA; omit for the full analysis')
    args = ap.parse_args()
    summarize(args.raw,args.out,args.lock,args.cells)
