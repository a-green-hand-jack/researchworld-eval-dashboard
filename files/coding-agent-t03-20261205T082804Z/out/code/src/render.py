"""Render all paper tables, the dose plot, and computed text macros from summary.json."""
import argparse
import json
from pathlib import Path
import re

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

DNAME = {'german': 'German', 'acs': 'ACS', 'pima': 'Pima'}
MNAME = {'logistic': 'Logistic', 'forest': 'Forest'}
BUDGETS = [2, 8, 32, 128]
DASH = r'\textemdash{}'


def rate(v, delta=False, digits=1):
    if v is None:
        return DASH
    number = 100*v
    if number != 0 and abs(number) < .5*10**-digits:
        coeff, expo = f'{number:.1e}'.split('e')
        if delta and number > 0:
            coeff = '+'+coeff
        return rf'\ensuremath{{{coeff}\,\times\,10^{{{int(expo)}}}}}'
    if delta and number:
        return f'{number:+.{digits}f}'.replace('-', r'\ensuremath{-}')
    return f'{number:.{digits}f}'


def ci(x, delta=False, digits=1):
    if x['value'] is None:
        return DASH
    a = rate(x['value'],delta,digits)
    if x['lo'] is None:
        return a + r'$^{\dagger}$'
    return a + ' [' + rate(x['lo'],delta,digits) + ', ' + rate(x['hi'],delta,digits) + ']'


def span(values, digits=1):
    a, b = min(values), max(values)
    return rate(a,digits=digits)+'--'+rate(b,digits=digits)


def table(title, label, align, head, rows, wide=False, size=r'\scriptsize', sep=4, pos='t'):
    env='table*' if wide else 'table'
    return '\n'.join([rf'\begin{{{env}}}[{pos}]', r'\centering', rf'\caption{{{title}}}\label{{{label}}}',
                       size, rf'\setlength{{\tabcolsep}}{{{sep}pt}}', rf'\begin{{tabular}}{{{align}}}', r'\toprule',
                       head+r' \\', r'\midrule',
                       *[' & '.join(map(str, r))+r' \\' if r is not None else r'\midrule' for r in rows],
                       r'\bottomrule', r'\end{tabular}', rf'\end{{{env}}}', ''])


def dose_plot(rs, out):
    plt.rcParams.update({'font.family':'DejaVu Sans', 'font.size':8, 'pdf.fonttype':42,
                         'axes.spines.right':False,'axes.spines.top':False})
    fig, ax = plt.subplots(2,3, figsize=(6.75, 3.85), sharex=True, sharey=True)
    props = {'iid':('#8a4513','o',-.055), 'reverse':('#00639c','D',.055)}
    for j, data in enumerate(DNAME):
        for i, model in enumerate(MNAME):
            aa=ax[i,j]
            aa.set_title(f'{DNAME[data]} / {MNAME[model]}',fontsize=9)
            aa.axhline(90,color='0.38',ls='--',lw=.8)
            for meth, (c,m,dx) in props.items():
                z=[rs[data,model,meth,b]['joint'] for b in BUDGETS]
                xx=[q+dx for q in range(len(BUDGETS))]
                vals=[100*y['value'] if y['value'] is not None else float('nan') for y in z]
                aa.plot(xx,vals,marker=m,lw=1.15,color=c,ms=4)
                for a,v in zip(xx,z):
                    if v['lo'] is not None:
                        aa.vlines(a,100*v['lo'],100*v['hi'],color=c,lw=1.05)
                        for key in ('lo','hi'):
                            aa.hlines(100*v[key],a-.043,a+.043,color=c,lw=1.05)
            aa.set_xticks(range(len(BUDGETS)),list(map(str,BUDGETS)))
            aa.set_yticks([0,25,50,75,100])
            aa.set_xlim(-.23, 3.23); aa.set_ylim(-3,103)
            aa.set_axisbelow(True); aa.grid(axis='y',color='0.91',lw=.45)
            aa.tick_params(length=2)
            if j == 0:
                aa.set_ylabel('Joint pass (%)')
    handles = [Line2D([],[],color=c,lw=1.15,marker=m,ms=4) for c,m,_ in props.values()]+[Line2D([],[],color='0.38',ls='--',lw=.8)]
    fig.legend(handles,['IID','Reverse-paired','90% floor'],loc='lower center',bbox_to_anchor=(.5,.008),ncol=3,frameon=False)
    fig.supxlabel('Paths per single run',x=.53,y=.103,fontsize=8)
    fig.subplots_adjust(left=.09,right=.99,bottom=.19,top=.93,wspace=.18,hspace=.29)
    fig.savefig(out/'dose.pdf',metadata={'CreationDate':None,'ModDate':None})
    plt.close(fig)


def main():
    a=argparse.ArgumentParser()
    a.add_argument('summary',type=Path)
    a.add_argument('out',type=Path)
    cli=a.parse_args()
    s=json.loads(cli.summary.read_text())
    assert not s['launch']['pilot']
    out=cli.out
    out.mkdir(parents=True,exist_ok=True)
    rs={(z['data'],z['model'],z['method'],z['budget']):z for z in s['results']}
    cells=[(d,m) for d in DNAME for m in MNAME]
    nm=lambda d,m: DNAME[d]+' / '+MNAME[m]
    dose_plot(rs,out)
    rows=[]
    for d,m in cells:
        u,v=(rs[d,m,z,8] for z in ('iid','reverse'))
        rows.append([nm(d,m),u['eligible'],ci(u['joint']),ci(v['delta_vs_iid'],True),ci(u['gate_coverage']),
                     ci(u['gate_fail']),ci(u['gate_signed_fail']),ci(u['pooled_joint'])])
    main_fig = r'''\begin{figure*}[t]
\centering
\includegraphics[width=\textwidth]{generated/dose.pdf}
\caption{One-shot exact-reference joint pass rate by charged path budget. Each point averages the first stream of 32 trials per eligible held-out instance. Bars are pointwise 95\% instance-bootstrap intervals. The horizontal line is an illustrative certification floor, not a domain standard. Higher is better.}
\label{fig:dose}
\end{figure*}
'''
    main_tab = table(r'Focal operating points at $B=8$ paths per run, with $n$ exact-eligible instances per cell. Percentages (reverse minus IID in percentage points); pointwise 95\% instance-block intervals in brackets. The two-run agreement rule releases the first IID vector only when the valid signed lists match. Joint and signed-list failure are conditional on release; pooling averages the same two runs and is unconditional within eligibility.',
            'tab:focal','@{}lrllllll@{}',r'Cell & $n$ & IID joint & Reverse $-$ IID & Agree & Joint fail|agree & List fail|agree & Pool joint'.replace('|',r'$\mid$'),rows,True,sep=3)
    (out/'main_displays.tex').write_text(main_fig+main_tab)

    rows=[]
    for z in s['meta']:
        d,m=z['data'],z['model']
        rows.append([nm(d,m),z['n'],z['p'],z['positives'],z['train_n'],z['test_n'],
                     '%.3f'%z['auc'],'%.3f'%z['accuracy'],rs[d,m,'iid',8]['eligible']])
    setup=table(r'Benchmarks and frozen fits. $N_+$ is the count in the designated positive class after dataset filtering. ROC AUC and accuracy (cut at probability 0.5) use the entire held-out split, not just the audit. Eligible is a count out of 96 audit instances.',
         'tab:setup','lrrrrrrrr',r'Cell & $N$ & Fields & $N_+$ & Train & Holdout & ROC AUC & Accuracy & Eligible',rows,sep=7,pos='htbp')
    time_rows=[]
    for d,m in cells:
        for b in (8,128):
            u,v=(rs[d,m,z,b] for z in ('iid','reverse'))
            t=lambda z: f"{z['latency_ms']:.2f} / {z['time_p90_ms']:.2f}"
            time_rows.append([nm(d,m),b,u['coalitions'],u['rows'],t(u),t(v)])
    setup+=table(r'Charged model-query counts and measured single-thread latency on the specified host. Latencies (ms) are median / 90th percentile of 24 timings per cell, sampler and budget, across the first eight audit instances with three calls each. These are descriptive hardware timings, not service-level guarantees.',
            'tab:timings','lrrrrr',r'Cell & Paths & Coalitions & Synthetic rows & IID (ms) & Reverse (ms)',time_rows,sep=7,pos='htbp')
    (out/'setup_table.tex').write_text(setup)

    wall=sum(v['wall_seconds'] for v in s['meta'])
    cpu=sum(v['cpu_seconds'] for v in s['meta'])
    ex=sum(v['exact_wall_seconds'] for v in s['meta'])
    sa=sum(v['cached_sampling_wall_seconds'] for v in s['meta'])
    hardware=s['launch']['cpu_model']
    (out/'resources.tex').write_text(f'The six confirmation cells ran sequentially on an {hardware} CPU, one thread, using {wall:.0f} s summed cell wall time and {cpu:.0f} s process CPU time. The instrumented reference/case-construction stage used {ex:.1f} s wall time and cached path estimation used {sa:.1f} s. The summed cell time includes loading, fitting, reference, cached trials, uncached timing probes and recording case evidence, but not package installation, source data download, pilot, paper build or independent replay. Table~\\ref{{tab:timings}} reports the separate online timing probes.\n')

    all_rows=[]; gate_rows=[]; coupled=[]
    for ix,(d,m) in enumerate(cells):
        if ix:
            all_rows.append(None); gate_rows.append(None); coupled.append(None)
        for b in BUDGETS:
            u,v=(rs[d,m,z,b] for z in ('iid','reverse'))
            for z, tag in ((u,'IID'),(v,'Rev.')):
                all_rows.append([nm(d,m),b,tag,ci(z['signed']),ci(z['vec']),ci(z['tight']),ci(z['joint']),ci(z['loose']),z['floor']])
            gate_rows.append([nm(d,m),b,ci(u['gate_coverage']),u['gate_fail']['denom'],u['gate_fail']['support'],ci(u['gate_fail']),ci(u['gate_signed_fail']),ci(u['pooled_joint'])])
            coupled.append([nm(d,m),b,u['eligible'],ci(v['delta_vs_iid'],True),ci(u['pooled_delta'],True),
                            ci(u['dose_vs_8'],True) if b!=8 else DASH,ci(v['dose_vs_8'],True) if b!=8 else DASH])
    text=table(r'One-shot components and tolerance sensitivity (percentages; pointwise 95\% intervals). Each rate conditions on exact eligibility as in Table~\ref{tab:setup}. Signed is exact signed-set recovery; vector is the 20\% relative $L_1$ criterion alone. Joint columns are signed-set recovery and the designated vector tolerance. Floor compares the joint 20\% interval to 90\%.',
               'tab:complete','@{}lrrllllll@{}',r'Cell & Paths & Sampler & Signed & Vector & Joint 10\% & Joint 20\% & Joint 30\% & Floor',all_rows,sep=3,pos='p')
    text+=table(r'Full two-run operating points. Coverage and pooling are unconditional within eligibility. Both failure rates condition on agreement. $A$ counts agreeing trials out of $32n$; $n_A$ counts distinct contributing audit instances. Intervals are pointwise 95\%.',
                'tab:gatefull','@{}lrrrrlll@{}',r'Cell & Paths & Coverage & $A$ & $n_A$ & Joint fail$\mid$agree & List fail$\mid$agree & Pool joint',gate_rows,sep=4,pos='p')
    text+=table(r'Paired percentage-point changes in joint pass rate with pointwise 95\% intervals. Positive favors the first-named arm. Pooling costs two runs; reverse versus IID is at equal budget. Budget differences compare against 8 paths within each sampler. The denominator is $32n$ in each arm.',
                'tab:pairedfull','@{}lrrllll@{}',r'Cell & Paths & $n$ & Reverse $-$ IID & Pool $-$ IID & IID $B{-}8$ & Rev. $B{-}8$',coupled,sep=4,pos='p')
    gg={(z['data'],z['model'],z['stratum']):z for z in s['gaps']}
    gap_rows=[]
    for d,m in cells:
        lo,hi,delta=(gg[d,m,g] for g in ('small','large','contrast'))
        gap_rows.append([nm(d,m),lo['n'],ci(lo['iid']),hi['n'],ci(hi['iid']),ci(delta,True)])
    narrow_gap = table(r'Oracle cut-gap diagnostic for IID at eight paths. Small means normalized exact gap $\le 0.05$ and large is its complement among eligible cases. Joint pass percentages and differences of strata (percentage points); $n$ counts cases, with 32 first streams per case. $\dagger$ indicates an estimate with fewer than ten contributing cases and no interval.',
               'tab:gap','lrlrll',r'Cell & $n$: small & Small gap & $n$: large & Large gap & Large $-$ small',gap_rows,sep=6,pos='htbp')
    (out/'appendix_displays.tex').write_text(narrow_gap+text)

    iid8=[rs[d,m,'iid',8] for d,m in cells]
    rev8=[rs[d,m,'reverse',8] for d,m in cells]
    iid128=[rs[d,m,'iid',128] for d,m in cells]
    rev128=[rs[d,m,'reverse',128] for d,m in cells]
    get=lambda arr,key: [x[key]['value'] for x in arr]
    macros = {
        'IidEightRange': span(get(iid8,'joint')),
        'IidHighRange': span(get(iid128,'joint')),
        'RevHighRange': span(get(rev128,'joint')),
        'GateEightRange': span(get(iid8,'gate_fail')),
        'GateCoverRange': span(get(iid8,'gate_coverage')),
        'GateWrongRange': span(get(iid8,'gate_signed_fail')),
        'RevGainEight': span(get(rev8,'delta_vs_iid')),
        'PoolEightRange': span(get(iid8,'pooled_joint')),
        'DoseGainRange': span(get(iid128,'dose_vs_8')),
        'IneligibleCount': str(sum(z['n']-z['eligible'] for z in iid8)),
        'CasesCount': str(sum(z['n'] for z in iid8)),
        'IidEightClear': str(sum(z['floor']=='met' for z in iid8)),
        'IidHighClear': str(sum(z['floor']=='met' for z in iid128)),
        'IidHighBelow': str(sum(z['floor']=='below' for z in iid128)),
        'RevEightClear': str(sum(z['floor']=='met' for z in rev8)),
        'RevHighClear': str(sum(z['floor']=='met' for z in rev128)),
        'RevGainPositive': str(sum(z['delta_vs_iid']['lo']>0 for z in rev8)),
        'GermanForestTwoGate': ci(rs['german','forest','iid',2]['gate_fail']),
        'GermanForestTwoGateList': ci(rs['german','forest','iid',2]['gate_signed_fail']),
        'GermanForestTwoCover': ci(rs['german','forest','iid',2]['gate_coverage']),
        'GermanForestRevEight': ci(rs['german','forest','reverse',8]['joint']),
        'PimaHighRevDelta': ci(rs['pima','logistic','reverse',128]['delta_vs_iid'],True),
        'WideTightRange': span([x['tight']['value'] for x in iid8]),
        'HighGainCI': ci(rs['german','logistic','iid',128]['dose_vs_8'],True),
    }
    for d,m in cells:
        stub=nm(d,m).split(' / ')[0]+MNAME[m]
        for meth,title in (('iid','Iid'),('reverse','Rev')):
            z=rs[d,m,meth,128]
            macros[stub+title+'High']=ci(z['joint'])
        u,v=rs[d,m,'iid',8],rs[d,m,'reverse',8]
        for key,title,z in [('joint','IidEight',u),('delta_vs_iid','Gain',v),('gate_fail','GateFail',u),
                            ('gate_signed_fail','GateList',u),('gate_coverage','GateCov',u),('pooled_joint','Pool',u),
                            ('pooled_delta','PoolGain',u),('signed','Signed',u),('vec','Vec',u),('tight','Tight',u),('loose','Loose',u)]:
            macros[stub+title]=ci(z[key],key in ('delta_vs_iid','pooled_delta'))
        macros[stub+'Gap']=ci(gg[d,m,'contrast'],True)
        macros[stub+'Accept']=str(u['gate_fail']['denom'])
        macros[stub+'AcceptCases']=str(u['gate_fail']['support'])
        for b,title in [(8,'Eight'),(128,'High')]:
            for mt,tag in [('iid','Iid'),('reverse','Rev')]:
                z=rs[d,m,mt,b]
                macros[stub+tag+title+'Ms']=f"{z['latency_ms']:.2f}"
            macros[stub+title+'Rows']=f"{z['rows']:,}"
    assert all(re.fullmatch('[A-Za-z]+',k) for k in macros)
    (out/'numbers.tex').write_text(''.join(r'\newcommand{\%s}{%s}'%(k,v)+'\n' for k,v in macros.items()))


if __name__=='__main__':
    main()
