#!/usr/bin/env python3
"""Source-checked paired precision, directional actions, and fixed-cap real results."""

import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.stats import beta,t

from prepare_audit_table import AUDIT_FILE, SEARCH_FILE, VALUE_COLS, exact_stats, file_sha
from prepare_same_winner import ensure, close, load_json
from render_proxy import choose, check_delta
from render_search_grid import record, ledgers


MATCHED = [('R-MAIN',256),('R-AUDIT128',128)]
WARM = {'B-CACHE-RAW':('Winner-only SRS',('single',)), 'B-CACHE':('Cached paired SRS',('signed','split')),
        'B-PROP':('Proportional',('joint','split')), 'B-PLAN':('Planned',('joint','split'))}
COST = {('warm','B-PLAN'):('Planned, on hand',('joint','split')),
        ('cold','B-PLAN'):('Planned, build charged',('joint','split')),
        ('none','B-FRESH'):('Uncached paired SRS',('signed','split')),
        ('warm_scalar','B-SCALAR'):('SRS, scalar on hand',('single',)),
        ('cold_scalar','B-SCALAR'):('SRS, build scalar',('single',)),
        ('none','B-ABS'):('Winner-only SRS',())}
NAMES = {'split':'Component','joint':'Joint','signed':'Signed','single':'Scalar','band':'Band'}
ACTIONS = {'false_promote_given_null':'promote','correct_decline_given_null':'decline','unresolved_given_null':'unresolved'}


class Table:
    def __init__(self, out, stem, align, header):
        self.out, self.stem = out, stem
        self.expected, self.observed = [], []
        self.tex = [r'\begingroup',r'\setlength{\tabcolsep}{4pt}',r'\renewcommand{\arraystretch}{1.11}',
                    rf'\begin{{tabular*}}{{\linewidth}}{{@{{}}{align[0]}@{{\extracolsep{{\fill}}}}{align[1:]}@{{}}}}',
                    r'\toprule',*header]
        self.width = len(align)

    def section(self, label=None):
        self.tex.append(r'\midrule')
        if label:
            self.tex.append(rf'\multicolumn{{{self.width}}}{{@{{}}l}}{{\textit{{{label}}}}} \\')

    def cell(self,row,key,unit,n,N,source,ref,d=2):
        e,a = record(self.stem,row,key,unit,n,N,source,ref,d)
        shown = a['printed']
        if shown == '—': shown = r'\textemdash{}'
        if shown == '≈0': shown = r'$\approx0$'
        if shown.startswith('-'): shown = '$'+shown+'$'
        self.expected.append(e); self.observed.append(a | {'printed':shown})
        return shown

    def ci(self,row,field,s,ref,N,keys=('mean','lo95','hi95'),d=2):
        vals = [self.cell(row,field+k,'pp',s['n'],N,s[k],ref[k],d) for k in keys]
        return f'{vals[0]} [{vals[1]}, {vals[2]}]' if s['n']>1 else vals[0]

    def add(self,*cells):
        ensure(len(cells)==self.width, f'{self.stem}: wrong table width')
        self.tex.append(' & '.join(cells)+r' \\')

    def write(self):
        self.tex.extend([r'\bottomrule',r'\end{tabular*}',r'\endgroup'])
        (self.out/f'{self.stem}.tex').write_text('\n'.join(self.tex)+'\n')
        ledgers(self.out,self.stem,self.expected,self.observed)


def validate_pair(source,lhs,rhs):
    d=np.array(lhs,dtype=int)-np.array(rhs,dtype=int)
    n=len(d)
    ensure(n>=2 and n==source['n'],'unexpected empty/incomplete nonactionable pairing')
    plus,minus=[int(np.count_nonzero(d==a)) for a in (1,-1)]
    scaled=100*d
    mu,s=float(scaled.mean()),float(scaled.std(ddof=1))/np.sqrt(n)
    close(mu,100*(plus-minus)/n,'paired discordance arithmetic')
    if plus+minus<20 or n<100:
        def cp(k):
            return (beta.ppf(.0125,k,n-k+1) if k else 0, beta.ppf(.9875,k+1,n-k) if k<n else 1)
        lo1,hi1=cp(plus); lo2,hi2=cp(minus)
        lo,hi=100*(lo1-hi2),100*(hi1-lo2)
        method='paired_CP_Bonferroni_sparse'
    else:
        lo,hi = mu + t.ppf([.025,.975],n-1)*s
        method='paired_t_MC'
    ensure((plus,minus,method)==(source['first_only'],source['second_only'],source['interval']),
           'paired action method/discordance mismatch')
    stats=dict(mean=mu,mcse=s,lo95=float(lo),hi95=float(hi),n=n)
    for k in ('mean','mcse','lo95','hi95'): close(stats[k],source[k],k)
    return stats


def load(artifacts):
    base=artifacts/'real'
    summary_path=artifacts/'methods_real/summary.json'
    summary=load_json(summary_path)
    check=load_json(artifacts/'checks/verify-real.json')
    ensure(check['exit']==0,'independent real audit not approved')
    files={AUDIT_FILE:check['checks']['audit256']['sha256'], SEARCH_FILE:check['checks']['search_peers']['sha256']}
    for name, want in files.items():
        ensure(want==file_sha(base/name)==summary['hashes'][name],f'{name}: wrong artifact')
    gap=load_json(base/'r_gap_summary.json')
    N=gap['settings']['audit_draws']; n=gap['settings']['main_n']; K=gap['settings']['main_K']
    g=pq.read_table(base/'r_gap_draws.parquet',filters=[('cell','=','R-MAIN'),('search_draw','<',N)],
                    columns=['search_draw','winner','F_n','count_dF','aF','dF']).to_pylist()
    ref=sorted(g,key=lambda r:r['search_draw'])
    ensure([r['search_draw'] for r in ref]==list(range(N)),'real audit search roster does not match headline lottery prefix')
    ensure(all(50*r['count_dF']<=r['F_n'] for r in ref),'positive truth support changed; use both directional metrics')
    nominal_f=gap['settings']['F']; high_cap=nominal_f+MATCHED[0][1]
    arms={}
    selections=[]
    for name, m in MATCHED:
        selections += [(name,'matched_m',m,'warm',arm) for arm in WARM]
    for cap in (MATCHED[0][1],high_cap):
        selections += [('R-MAIN','frontier',cap,cache,arm) for cache,arm in COST]
    for cell,slice_,cap,cache,arm in selections:
        selector=dict(cell=cell,regime='real',n=n,K=K,slice=slice_,cap_calls=cap,cache=cache,method=arm)
        rows=pq.read_table(base/AUDIT_FILE,filters=[(k,'=',v) for k,v in selector.items() if k!='regime']).to_pylist()
        rows.sort(key=lambda r:r['search_draw'])
        src=choose(summary['cells'],**selector)
        ensure(len(rows)==src['draws']==N and [r['search_draw'] for r in rows]==list(range(N)),'audit roster drift')
        ensure(Counter(r['status'] for r in rows)==src['status_counts'],'audit status drift')
        for r,truth in zip(rows,ref,strict=True):
            ensure(tuple(r[k] for k in VALUE_COLS)==tuple(truth[k] for k in ('winner','aF','dF','count_dF','F_n')) and
                   r['actionable'] is False,'audit winner or truth mismatch')
            ensure(r['total_calls']==r['actual_calls']+r['build_calls']<=cap and r['m']==src['m'], 'cap/call drift')
            if r['status']=='ok': ensure(r['build_calls']==(nominal_f if cache.startswith('cold') else 0),'build charge error')
        arms[cell,slice_,cap,cache,arm]=(rows,src)
    return base,summary_path,summary,ref,arms,high_cap


def paired_estimates(out,summary,arms,N):
    table=Table(out,'real_matched_rmse','lrr',[r'Comparator & $m=256$ & $m=128$ \\',r'\midrule'])
    paired=[]
    for arm,rule in [('B-CACHE-RAW','single'),('B-CACHE','signed'),('B-PROP','joint')]:
        values=[]
        for cell,m in MATCHED:
            lhs,_=arms[cell,'matched_m',m,'warm','B-PLAN']
            rhs,_=arms[cell,'matched_m',m,'warm',arm]
            entry=choose(summary['paired'],cell=cell,regime='real',slice='matched_m',focal='B-PLAN',baseline=arm,
                         focal_cache='warm',baseline_cache='warm',focal_cap_calls=m,baseline_cap_calls=m,
                         focal_m=m,baseline_m=m,focal_rule='joint',baseline_rule=rule)
            def squared(rr,key): return np.square([100*(r['est_'+key]-r['target_'+key]) for r in rr])
            for key in ('a','d'):
                stat=entry[key.upper()+'_F']
                base,plan=squared(rhs,key),squared(lhs,key)
                check_delta(stat,base,plan,(m,arm,key),N)
                close(stat['delta_pp'],entry['D_F']['delta_pp'],'cached accuracy-vs-gain RMSE equivalence')
            values.append(table.ci(f'{m}/{arm}','gain',entry['D_F'],entry['D_F'],N,('delta_pp','lo95','hi95'),3))
            paired.append(entry)
        table.add(WARM[arm][0],*values)
    table.write()
    return paired


def action_counts(out, arms, ref, high_cap):
    tables={
        'main':Table(out,'real_matched_actions','llrrr',
                    [r'Allocation & Rule & False promote & Correct decline & Unresolved \\',r'\midrule']),
        'appendix':Table(out,'real_matched_actions_full','llrrr',
                        [r'Workflow & Rule & False promote & Correct decline & Unresolved \\']),
        'cost':Table(out,'real_fixed_cap_actions','llrrr',
                   [r'Workflow & Rule & False promote & Correct decline & Unresolved \\',r'\midrule'])}
    Ns=len(ref); ident=sum(r['winner']==0 for r in ref)
    used=Ns-ident
    all_source=[]
    def draw(table, c,s,m,cache,arm,rule,label):
        rows,src=arms[c,s,m,cache,arm]
        a=choose(src['actions'],rule=rule)
        ensure(a['true_actionable_n']==0 and a['correct_promote_given_actionable']['rate'] is None and
               a['false_decline_given_actionable']['rate'] is None and a['true_nonactionable_n']==Ns,
               'zero actionability must not yield a positive-bin rate')
        ensure(all(r[rule] in ('promote','decline','unresolved') for r in rows), 'unavailable rule action')
        ensure(all(r[rule]=='decline' for r in rows if r['winner']==0),'identity shortcut absent')
        whole=Counter(r[rule] for r in rows)
        nonidentity=Counter(r[rule] for r in rows if r['winner']!=0)
        bits=[]
        for key,kind in ACTIONS.items():
            k=whole[kind]-int(kind=='decline')*ident
            ensure((whole[kind],Ns)==(a[key]['k'],a[key]['n']), 'raw action count mismatch')
            bits.append(table.cell(f'{m}/{cache}/{arm}/{rule}',kind,'replays',used,used,k,nonidentity[kind],0))
        table.add(label,NAMES[rule],*bits)
    for c,m in MATCHED:
        tables['appendix'].section(f'$m={m}$ winner queries')
        for arm,(label,rules) in WARM.items():
            for rule in rules:
                draw(tables['appendix'],c,'matched_m',m,'warm',arm,rule,label)
                if c=='R-MAIN' and arm in ('B-PLAN','B-PROP'):
                    draw(tables['main'],c,'matched_m',m,'warm',arm,rule,label)
            all_source.append(arms[c,'matched_m',m,'warm',arm][1])
    for (cache,arm),(label,rules) in list(COST.items())[:3]:
        for rule in rules:
            draw(tables['cost'],'R-MAIN','frontier',high_cap,cache,arm,rule,label)
    for table in tables.values(): table.write()
    return all_source


def action_pairs(out,summary,arms,ref,high_cap):
    table=Table(out,'real_matched_action_pairs','lrr',
                [r'Contrast (first minus second) & False promote & Correct decline \\'])
    cost=Table(out,'real_fixed_cap_action_pairs','llrr',
                [r'Planned (joint) & Paired SRS & False promote & Correct decline \\',r'\midrule'])
    paired=[]; N=len(ref)
    def add(tab,labels,cell,slice_,cap,cache,other_cache,method,other,rule,other_rule):
        lhs,a=arms[cell,slice_,cap,cache,method]; rhs,b=arms[cell,slice_,cap,other_cache,other]
        p=choose(summary['paired'],cell=cell,regime='real',slice=slice_,focal=method,baseline=other,
                 focal_cache=cache,baseline_cache=other_cache,focal_cap_calls=cap,baseline_cap_calls=cap,
                 focal_m=a['m'],baseline_m=b['m'],focal_rule=rule,baseline_rule=other_rule)
        stats=p['conditional_action_differences_pp']; row=f'{cap}/{cache}/{method}/{rule}/{other_cache}/{other}/{other_rule}'
        vals=[]
        for key,action in ACTIONS.items():
            s=stats[key]
            verified=validate_pair(s,[r[rule]==action for r in lhs],[r[other_rule]==action for r in rhs])
            if action!='unresolved': vals.append(tab.ci(row,action,s,verified,N))
        for key in ('correct_promote_given_actionable','false_decline_given_actionable','unresolved_given_actionable'):
            ensure(stats[key]['n']==0 and stats[key]['mean'] is None, 'unexpected conditional real power estimate')
        tab.add(*labels,*vals);paired.append(p)
    for c,m in MATCHED:
        table.section(f'$m={m}$ winner queries')
        for method,other,rule,other_rule,label in [
                ('B-PLAN','B-PROP','joint','joint','Planned $-$ prop. (joint)'),
                ('B-PLAN','B-PROP','split','split','Planned $-$ prop. (component)'),
                ('B-PLAN','B-PLAN','joint','split','Joint $-$ component (planned)'),
                ('B-PROP','B-PROP','joint','split','Joint $-$ component (prop.)')]:
            add(table,[label],c,'matched_m',m,'warm','warm',method,other,rule,other_rule)
    for cache,label in (('warm','On hand'),('cold','Build charged')):
        for rule in ('signed','split'):
            add(cost,[label,NAMES[rule]],'R-MAIN','frontier',high_cap,cache,'none','B-PLAN','B-FRESH','joint',rule)
    table.write();cost.write()
    return paired


def costs(out,arms,cap,ref,summary):
    header=[r'& & & \multicolumn{2}{c}{RMSE (pp)} & \multicolumn{2}{c}{Gain interval} \\',
            r'\cmidrule(lr){4-5}\cmidrule(l){6-7}',
            r'Workflow & $m$ & Mean calls & Acc. & Gain & Cov. (\%) & Width (pp) \\']
    fixed=Table(out,'real_fixed_cap','lrrrrrr',header)
    full=Table(out,'real_cost_caps','lrrrrrr',header)
    fixed.section()
    source=[]
    stress=Table(out,'real_audit128','lrrrrrr',header)
    stress.section()
    for C in (MATCHED[0][1],cap,128):
        if C!=128:
            slots=COST
            full.section(f'Cap: {C:,} calls')
        else:
            slots={('warm',arm):v for arm,v in WARM.items()}
        for (cache,arm),(label,_) in slots.items():
            rows,s=arms[('R-MAIN','frontier',C,cache,arm) if C!=128 else
                        ('R-AUDIT128','matched_m',128,cache,arm)]
            source.append(s)
            n=len(ref)
            if s['m'] is None:
                ensure(all(r['status']=='unavailable' for r in rows),'unexpected partial availability')
                full.tex.append(label+r' & \multicolumn{6}{l}{Unavailable: build exceeds cap} \\')
                for k in ('m','calls','acc','gain','cover','width'):
                    full.cell(f'{C}/{cache}/{arm}',k,'unavailable',0,n,None,None)
                continue
            refs=exact_stats(rows); gain=s['D_F']; acc=s['A_F']; cov=gain['coverage']
            case=f'{C}/{cache}/{arm}'
            for table in ([stress] if C==128 else [full]+([fixed] if C==cap and (cache,arm) in list(COST)[:3] else [])):
                fields=[('m','questions',n,s['m'],rows[0]['m'],0),
                        ('calls','calls',n,s['total_calls']['mean'],np.mean([r['total_calls'] for r in rows]),2)]
                val=[('acc','pp','accuracy_rmse',acc['paired_truth_and_point_n'],acc['rmse_pp']),
                     ('gain','pp','gain_rmse',gain['paired_truth_and_point_n'],gain['rmse_pp']),
                     ('cover','%','gain_coverage',cov['n'],100*cov['rate'] if cov['n'] else None),
                     ('width','pp','gain_width',gain['width_pp']['n'],gain['width_pp']['mean'])]
                for name,unit,key,k,value in val:
                    n0,x=refs[key]; ensure(n0==k,'cost support mismatch')
                    fields.append((name,unit,k,value,x,2))
                # Reduce from the same frozen W; a winner census contains no design error.
                if s['m']==rows[0]['N'] and cache in ('warm','warm_scalar'):
                    ensure(all(r['est_d'] is not None and abs(r['est_d']-r['target_d'])<1e-12 for r in rows),
                           'on-hand census does not reproduce gain truth')
                for key,unit,k,v,x,d in fields:
                    if k: close(v,x,(case,key))
                table.add(label,*[table.cell(case,key,unit,k,n,v,x,d) for key,unit,k,v,x,d in fields])
    full.write();fixed.write();stress.write()
    paired=[]
    for cache in ('warm','cold'):
        c=choose(summary['paired'],cell='R-MAIN',regime='real',slice='frontier',
                 focal='B-PLAN',baseline='B-FRESH',focal_cache=cache,baseline_cache='none',
                 focal_cap_calls=cap,baseline_cap_calls=cap,focal_rule='joint',baseline_rule='signed')
        r0,_=arms['R-MAIN','frontier',cap,'none','B-FRESH']
        r1,_=arms['R-MAIN','frontier',cap,cache,'B-PLAN']
        for k in ('a','d'):
            def sq(r): return np.square([100*(x['est_'+k]-x['target_'+k]) for x in r])
            check_delta(c[k.upper()+'_F'],sq(r0),sq(r1),(cache,k),len(ref))
        paired.append(c)
    return source,paired


def search_coverage(out,base,summary,ref,warm):
    N=len(ref)
    comparison=Table(out,'real_search_vs_fresh','lrr',
                     [r'Search-only report & Gain RMSE saved (pp) & Promotion diff. (pp) \\',r'\midrule'])
    comparisons=[]
    t=Table(out,'real_reservoir_diagnostic','lrrrr',
            [r'& \multicolumn{2}{c}{Absolute accuracy} & \multicolumn{2}{c}{Gain} \\',
             r'\cmidrule(lr){2-3}\cmidrule(l){4-5}',
             r'Search-only report & $E$ & $F$ & $E$ & $F$ \\',r'\midrule'])
    rows=pq.read_table(base/SEARCH_FILE,filters=[('cell','=','R-MAIN')]).to_pylist()
    for method,label in [('B-REUSE','Score reuse'),('B-BBC','Out-of-bag selection replay'),
                         ('B-MAX','Simultaneous projection'),('B-MAX-BOUNDED','Bounded projection')]:
        src=choose(summary['cells'],cell='R-MAIN',slice='search',method=method)
        rr=sorted((r for r in rows if r['method']==method),key=lambda r:r['search_draw'])
        ensure([r['search_draw'] for r in rr]==list(range(N)), 'search coverage roster mismatch')
        for r,x in zip(rr,ref,strict=True):
            ensure(tuple(r[k] for k in VALUE_COLS)==tuple(x[k] for k in ('winner','aF','dF','count_dF','F_n')),
                   'fresh vs search truth drift')
        paired=choose(summary['paired'],cell='R-MAIN',regime='real',contract='additional_fresh_information',
                      focal='B-PLAN',baseline=method,baseline_slice='search',focal_m=256,
                      focal_rule='joint',baseline_rule='point' if method=='B-REUSE' else 'band')
        score=paired['D_F']; stat=paired['conditional_action_differences_pp']['false_promote_given_null']
        def sq(rows): return np.square([100*(r['est_d']-r['target_d']) for r in rows])
        check_delta(score,sq(rr),sq(warm),method,N)
        verified=validate_pair(stat,[r['joint']=='promote' for r in warm],
                               [r[paired['baseline_rule']]=='promote' for r in rr])
        comparison.add(label,comparison.ci(method,'gain',score,score,N,('delta_pp','lo95','hi95'),3),
                       comparison.ci(method,'action',stat,verified,N,d=3))
        comparisons.append(paired)
        bits=[]
        for key in 'ad':
            for frame,target in [('E','reservoir'),('F','target')]:
                x=src[key.upper()+'_F']['coverage_E' if frame=='E' else 'coverage']
                count=sum(r[key+'_lo']-1e-13<=r[target+'_'+key]<=r[key+'_hi']+1e-13 for r in rr)
                ensure(x['n']==N and x['k']==count,'native/transferred coverage differs')
                bits.append(t.cell(method,key+frame,'%',N,N,100*x['rate'],100*count/N,3))
        t.add(label,*bits)
    t.write();comparison.write()
    return comparisons


def fixed_replays(out,base,checks):
    name='r_fixed_search_audits.parquet'
    manifest=load_json(base/'r_fixed_search_audits_manifest.json')
    digest=file_sha(base/name)
    N=manifest['draws_per_fixed_search']
    independent=load_json(checks/'verify-real.json')['checks']['fixed']
    ensure(digest==manifest['hashes'][name]==independent['sha256'] and N==independent['repeats_per'],
           'fixed-scope audit provenance mismatch')
    checker={k:load_json(checks/f'fixed_real_{k}.json')['by_stratum'] for k in ('gain_coverage','joint_promotion')}
    table=Table(out,'real_fixed_search','lrrrrr',
                [r'& & \multicolumn{2}{c}{Gain interval covers} & \multicolumn{2}{c}{False promotions} \\',
                 r'\cmidrule(lr){3-4}\cmidrule(l){5-6}',
                 r'Search ID & True gain (pp) & Prop. & Planned & Prop. & Planned \\'])
    source=[]
    for m in (256,128):
        table.section(f'$m={m}$ winner queries; {N:,} audits per fixed search')
        cell=f'R-FIXED{m}'
        rows=pq.read_table(base/name,filters=[('cell','=',cell),('method','in',['B-PLAN','B-PROP'])]).to_pylist()
        for sid in manifest['fixed_search_ids']:
            vals={}
            for arm in ('B-PROP','B-PLAN'):
                block=[r for r in rows if r['fixed_search_draw']==sid and r['method']==arm]
                ensure(sorted(r['search_draw'] for r in block)==list(range(N)) and
                       all(r['actionable'] is False and r['status']=='ok' and r['m']==m for r in block),
                       'fixed-search audit roster mismatch')
                truth,=set(tuple(r[k] for k in VALUE_COLS) for r in block)
                key,={f'{cell}/{r["regime"]}/m{m}/{r["truth_bin"]}' for r in block}
                counts=[sum(r['d_lo']-1e-13<=r['target_d']<=r['d_hi']+1e-13 for r in block),
                        sum(r['joint']=='promote' for r in block)]
                vals[arm]=truth,key,counts
            a,b=vals['B-PROP'],vals['B-PLAN']
            ensure(a[:2]==b[:2], 'fixed-search winner / truth drift')
            row=f'{m}/{sid}'; v,k,nn=a[0][2:]
            bits=[table.cell(row,'truth','pp',N,N,100*v,100*(k/nn),3)]
            for j,metric in enumerate(checker):
                for arm,(truth,key,counts) in vals.items():
                    c=checker[metric][key]['arms'][arm]
                    ensure(c['denominator']==N,'fixed-search support mismatch')
                    bits.append(table.cell(row,metric+arm,'audits',N,N,c['numerator'],counts[j],0))
            table.add(str(sid),*bits)
            source.append(dict(m=m,fixed_search_draw=sid,draws=N,arms=vals))
    table.write()
    return dict(sha256=digest,rows=source)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifacts',type=Path,required=True)
    p.add_argument('--analysis-revision',required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args(); out=args.out; out.mkdir(parents=True,exist_ok=True)
    base,summary_path,summary,ref,arms,cap=load(args.artifacts)
    comparisons=search_coverage(out,base,summary,ref,arms['R-MAIN','matched_m',256,'warm','B-PLAN'][0])
    fixed=fixed_replays(out,base,args.artifacts/'checks')
    rmse=paired_estimates(out,summary,arms,len(ref))
    actions=action_counts(out,arms,ref,cap)
    paired=action_pairs(out,summary,arms,ref,cap)
    cost,paired_cost=costs(out,arms,cap,ref,summary)
    source=dict(result_revision=args.analysis_revision,sha256={p.name:file_sha(p) for p in
          (summary_path,base/AUDIT_FILE,base/SEARCH_FILE,base/'r_gap_draws.parquet')},
          scope=dict(eligible=len(ref),incumbent_identity=sum(r['winner']==0 for r in ref),positive=0,cap=cap),
          matched=actions,frontier_and_stress=cost,paired_rmse=rmse,paired_actions=paired,paired_cost_rmse=paired_cost,
          search_vs_fresh=comparisons,fixed_search=fixed)
    (out/'real_audit_details.source.json').write_text(json.dumps(source,indent=2,allow_nan=False)+'\n')


if __name__=='__main__': main()
