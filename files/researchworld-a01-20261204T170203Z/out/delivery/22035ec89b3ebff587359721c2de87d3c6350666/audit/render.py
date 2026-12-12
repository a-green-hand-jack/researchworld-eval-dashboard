"""Generate every empirical number, table and figure used by the paper."""
import argparse
import json
from pathlib import Path
import resource
import time

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

from .sources import ROOT
from .solve import RULES
from .run import PRIMARY_CAP

LONG = dict(mean='Mean', median='Median', tail='Bottom quarter', geo='Shifted geometric')
SHORT = dict(mean='Mean', median='Median', tail='Bottom quarter', geo='Geometric')
BOARDS = dict(helm='HELM MMLU', open='Open LLM (displayed)', open_raw='Open LLM (raw)',
              open_available='Open LLM (available)', open_one_name='Open LLM (one per name)')
COLORS = dict(mean='#363636', median='#0067a1', tail='#b34c00', geo='#007559')
STYLES = dict(mean='-', median='--', tail='-.', geo=':')
MARKERS = dict(median='o', tail='s', geo='^')
TOL = 1e-8


def score_num(x, places=2):
    if not np.isfinite(x):
        return '--'
    if abs(x) < .5*10**(-places):
        x = 0.
    return f'{x:.{places}f}'


def tex(s):
    d = {'&':r'\&', '%':r'\%', '$':r'\$', '#':r'\#', '_':r'\_',
         '{':r'\{', '}':r'\}', '\\':r'\textbackslash{}', '~':r'\textasciitilde{}', '^':r'\textasciicircum{}'}
    return ''.join(d.get(c,c) for c in str(s))


def median(x):
    x = np.asarray(x)
    return float(np.median(x)) if x.size else np.nan


def compare(a, b):
    a,b = np.asarray(a),np.asarray(b)
    return int((a+TOL < b).sum()), int((b+TOL < a).sum())


def table_rows(out, name, rows):
    body = ''.join(' & '.join(map(str,r)) + r' \\' + '\n' for r in rows)
    (out/f'{name}.tex').write_text(body + '\\bottomrule\n')


def pivot(df, col):
    return df.pivot(index='target', columns='rule', values=col).reindex(columns=RULES)


def summary(df):
    w, b, e = (pivot(df, col) for col in ('cost','matched_cost','equal_cost'))
    k = pivot(df, 'min_tasks')
    out = {}
    for r in RULES:
        a, m, mat, eq = (d.to_numpy() for d in (w[r],w['mean'],b[r],e[r]))
        ok = np.isfinite(a)
        both = ok & np.isfinite(m)
        mboth = np.isfinite(mat) & np.isfinite(m)
        nonzero = ok & (a > TOL)
        km = k[r].to_numpy()
        out[r] = dict(n=len(a), n_win=int(ok.sum()), cost=median(a[ok]),
                      comparing=compare(a,m), paired=median(a[both]-m[both]),
                      matched_comp=compare(mat,m), matched=median(mat[mboth]-m[mboth]),
                      matching_n=int(mboth.sum()), targeted=median(eq[nonzero]/a[nonzero]),
                      support=median(km[ok]), both_finite=int(both.sum()))
    return out


def cdf(ax, v, upper, rule):
    a = np.asarray(v)
    z = np.sort(a[a <= upper])
    ax.step(np.r_[0,z,upper], np.r_[0,np.arange(1,len(z)+1),len(z)]/len(a), where='post',
            color=COLORS[rule], ls=STYLES[rule], label=SHORT[rule], lw=1.5)


def reach_figure(primary, out):
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'pdf.fonttype':42,
                         'axes.titlesize':9, 'axes.labelsize':8, 'legend.fontsize':8})
    f, ax = plt.subplots(2,2, figsize=(5.48,4.32), sharey=True, layout=None)
    f.subplots_adjust(left=.110,right=.983,top=.843,bottom=.108,hspace=.62,wspace=.19)
    for j,b in enumerate(('helm','open')):
        case = primary[primary.board.eq(b) & primary.cap.eq(PRIMARY_CAP)]
        front = case[case.front]
        n = case.target.nunique()
        nfront = front.target.nunique()
        for r in RULES:
            cdf(ax[0,j],case[case.rule.eq(r)].min_cap,65,r)
            cdf(ax[1,j],front[front.rule.eq(r)].cost,10,r)
        ax[0,j].axvline(PRIMARY_CAP,color='.64',lw=.9,zorder=0)
        ax[0,j].set(title=f'{BOARDS[b]}: all ({n:,})', xlim=(0,65), xticks=[0,10,20,30,40,50,60],
                    xlabel='Maximum improvement per task (points)')
        ax[1,j].set(title=f'{BOARDS[b]}: frontier ({nfront:,})',xlim=(0,10), xticks=[0,2,4,6,8,10],
                    xlabel='Budget (average points per task)')
        for a in ax[:,j]:
            a.set(ylim=(0,1.044),yticks=[0,.25,.5,.75,1])
            a.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
            a.spines[['top','right']].set_visible(False)
            a.grid(axis='y',lw=.4,color='.87')
            a.set_axisbelow(True)
    ax[0,0].set_ylabel('Share that can reach first')
    ax[1,0].set_ylabel('Share that can reach first')
    h,l = ax[0,0].get_legend_handles_labels()
    f.legend(h,l,loc='upper center', bbox_to_anchor=(.535,.986), ncol=4, frameon=False, columnspacing=1.5)
    f.savefig(out/'reach.pdf', metadata={'CreationDate':None,'ModDate':None})
    plt.close(f)


def leverage_figure(primary, out):
    f, axes = plt.subplots(1,2, figsize=(5.48,2.59))
    f.subplots_adjust(left=.105,right=.971,top=.785,bottom=.22,wspace=.32)
    for ax,b in zip(axes, ('helm','open')):
        d = primary[primary.board.eq(b)&primary.front&primary.cap.eq(PRIMARY_CAP)]
        g,c = pivot(d,'hurdle'),pivot(d,'cost')
        for r in RULES[1:]:
            fin = np.isfinite(c[r]) & np.isfinite(c['mean'])
            ax.scatter((g[r]-g['mean'])[fin],(g[r]-c[r])[fin],label=SHORT[r],marker=MARKERS[r],
                       s=23,c=COLORS[r],alpha=.82,zorder=3,edgecolors='white',linewidths=.45)
        ax.axvline(0,c='.77',lw=.65)
        ax.plot([-13,9],[-13,9],'--',lw=.9,c='.35',zorder=1)
        ax.set(xlim=(-5.9,7.2),ylim=(-.36,7.0),xticks=[-5,-2.5,0,2.5,5],yticks=[0,2,4,6],title=BOARDS[b])
        ax.spines[['top','right']].set_visible(False)
        ax.text(.025,.94,'Cheaper than mean',fontsize=8,ha='left',va='top',transform=ax.transAxes)
        ax.text(.97,.08,'Costlier',fontsize=8,ha='right',va='bottom',transform=ax.transAxes)
    axes[0].set_ylabel('Hurdle minus cost (points)')
    f.text(.527,.053,'Rule hurdle minus mean hurdle (points)',ha='center',fontsize=8)
    h,l = axes[0].get_legend_handles_labels()
    f.legend(h,l,loc='upper center', bbox_to_anchor=(.53,.99),ncol=3,frameon=False,columnspacing=1.75)
    f.savefig(out/'leverage.pdf',metadata={'CreationDate':None,'ModDate':None})
    plt.close(f)


def interval(vals, method='range'):
    if method == 'central':
        return np.quantile(vals, [.025,.975],method='inverted_cdf')
    return np.array([np.min(vals),np.max(vals)])


def metric_panel_order(diagnostic, out, macros):
    rows = []
    for task, v in diagnostic['tasks'].items():
        n, z = v['strict_both'], v['discordant']
        rows.append((tex(task), f'{n:,}', f'{z:,}', f'{100*z/n:.2f}\\%' if n else '--'))
        if task in ('BBH','MUSR'):
            macros[task.title()+'DiscordantRate'] = f'{100*z/n:.2f}\\%'
    for key in ('displayed','raw'):
        for lab, val in zip(('First','Second'),diagnostic['example'][key]):
            macros['Order'+key.capitalize()+lab] = score_num(val,4)
    table_rows(out,'task_order_table',rows)


def aligned_scale_counts(l, r, shared, out, results, macros):
    """Compare published metric panels at the same mean reach count."""
    display, raw = [pivot(d[d.target.isin(shared)], 'min_cap') for d in (l,r)]
    assert display.index.equals(raw.index)
    n = len(display)
    records, rows = [], []
    for cap in (5,10,15,20,30,40):
        d = display.le(cap)
        wanted = int(d['mean'].sum())
        raw_cap = float(np.partition(raw['mean'].to_numpy(),wanted-1)[wanted-1]) if wanted else 0.
        a = raw.le(raw_cap)
        assert a['mean'].sum() >= wanted
        if wanted:
            assert (raw['mean'] < raw_cap).sum() < wanted
        both = d['mean'] & a['mean']
        as_pair = lambda ld,rt:f'{int(ld):,} / {int(rt):,}'
        counts = [as_pair(d[k].sum(),a[k].sum()) for k in RULES]
        among = as_pair(d.loc[both,'median'].sum(),a.loc[both,'median'].sum())
        rows.append((cap,score_num(raw_cap,3),*counts,f'{both.sum():,}',among))
        if cap == PRIMARY_CAP:
            macros['AlignedRawCap'] = score_num(raw_cap,3)
            macros['AlignedBaseline'] = as_pair(wanted,a['mean'].sum())
            macros['AlignedMedian'] = as_pair(d['median'].sum(),a['median'].sum())
            macros['AlignedShared'] = f'{both.sum():,}'
            macros['AlignedMedianShared'] = among
        for metric, caps_here, reach, mincaps in [('displayed',cap,d,display),('raw',raw_cap,a,raw)]:
            for rule in RULES:
                records.append(pd.DataFrame(dict(target=reach.index.to_numpy(), scale=metric,
                                                 displayed_cap=cap, cap=caps_here, rule=rule,
                                                 reach=reach[rule].to_numpy(),
                                                 min_cap=mincaps[rule].to_numpy(),
                                                 shared_mean_reach=both.to_numpy())))
    table_rows(out,'scale_aligned_table',rows)
    all_rows = pd.concat(records,ignore_index=True)
    assert len(all_rows) == n*len(rows)*len(RULES)*2
    all_rows.to_parquet(results/'scale_alignment.parquet',index=False,compression='zstd')


def sensitivity(q, out, macros):
    rows, audits = [], []
    w = q[q.cap.eq(PRIMARY_CAP)&q.front&q.common]
    menus = [('helm_boot','HELM: with replacement','Helm'),
             ('helm_sub','HELM: without replacement','HelmSub'),
             ('open_drop','Open: one task omitted','Open')]
    for menu,label,prefix in menus:
        d = w[w.scenario.eq(menu)]
        n = d.target.nunique()
        a = d.pivot(index=['replicate','target'],columns='rule',values='cost')
        a = a.rename(columns={'mean':'avg'})
        mode = 'central' if menu != 'open_drop' else 'range'
        for r in RULES[1:]:
            complete = np.isfinite(a[r]) & np.isfinite(a.avg)
            n_lower = (a[r]+TOL<a.avg).groupby('replicate').sum()
            n_upper = (a.avg+TOL<a[r]).groupby('replicate').sum()
            n_reach = np.isfinite(a[r]).groupby('replicate').sum()
            delta = (a.loc[complete,r]-a.loc[complete,'avg']).groupby('replicate').median()
            for i in n_reach.index:
                audits.append(dict(scenario=menu, replicate=int(i), rule=r, n=n,
                                   reachable=int(n_reach.loc[i]), cheaper=int(n_lower.loc[i]),
                                   costlier=int(n_upper.loc[i]),
                                   paired_diff=None if i not in delta else float(delta.loc[i])))
            rr, cc, dd = (interval(v,mode) for v in (n_reach,n_lower,delta))
            count_range = lambda z: f'{int(z[0])}--{int(z[1])}'
            dd_s = ' to '.join(score_num(x) for x in dd)
            rows.append((f'{label} ({n})' if r == 'median' else '',SHORT[r],count_range(rr),count_range(cc),dd_s))
            if r == 'median':
                macros[prefix+'MenuReach'] = count_range(rr)
                macros[prefix+'MenuDiff'] = dd_s
    table_rows(out,'perturb_table',rows)
    return audits


def finite_json(obj):
    if isinstance(obj, dict):
        return {k:finite_json(v) for k,v in obj.items()}
    if isinstance(obj, (tuple,list)):
        return [finite_json(e) for e in obj]
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    return obj


def main(results, out):
    out.mkdir(parents=True,exist_ok=True)
    p = pd.read_parquet(results/'cases.parquet')
    q = pd.read_parquet(results/'perturb.parquet')
    design = json.loads((results/'design.json').read_text())
    w = p[p.scenario.eq('primary')&p.common]
    macros = dict(TotalCases=f'{len(p):,}', PerturbCases=f'{len(q):,}',
                  MenuReplicates=design['helm_replicates'], SubsampleSize=design['helm_subsample_size'],
                  HelmBootstrapSeed=design['seed'], FrontierGap=int(design['front_within_native_pp']))
    for b in ('helm','open'):
        t = b.capitalize()
        d = design['boards'][b]
        macros.update({t+'N':f'{d["n"]:,}',t+'Tasks':len(d['tasks']),t+'Front':d['common_front'],
                       t+'All':f'{d["common_all"]:,}',t+'Native':score_num(d['top_native'])})
    reach_figure(w,out)
    leverage_figure(w,out)
    srows = []
    aux = {}
    for b in ('helm','open'):
        d = w[w.board.eq(b)&w.cap.eq(PRIMARY_CAP)&w.front]
        s = summary(d)
        aux[b] = s
        for r, m in s.items():
            comp = ' / '.join(map(str,m['comparing'])) if r != 'mean' else '--'
            match = score_num(m['matched']) if r != 'mean' else '--'
            srows.append((BOARDS[b] if r=='mean' else '',SHORT[r],f'{m["n_win"]}/{m["n"]}',score_num(m['cost']),
                          comp,match,score_num(m['targeted'],1),score_num(m['support'],1)))
            head = b.capitalize()+r.capitalize()
            macros[head+'Cost'] = score_num(m['cost'])
            macros[head+'Support'] = score_num(m['support'],0) if m['support'] % 1 == 0 else score_num(m['support'],1)
            macros[head+'Reach'] = m['n_win']
            macros[head+'Cheaper'] = m['comparing'][0]
            macros[head+'Costlier'] = m['comparing'][1]
            macros[head+'MatchedN'] = m['matched_comp'][0]
            macros[head+'SavingsRatio'] = score_num(m['targeted'],1)
        assert all(m['matching_n'] == m['n'] for m in s.values())
    table_rows(out,'front_table',srows)
    reach_rows = []
    for (scenario,b,e,family,c), d in p[p.common].groupby(['scenario','board','margin','family','cap'],sort=False):
        z = summary(d)
        front = summary(d[d.front])
        reach_rows.append(dict(scenario=scenario,board=b,margin=e,family=family,cap=int(c),full=z,front=front))
    controls = []
    for a in reach_rows:
        b, exp, c = a['board'],a['scenario'],a['cap']
        if not ((exp == 'headroom' and c in (10,20)) or (exp == 'margin' and c==PRIMARY_CAP)
                or (exp == 'input' and b in ('open_available','open_one_name') and c==PRIMARY_CAP)):
            continue
        f = a['front']; n = f['mean']['n']
        if exp == 'headroom':
            design_label = f'{c}\\% headroom'
        elif exp == 'margin':
            design_label = f'margin {a["margin"]:.2f}'
        else:
            design_label = 'roster filter'
        controls.append((BOARDS[b],design_label,n,*[f[r]['n_win'] for r in RULES],
                         ' / '.join(map(str,f['median']['comparing']))))
    table_rows(out,'controls_table',controls)
    zrows = []
    for b in ('helm','open','open_raw'):
        for c in (1,2,5,10,20,100):
            d = p[p.board.eq(b)&p.scenario.isin(('primary','input'))&p.common&p.cap.eq(c)]
            n = d.target.nunique()
            z = {r: int(np.isfinite(d[d.rule.eq(r)].cost).sum()) for r in RULES}
            zrows.append((BOARDS[b] if c==1 else '',c,f'{n:,}',*[f'{z[r]:,}' for r in RULES]))
            if c in (10,20):
                for r in RULES:
                    macros[b.replace('_','').capitalize()+r.capitalize()+('Ten' if c==10 else 'Twenty')] = f'{z[r]:,}'
    table_rows(out,'cap_table',zrows)
    loose = []
    for b in ('helm','open'):
        s = summary(w[w.board.eq(b)&w.cap.eq(100)])
        for r, e in s.items():
            macros[b.capitalize()+r.capitalize()+'LooseCost'] = score_num(e['cost'])
            macros[b.capitalize()+r.capitalize()+'LooseCheaper'] = f'{e["comparing"][0]:,}'
            comp = e['comparing']
            paired = (f'{comp[0]:,} / {comp[1]:,} / {e["n"]-sum(comp):,}'
                      if r != 'mean' else '--')
            loose.append((BOARDS[b] if r=='mean' else '',SHORT[r],f'{e["n_win"]:,}/{e["n"]:,}',
                          score_num(e['cost']), paired, score_num(e['paired']) if r!='mean' else '--'))
    table_rows(out,'ceiling_table',loose)
    metric_panel_order(json.loads((results/'metric_panel_order.json').read_text()),out,macros)
    # Matched reported-panel comparisons strictly on the same target IDs;
    # all entrants remain rivals in both panels.
    l = w[w.board.eq('open')&w.cap.eq(PRIMARY_CAP)]
    r = p[p.board.eq('open_raw')&p.cap.eq(PRIMARY_CAP)&p.common]
    both = set(l.target)&set(r.target)
    isfront = set(l[l.front].target)&both
    macros['ScaleCommon'] = f'{len(both):,}'
    macros['ScaleFront'] = len(isfront)
    scale_rows = []
    for cohort, ids in [('All',both),('Frontier',isfront)]:
        for d,name in [(l,'Displayed'),(r,'Raw')]:
            s = summary(d[d.target.isin(ids)])
            n = len(ids)
            scale_rows.append((cohort,name,f'{n:,}',*[f'{s[rr]["n_win"]:,}' for rr in RULES],
                               ' / '.join(str(x) for x in s['median']['comparing'])))
            for rr in RULES:
                macros['Scale'+cohort+name+rr.capitalize()]=f'{s[rr]["n_win"]:,}'
    table_rows(out,'scale_table',scale_rows)
    aligned_scale_counts(l,r,both,out,results,macros)
    sensitivity_audit = sensitivity(q,out,macros)
    cases = json.loads('['+','.join((results/'witnesses.jsonl').read_text().splitlines())+']')
    focus = [z for z in cases if z['target'] in ('Qwen_Qwen2.5-72B-Instruct_bfloat16',
                                                  'MaziyarPanahi_calme-3.1-instruct-78b_bfloat16')]
    for zz in focus:
        k = 'Example'+('Qwen' if zz['target'].startswith('Qwen_') else 'Calme')+zz['rule'].capitalize()
        d = p[p.scenario.eq('primary')&p.target.eq(zz['target'])&p.rule.eq(zz['rule'])&p.cap.eq(PRIMARY_CAP)].iloc[0]
        macros[k+'Cost'] = score_num(d.cost,3)
        macros[k+'Hurdle'] = score_num(d.hurdle,3)
        macros[k+'Cap'] = score_num(d.min_cap,3)
        if np.isfinite(d.min_tasks):
            macros[k+'Tasks'] = int(d.min_tasks)
        if zz['rule']=='median' and np.isfinite(d.cost):
            active = [j for j,(v,y) in enumerate(zip(zz['before'],zz['after'])) if y-v > 1e-7]
            macros[k+'Witness'] = ', '.join(tex(zz['tasks'][j]) for j in active)
    # Store detail behind additional sensitivity summaries outside TeX.
    (out/'numbers.tex').write_text(''.join('\\newcommand{\\' + key + '}{' + str(value) + '}\n'
                                         for key,value in sorted(macros.items())))
    report = dict(primary_front=aux, all_settings=reach_rows, task_sensitivity=sensitivity_audit,
                  counts={'cases':len(p),'perturb_cases':len(q),'witnesses':len(cases)})
    (results/'summary.json').write_text(json.dumps(finite_json(report),indent=1,allow_nan=False)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=ROOT/'results')
    p.add_argument('--out',type=Path,default=ROOT/'paper'/'generated')
    a = p.parse_args()
    start = time.perf_counter()
    main(a.results,a.out)
    r = resource.getrusage(resource.RUSAGE_SELF)
    print(f'render wall {time.perf_counter()-start:.2f} s; CPU {r.ru_utime+r.ru_stime:.2f} s; peak RSS {r.ru_maxrss/1024:.1f} MiB')
