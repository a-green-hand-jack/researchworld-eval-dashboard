"""Validate/reduce complete stage shards to machine-readable evidence for the report."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import shutil

import numpy as np
from scipy.stats import beta,spearmanr

from .audit import state
from .run import BASE,LARGE,anchors,budget_states,extended,joined,read,writer

TAG = ('sample','rep','variant','ridge','regime','mask')
PAIR = ('sample','rep','variant','ridge','mask','kind','model_i','model_j')
KEYS = {'panels':TAG,'leaders':TAG,'cases':TAG+('model_i','model_j'),
        'paired':PAIR,'noise':('regime','mask','k','rep'),'bootstrap':('regime','rep')}
NATIVE = {'arena','mt_human','mt_gpt4'}
MATCHED = {'matched_human','matched_gpt4'}


def key(row,names):
    return tuple(row.get(n) for n in names)


def write_csv(path,rows):
    assert rows, path
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with path.open('w',newline='',encoding='utf8') as f:
        w = csv.DictWriter(f,fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def stage_paths(root,mode):
    names = ['core']
    if mode in ('stochastic','full'):
        names.extend(['noise','bootstrap'])
    if mode=='full':
        names.extend(['panel-01','panel-25','panel-50','panel-75','question-00','question-25','question-50','question-75'])
    for n in names:
        d = root/n
        inf = json.loads((d/'run.json').read_text())
        assert inf['seed']==20261205 and not inf['development_mt_only']
        assert inf['stage']==n.split('-')[0]
        if n=='noise':
            assert inf['sim']==2000 and inf['regime'] is None
        if n=='bootstrap':
            assert inf['sim']==1000 and inf['regime'] is None
        yield n,d,inf


def check_case(case):
    L,U = case['L'],case['U']
    if case['resolution']=='baseline_unresolved':
        assert L is None and U is None and case['named_order'] not in ('positive','negative')
        return
    assert case['named_order'] in ('positive','negative') and case['gap']>case['gap_error']
    if case['resolution']=='unreachable':
        assert L is None and U is None
    else:
        assert L>=1 and (U is None or L<=U<=case['editable_rows'])
        assert (L==U)==case['resolution'].startswith('exact')
    cal = case['calibration']
    assert sum(x['new_profiles'] for x in cal)<=case['methods']['exact']['cap']
    for x in case['methods'].values():
        if x['U'] is None:
            assert x['witness'] is None
        else:
            w = x['witness']
            assert w['k']==x['U']==sum(t[2] for t in w['types'])
            assert w['gap'] < -w['gap_error']
        assert x['tested']==x['refits']+x['reused']
    assert case['audit_refits']==sum(x['refits'] for x in case['methods'].values())


def expected_panels(full):
    q = set()
    for ridge,variant in [(BASE,'primary'),(LARGE,'ridge_1')]:
        q |= {('native',0,variant,ridge,x,'all') for x in NATIVE}
        q |= {('panel',0,variant,ridge,x,m) for x in MATCHED for m in ('all','shared')}
    q |= {('panel',0,'exclude_inconsistent',BASE,x,m) for x in MATCHED for m in ('all','shared')}
    if full:
        q |= {(s,rep,'primary',BASE,x,m) for x in MATCHED for m in ('all','shared')
              for s,r in [('panel',range(1,100)),('question',range(1000))] for rep in r}
    return q


def diagnostic(case):
    attempts = case.get('calibration',[])
    methods = case.get('methods',{})
    return dict(
        exact_cap_hit=any(r['status']=='cap' for r in attempts),
        adaptive_cap_hit=methods.get('adaptive',{}).get('status')=='cap',
        exact_numeric_boundary=any(r['status']=='numeric_boundary' for r in attempts),
        any_numeric_ambiguity=(case['resolution']=='baseline_unresolved' or not case.get('q_fit_ok',True)
                               or any(x['sign']=='boundary' for x in case.get('boundary_profiles',[]))
                               or any(x['failed'] for x in methods.values())),
        static_tested=methods.get('static',{}).get('tested',0),
        static_refits=methods.get('static',{}).get('refits',0),
        adaptive_tested=methods.get('adaptive',{}).get('tested',0),
        adaptive_refits=methods.get('adaptive',{}).get('refits',0),
        exact_profiles=sum(r['new_profiles'] for r in attempts),
        exact_refits=methods.get('exact',{}).get('refits',0),
    )


def collect(root,out,mode):
    paths = list(stage_paths(root,mode))
    assert len({json.dumps(inf['source_sha256'],sort_keys=True) for _,_,inf in paths})==1, 'Mixed run code across shards.'
    shards = defaultdict(list)
    for name,p,inf in paths:
        for table in KEYS:
            if (p/f'{table}.jsonl.gz').exists():
                shards[table].append(p/f'{table}.jsonl.gz')
    expected = expected_panels(mode=='full')
    core,paired,noise,boot = defaultdict(list),[],defaultdict(list),defaultdict(list)
    observed,count,role_counts = {},Counter(),defaultdict(Counter)
    case_diags,leader_diags = {},defaultdict(Counter)
    side_payload,leader_l,leader_u,leader_rows,scores = {},{},{},{},{}
    for tab in ('panels','leaders','cases','paired','noise','bootstrap'):
        if tab not in shards:
            continue
        seen = set()
        with writer(out,tab) as emit:
            for p in shards[tab]:
                for row in read(p):
                    k = key(row,KEYS[tab])
                    assert k not in seen,(tab,k)
                    seen.add(k)
                    emit(row)
                    match tab:
                        case 'panels' | 'leaders' | 'cases':
                            pk = key(row,TAG)
                            assert pk in expected
                            if row['sample']=='native' or (row['sample']=='panel' and row['rep']==0):
                                core[tab].append(row)
                            if tab=='panels':
                                observed[pk] = (row['case_count'],set(row['scores']),row['fit_rows'],row['editable_rows'],row['leader'])
                                if row['regime']!='arena':
                                    assert row['case_count']==row['entrants']*(row['entrants']-1)//2
                                if row['regime'] in MATCHED:
                                    scores[pk] = row['scores']
                            if tab=='leaders':
                                leader_rows[pk] = (row['L'],row['U'],row['case_count'],row['leader'])
                                if row['regime'] in MATCHED:
                                    side_payload[k] = {a:row[a] for a in TAG+('fit_rows','editable_rows','L','U','resolution','leader')}
                            if tab=='cases':
                                n,m,N,M,leader = observed[pk]
                                assert row['model_i'] < row['model_j'] and {row['model_i'],row['model_j']}<=m
                                assert row['fit_rows']==N and row['editable_rows']==M
                                count[pk] += 1
                                role_counts[pk].update(row['roles'])
                                if 'leader' in row['roles']:
                                    assert leader in (row['model_i'],row['model_j'])
                                    if row['L'] is not None:
                                        leader_l[pk] = min(leader_l.get(pk,math.inf),row['L'])
                                    if row['U'] is not None:
                                        leader_u[pk] = min(leader_u.get(pk,math.inf),row['U'])
                                check_case(row)
                                if row['regime'] in MATCHED:
                                    side_payload[k] = {a:row[a] for a in TAG+('fit_rows','editable_rows',
                                                        'L','U','resolution','model_i','model_j','named_order')}
                                    d = diagnostic(row)
                                    case_diags[k] = d
                                    if 'leader' in row['roles']:
                                        for q,num in d.items():
                                            leader_diags[pk][q] = max(leader_diags[pk][q],num)
                        case 'paired':
                            diags,source = {},[]
                            for side in ('human','gpt4'):
                                pk = key(dict(row,regime=f'matched_{side}'),TAG)
                                if row['kind']=='named':
                                    pair_key=pk+(row['model_i'],row['model_j'])
                                    source.append(side_payload[pair_key])
                                    dd = case_diags[pair_key]
                                else:
                                    source.append(side_payload[pk])
                                    dd = dict(leader_diags[pk])
                                    if row[f'{side}_resolution']=='baseline_unresolved':
                                        dd['any_numeric_ambiguity'] = True
                                diags[side] = dd
                            assert source[0]['fit_rows']==source[1]['fit_rows']
                            if row['mask']=='shared':
                                assert source[0]['editable_rows']==source[1]['editable_rows']
                            assert joined(*source,row['kind'])==row,('paired rows failed read-back',k)
                            paired.append(dict(row,diagnostics=diags))
                        case 'noise':
                            noise[key(row,('regime','mask','k'))].append(row)
                        case 'bootstrap':
                            boot[row['regime']].append(row)
            if tab in ('panels','leaders'):
                assert seen==expected,(tab,expected-seen,seen-expected)
    for k in expected:
        n,roster,_,_,leader=observed[k]
        assert n==count[k] and role_counts[k]['adjacent']==len(roster)-1
        assert role_counts[k]['leader']==(0 if leader is None else len(roster)-1)
        assert role_counts[k]['named']==(0 if k[TAG.index('regime')]=='arena' else n)
        assert leader_rows[k]==(leader_l.get(k),leader_u.get(k),role_counts[k]['leader'],leader)
        if k in scores and k[-1]=='shared':
            all_k=k[:-1]+('all',)
            assert scores[k]==scores[all_k] and observed[k][2]==observed[all_k][2]
            assert observed[k][3]<=observed[all_k][3]
    match_keys = {(s,r,v,rr,m) for s,r,v,rr,x,m in expected if x=='matched_human'}
    pair_counts = Counter(key(x,('sample','rep','variant','ridge','mask')) for x in paired)
    assert set(pair_counts)==match_keys and set(pair_counts.values())=={16}
    for p in core['panels']:
        assert p['fit_rows']==p['ordinary_ties']+p['ties_inconsistent']+p['originally_decisive']
    shutil.copyfile(root/'core'/'inputs.json',out/'inputs.json')
    (out/'runs.json').write_text(json.dumps({n:q for n,p,q in paths},indent=2)+'\n')
    return core,paired,noise,boot


def states(core):
    flat = []
    for tab in ('leaders','cases'):
        for row in core[tab]:
            roles = ['leader_endpoint'] if tab=='leaders' else row['roles']
            for role in roles:
                base = dict({k:row[k] for k in TAG},role=role,
                            model_i=row.get('model_i'),model_j=row.get('model_j'),leader=row.get('leader'),
                            fit_rows=row['fit_rows'],editable_rows=row['editable_rows'],
                            L=row['L'],U=row['U'],resolution=row['resolution'])
                flat.extend(dict(base,**v) for v in budget_states(row))
    names = TAG+('role','family','anchor','k','fit_rows','editable_rows')
    acc = defaultdict(Counter)
    for r in flat:
        acc[key(r,names)][r['state']] += 1
    summary = [dict(zip(names,k),denominator=sum(v.values()),**{s:v[s] for s in ['witnessed_possible',
                'certified_impossible','unresolved','baseline_unresolved','undefined_denominator']}) for k,v in acc.items()]
    return flat,summary


def coverage(core):
    rows = defaultdict(list)
    names = TAG+('stratum',)
    for r in core['cases']:
        rows[key(r,names)].append(r)
    out,methods,geom = [],[],[]
    for k,cs in rows.items():
        levels = Counter(c['resolution'] for c in cs)
        known = [c for c in cs if 'methods' in c]
        checked = [x for c in known for x in c['calibration']]
        exact = [c for c in known if c['resolution'].startswith('exact')]
        small = [c for c in known if c['stratum']=='hard' and c['L_analytic'] is not None and
                 1<=c['L_analytic']-c['D']<=3]
        small_tried = [c['calibration'][0] for c in small if c['calibration']]
        out.append(dict(zip(names,k),cases=len(cs),**{p:levels[p] for p in (
            'baseline_unresolved','unreachable','open','interval','exact_direct','exact_twins',
            'exact_calibrated','exact_bracket')},any_calibration=sum(bool(c['calibration']) for c in known),
            cal_budget_attempts=len(checked),cal_caps=sum(x['status']=='cap' for x in checked),
            cal_numeric_boundaries=sum(x['status']=='numeric_boundary' for x in checked),
            cal_no_crossing=sum(x['status']=='no_crossing' for x in checked),
            cal_witness=sum(x['status']=='witness' for x in checked),
            cal_profiles=sum(x['new_profiles'] for x in checked),
            cal_tiebound_refits=sum(x['bound_refits'] for x in checked),
            hard_first_residual_le3_cases=len(small),hard_first_residual_le3_attempted=len(small_tried),
            hard_first_residual_le3_exhausted=sum(c['status']=='no_crossing' for c in small_tried),
            hard_first_residual_le3_cap=sum(c['status']=='cap' for c in small_tried),
            hard_first_residual_le3_witness=sum(c['status']=='witness' for c in small_tried),
            hard_first_residual_le3_numeric=sum(c['status']=='numeric_boundary' for c in small_tried),
            direct_screen_disagreements=sum((c['D']>=c['L_q']) != (c['D']>=c['L_analytic']) for c in known
                                            if c['L_analytic'] is not None),
            q_fit_failed=sum(not c['q_fit_ok'] for c in known),
            finite_width_n=sum(c['U'] is not None for c in known),
            **median_field('median_finite_width',[c['U']-c['L'] for c in known if c['U'] is not None]),
            refits=sum(c['audit_refits'] for c in known),seconds=sum(c['seconds'] for c in known)))
        for m in ('ridge','q','count','analytic'):
            ls=[c[f'L_{m}'] for c in known]
            methods.append(dict(zip(names,k),category='lower',method=m,cases=len(cs),eligible=len(known),
                                finite=sum(l is not None for l in ls),unreachable=sum(l is None for l in ls),
                                **median_field('median_finite_L',[l for l in ls if l is not None]),
                                exact_agreement=sum(c[f'L_{m}']==c['L'] for c in exact)))
        for m in ('direct','count','static','adaptive','exact'):
            vs=[c['methods'][m] for c in known]
            methods.append(dict(zip(names,k),category='witness',method=m,cases=len(cs),eligible=len(known),
                                finite=sum(v['U'] is not None for v in vs),tested=sum(v['tested'] for v in vs),
                                tested_cases=sum(v['tested']>0 for v in vs),refits=sum(v['refits'] for v in vs),
                                tested_max=max((v['tested'] for v in vs),default=0),
                                new_refits_max=max((v['refits'] for v in vs),default=0),
                                reused=sum(v['reused'] for v in vs),failed=sum(v['failed'] for v in vs),
                                boundary=sum(v['boundary'] for v in vs),seconds=sum(v['seconds'] for v in vs),
                                **median_field('median_finite_U',[v['U'] for v in vs if v['U'] is not None]),
                                exact_agreement=sum(c['methods'][m]['U']==c['U'] for c in exact),
                                exact_denominator=len(exact)))
        for field,f in [('gap',lambda c:c['gap']),('participation',lambda c:c['a_participation']+c['b_participation']),
                        ('local_newton',lambda c:c['local_newton'])]:
            a,b = [f(c) for c in exact],[c['L'] for c in exact]
            rho = float(spearmanr(a,b).statistic) if len(exact)>=3 and len(set(a))>1 and len(set(b))>1 else None
            geom.append(dict(zip(names,k),measure=field,paired_exact_n=len(exact),total_cases=len(cs),
                             spearman_on_exact_only=rho))
    return out,methods,geom


def median_field(name,x):
    return {name:float(np.median(x)) if x else None}


def quantiles(prefix,data):
    xs = sorted((math.inf if x=='+inf' else -math.inf if x=='-inf' else x) for x in data if x is not None)
    def q(p):
        if not xs:
            return None
        v = xs[max(0,math.ceil(p*len(xs))-1)]
        return '+inf' if v==math.inf else '-inf' if v==-math.inf else v
    return {f'{prefix}_{k}':v for k,v in [('n',len(xs)),('p025',q(.025)),('p50',q(.5)),('p975',q(.975))]}


def matched(paired):
    group = defaultdict(list)
    pg = defaultdict(Counter)
    fields = ('sample','variant','ridge','mask','kind','model_i','model_j','same_original_direction')
    anchor_fields = ('family','anchor')
    for r in paired:
        k = key(r,fields)
        group[k].append(r)
        ah = list(anchors(r['fit_rows'],r['human_editable_rows']))
        ag = list(anchors(r['fit_rows'],r['gpt4_editable_rows']))
        for h,g in zip(ah,ag):
            assert key(h,anchor_fields)==key(g,anchor_fields)
            hst = 'undefined_denominator' if h['k'] is None else state(r['human_L'],r['human_U'],r['human_resolution'],h['k'])
            gst = 'undefined_denominator' if g['k'] is None else state(r['gpt4_L'],r['gpt4_U'],r['gpt4_resolution'],g['k'])
            pg[k+key(h,anchor_fields)][(h['k']==g['k'],hst,gst)] += 1
    v = []
    for k,xs in group.items():
        sc = Counter(r['diff_sign'] for r in xs)
        a = dict(zip(fields,k),replicates=len(xs),
                 defined=len(xs)-sc['baseline_unresolved']-sc['undefined_infinite_difference_possible'],
                 strictly_sign_resolved=sc['human_larger']+sc['gpt4_larger'],
                 exact_profile_cap_per_contrast=64 if xs[0]['sample']=='question' else 512,
                 adaptive_evaluation_cap_per_contrast=64 if xs[0]['sample']=='question' else 192,
                 static_evaluation_cap_per_contrast=128 if xs[0]['sample']=='question' else 256,
                 **{q:sc[q] for q in ['human_larger','gpt4_larger','exact_equal',
                    'unresolved','undefined_infinite_difference_possible','baseline_unresolved']})
        if all('diagnostics' in r for r in xs):
            flags = ('exact_cap_hit','adaptive_cap_hit','exact_numeric_boundary','any_numeric_ambiguity')
            sizes = ('static_tested','static_refits','adaptive_tested','adaptive_refits','exact_profiles','exact_refits')
            for side in ('human','gpt4'):
                for f in flags:
                    a[f'{side}_{f}_draws'] = sum(bool(r['diagnostics'][side].get(f,0)) for r in xs)
                for f in sizes:
                    a[f'{side}_{f}_max'] = max(r['diagnostics'][side].get(f,0) for r in xs)
            for f in flags:
                a[f'either_{f}_draws'] = sum(any(r['diagnostics'][side].get(f,0) for side in ('human','gpt4'))
                                               for r in xs)
        for f in ['diff_L','diff_U','human_editable_rows','gpt4_editable_rows','fit_rows']:
            a.update(quantiles(f,[r[f] for r in xs]))
        for j,f in enumerate(['L','U']):
            for side in ['human','gpt4']:
                a.update(quantiles(f'{side}_{f}',[extended(r[f'{side}_L'],r[f'{side}_U'],r[f'{side}_resolution'])[j]
                                                  for r in xs]))
        v.append(a)
    st = [dict(zip(fields+anchor_fields,k),same_realized_budget=b,human_state=h,gpt4_state=g,count=n,
               denominator=sum(counts.values())) for k,counts in pg.items() for (b,h,g),n in counts.items()]
    return v,st


def cp(x,n,alpha=.025):
    # Two marginal 97.5% two-sided intervals produce a conservative 95% CI
    # when subtracted, by Bonferroni, for the difference of discordant rates.
    return (0. if x==0 else float(beta.ppf(alpha/2,x,n-x+1)),
            1. if x==n else float(beta.ppf(1-alpha/2,x+1,n-x)))


def compare_noise(core,noise):
    endpoints = [r for r in core['leaders'] if r['variant']=='primary']
    out,paired = [],[]
    checked = set()
    for base in endpoints:
        for k in sorted({v['k'] for v in anchors(base['fit_rows'],base['editable_rows'])
                         if v['family']!='editable_bps'}):
            key_ = (base['regime'],base['mask'],k)
            eligible = k<=base['editable_rows']
            draws = noise.get(key_,[])
            checked.add(key_)
            expected = 2000 if eligible and k>0 else 0
            assert len(draws)==expected and {r['rep'] for r in draws}==set(range(expected)), key_
            assert all(r['fit_rows']==base['fit_rows'] and r['editable_rows']==base['editable_rows'] for r in draws)
            counts = Counter(r['status'] for r in draws)
            wc = state(base['L'],base['U'],base['resolution'],k)
            assert not counts['crossed'] or wc!='certified_impossible', ('certification contradicts random witness',key_)
            known = counts['crossed']+counts['retained_strict']+counts['retained_tie_exact']
            unknown = expected-known
            if draws and base['leader'] is not None:
                p = counts['crossed']/expected
                p_hi = (counts['crossed']+unknown)/expected
                assert unknown==counts['boundary']+counts['fit_failed']
                lo,hi = cp(counts['crossed'],expected,alpha=.05)[0],cp(counts['crossed']+unknown,expected,alpha=.05)[1]
            elif k==0 and base['leader'] is not None:
                p=p_hi=lo=hi=0.
            else:
                p=p_hi=lo=hi=None
            out.append(dict(regime=key_[0],mask=key_[1],k=k,fit_rows=base['fit_rows'],
                            editable_rows=base['editable_rows'],random_feasible=eligible,draws=expected,
                            strict_crossings=counts['crossed'],strict_retention=counts['retained_strict'],
                            exact_retained_ties=counts['retained_tie_exact'],trials_resolved=known,
                            ambiguous_trials=unknown if base['leader'] is not None else None,
                            boundary=counts['boundary'],fit_failed=counts['fit_failed'],
                            baseline_unresolved=counts['baseline_unresolved'],
                            nonunique_refit=sum(r['refit_leader'] is None and r.get('fit_ok',r['status']!='fit_failed')
                                                for r in draws),
                            crossing_fraction_lower=p,crossing_fraction_upper=p_hi,
                            mc_lower95=lo,mc_upper95=hi,
                            worst_case_state=wc))
    assert set(noise)<=checked
    if noise:
        for _,_,k in sorted(x for x in noise if x[:2]==('matched_human','shared')):
            h,g=[sorted(noise[(s,'shared',k)],key=lambda r:r['rep']) for s in ('matched_human','matched_gpt4')]
            assert len(h)==len(g)==2000 and all(x['rep']==y['rep'] for x,y in zip(h,g))
            n=len(h)
            defs={'crossed':(1,1),'retained_strict':(0,0),'retained_tie_exact':(0,0)}
            defined = not any(x['status']=='baseline_unresolved' for x in h+g)
            bounds=np.array([(defs.get(x['status'],(0,1))[0]-defs.get(y['status'],(0,1))[1],
                              defs.get(x['status'],(0,1))[1]-defs.get(y['status'],(0,1))[0]) for x,y in zip(h,g)])
            lo,hi=bounds[:,0],bounds[:,1]
            n10=int(np.sum(lo==1)); n01=int(np.sum(hi==-1)); u10=int(np.sum(hi==1)); u01=int(np.sum(lo==-1))
            paired.append(dict(k=k,draws=n,baseline_defined=defined,
                               identified_discordant_human_only=n10 if defined else None,
                               identified_discordant_gpt4_only=n01 if defined else None,
                               possible_discordant_human_only=u10 if defined else None,
                               possible_discordant_gpt4_only=u01 if defined else None,
                               ambiguous_diff=int(np.sum(lo<hi)) if defined else None,
                               diff_fraction_lower=float(lo.mean()) if defined else None,
                               diff_fraction_upper=float(hi.mean()) if defined else None,
                               mc_lower95=cp(n10,n)[0]-cp(u01,n)[1] if defined else None,
                               mc_upper95=cp(u10,n)[1]-cp(n01,n)[0] if defined else None))
    return out,paired


def sampling(boot,core,question_panels):
    native = {r['regime']:r for r in core['leaders'] if r['sample']=='native' and r['variant']=='primary'}
    bins = defaultdict(list)
    for regime,rows in boot.items():
        assert len(rows)==1000 and {r['rep'] for r in rows}==set(range(1000))
        origin = native[regime]['leader']
        assert all(r['reference_leader']==origin for r in rows)
        for r in rows:
            bins[(regime,'native',r['unit'],'all',r['leader'],r['status'])].append(r)
    ref = {r['regime']:r['leader'] for r in core['leaders'] if r['sample']=='panel' and
           r['variant']=='primary' and r['mask']=='all'}
    for r in question_panels:
        leader = ref[r['regime']]
        vals = r['scores']
        status = ('baseline_unresolved' if leader is None else 'fit_failed' if not r['fit_ok'] else
                  'retained_strict' if r['leader']==leader else 'crossed' if
                  max(vals.values())-vals[leader]>r['fit_gap_error'] else 'boundary')
        bins[(r['regime'],'matched','question',r['mask'],r['leader'],status)].append(r)
    return [dict(regime=k[0],sample=k[1],unit=k[2],mask=k[3],leader=k[4],status=k[5],drawn=len(v),
                 **quantiles('fit_rows',[r['fit_rows'] for r in v])) for k,v in bins.items()]


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('--shards',type=Path,default=Path('work/full'))
    p.add_argument('--out',type=Path,default=Path('results'))
    p.add_argument('--mode',choices=['core','stochastic','full'],default='full')
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    assert not any(a.out.iterdir()), 'Choose an empty output directory (no stale exports).'
    core,paired,noise,boot=collect(a.shards,a.out,a.mode)
    case_states,state_counts=states(core)
    cover,methods,geometry=coverage(core)
    variation,paired_states=matched(paired)
    items = dict(case_states=case_states,state_counts=state_counts,coverage=cover,methods=methods,geometry=geometry,
                 matched_variation=variation,paired_state_counts=paired_states)
    if a.mode!='core':
        items['noise_summary'],items['noise_shared_delta']=compare_noise(core,noise)
        questions = [r for r in read(a.out/'panels.jsonl.gz') if r['sample']=='question']
        items['sampling_summary']=sampling(boot,core,questions)
    for n,r in items.items():
        write_csv(a.out/f'{n}.csv',r)
    artifacts={}
    for f in sorted(a.out.iterdir()):
        if f.is_file():
            with f.open('rb') as fd:
                artifacts[f.name]=hashlib.file_digest(fd,'sha256').hexdigest()
    (a.out/'manifest.json').write_text(json.dumps(dict(mode=a.mode,sha256=artifacts),indent=2)+'\n')
    print(json.dumps(dict(mode=a.mode,artifacts=len(artifacts),core_cases=len(core['cases']),paired_rows=len(paired)),indent=2))


if __name__=='__main__':
    main()
