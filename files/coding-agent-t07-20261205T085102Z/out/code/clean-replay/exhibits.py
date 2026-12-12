"""Create every numeric exhibit and result macro in the paper from summary CSVs."""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

NAME = {'srs':'Uniform mean','strat':'Stratified mean','random_ridge':'Uniform ridge','aipw':'AIPW',
        'anchor':'Response anchors','irt':'Score-IRT','greedy':'Greedy ridge','core_survey':'Core + survey',
        'audited':'Audited (half core)','audit25':'Audited (quarter core)','audit75':'Audited (three-quarter core)'}
DATA = {'arc_challenge':'ARC-C','bbh':'BBH','gpqa':'GPQA','ifeval':'IFEval','mmlu_pro':'MMLU-Pro','musr':'MuSR',
        'openllm_math':'OpenLLM Math','commonsense':'OpenBookQA','gsm':'GSM8K','legalbench':'LegalBench',
        'math':'HELM Math','med_qa':'MedQA','mmlu':'MMLU'}
MAIN = tuple(list(NAME)[:9])


def read(path, fields):
    with path.open(newline='') as f:
        pairs=list(csv.DictReader(f))
    d={tuple(row[key] for key in fields):row for row in pairs}
    assert len(d)==len(pairs)
    return d


def num(row,key): return float(row[key])
def f(row,key,n=2): return f'{float(row[key]):.{n}f}'
def texrow(cells): return ' & '.join(map(str,cells)) + r' \\'


def table(path, cols, heads, rows):
    path.write_text('\n'.join([r'\begin{tabular}{'+cols+'}',r'\toprule',texrow(heads),r'\midrule',
                               *rows,r'\bottomrule',r'\end{tabular}'])+'\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--summary',default='results/summary'); parser.add_argument('--out',default='paper/generated')
    parser.add_argument('--logs',default='results'); args=parser.parse_args()
    p=Path(args.summary); o=Path(args.out); o.mkdir(parents=True,exist_ok=True)
    macro=read(p/'macro.csv',('protocol','budget','method'))
    ds=read(p/'dataset.csv',('protocol','dataset','budget','method'))
    support=read(p/'support.csv',('protocol','dataset'))
    vv=read(p/'variance.csv',('protocol','dataset','budget','method'))
    primary=read(p/'primary.csv',('reference','unit'))
    rank=read(p/'rank_mc.csv',('protocol','reference','metric'))
    diagnostic=read(p/'diagnostic.csv',('dataset','pair_group'))
    primary_methods=('greedy','strat','aipw')
    allsets=list(DATA); sets=[d for d in allsets if ('org',d) in support]
    assert len(sets)==7
    macro_mae=lambda protocol,k,m:num(macro[protocol,str(k),m],'mae_pp')
    cs=[]
    for m in MAIN:
        r=macro['org','32',m]
        items=[NAME[m], f(r,'mae_pp'),f(r,'rmse_pp'),f(r,'spearman',3),f(r,'kendall',3),
               f"{100*num(r,'close'):.1f}",f"{100*num(r,'wide'):.1f}"]
        if m=='audited': items=[r'\textbf{'+v+'}' for v in items]
        cs.append(texrow(items))
    table(o/'main.tex','lrrrrrr',['Method','MAE','RMSE',r'$\rho$',r'$\tau_b$','Close (\\%)','Wide (\\%)'],cs)
    def ci(row): return f"[{num(row,'lower'):+.2f}, {num(row,'upper'):+.2f}]"
    table(o/'contrasts.tex','lrrrr',['Reference',r'$\Delta$MAE','Namespace interval','Row-ID interval','MC SE'],[
        texrow([NAME[m],f"{num(primary[m,'namespace'],'estimate'):+.2f}",ci(primary[m,'namespace']),
                ci(primary[m,'row_id']),f(primary[m,'namespace'],'mcse',3)]) for m in primary_methods])
    table(o/'support.tex','llrrrrrr',['Archive','Benchmark','Rows (raw)','Retained','Items','Groups','Zero','Test/fold'],[
        texrow(['OpenLLM' if i==0 else 'HELM-Lite' if i==len(sets) else '',DATA[d],r['input_rows'],r['retained'],
                r['items'],r['namespaces'] or '--',r['zeros_retained'], r['min_target']+'--'+r['max_target']])
        for i,d in enumerate(allsets) for r in [support[('org' if d in sets else 'helm'),d]]])
    vv_at=lambda d,m:num(vv['org',d,'32',m],'design_mse_pp2')
    pms=('srs','strat','aipw','random_ridge','greedy','core_survey','audited')
    table(o/'per_benchmark.tex','l'+'r'*len(pms),['Benchmark','Uniform','Stratified','AIPW','Unif. ridge','Greedy','Core + survey','Audited'],[
        texrow([DATA[d],*[f(ds[p,d,'32',m],'mae_pp') for m in pms]]) for d in allsets for p in ['org' if d in sets else 'helm']])
    table(o/'sensitivity.tex','llrrrrr',['Split','Budget','Uniform','Stratified','AIPW','Greedy','Audited'],[
        texrow([s if k==16 else '',k,*[f(macro[p,str(k),m],'mae_pp') for m in ('srs','strat','aipw','greedy','audited')]])
        for p,s in [('org','OpenLLM: namespace'),('row','OpenLLM: row'),('helm','HELM-Lite: row'),('nonzero','OpenLLM Math: nonzero')] for k in (16,32,64)])
    table(o/'fraction.tex','lrrrr',['Core share','MAE','RMSE',r'$\tau_b$','Design RMSE'],[
        texrow([s, f(macro['org','32',m],'mae_pp'),f(macro['org','32',m],'rmse_pp'), f(macro['org','32',m],'kendall',3),
                f'{np.sqrt(np.mean([vv_at(d,m) for d in sets])):.2f}' if m!='greedy' else '--'])
        for s,m in [('0 (stratified mean)','strat'),('1/4','audit25'),('1/2','audited'),('3/4','audit75'),('1 (greedy ridge)','greedy')]])
    vals={
        'NSets':len(sets),'NHelm':len(allsets)-len(sets),
        'OrgTargets':macro['org','32','audited']['targets'],'HelmTargets':macro['helm','32','audited']['targets'],
        'NOrg':primary['greedy','namespace']['units'],'NRowIds':primary['greedy','row_id']['units'],
        'ClosePairs':format(sum(int(ds['org',d,'32','audited']['close_pairs']) for d in sets),','),
        'WidePairs':format(sum(int(ds['org',d,'32','audited']['wide_pairs']) for d in sets),','),
        'ZeroRows':support['org','openllm_math']['zeros_retained'],
        'MathNonzero':support['nonzero','openllm_math']['retained'],
        'MathDiffAll':f"{num(ds['org','openllm_math','32','audited'],'mae_pp')-num(ds['org','openllm_math','32','greedy'],'mae_pp'):+.2f}",
        'MathDiffNoZero':f"{macro_mae('nonzero',32,'audited')-macro_mae('nonzero',32,'greedy'):+.2f}",
        'GridBest':NAME[min(('strat','audit25','audited','audit75','greedy'),key=lambda m:macro_mae('org',32,m))],
        'MinPercentQueried':f"{100*16/max(int(v['items']) for key,v in support.items()):.2f}",
        'MaxPercentQueried':f"{100*64/min(int(v['items']) for key,v in support.items()):.1f}",
        'OrgVariancesBetter':sum(vv_at(d,'audited')<vv_at(d,'core_survey') for d in sets),
        'OrgVariancesBetterStrat':sum(vv_at(d,'audited')<vv_at(d,'strat') for d in sets),
        'VarReduceSame':f"{100*(1-np.mean([vv_at(d,'audited') for d in sets])/np.mean([vv_at(d,'core_survey') for d in sets])):.1f}",
        'VarIncreaseStrat':f"{100*(np.mean([vv_at(d,'audited') for d in sets])/np.mean([vv_at(d,'strat') for d in sets])-1):.1f}",
        'UndefinedAll':sum(int(r['undefined_rank']) for r in ds.values()),
        'ProfileMatches':sum(int(diagnostic[d,'close']['source_profile_matches']) for d in sets),
        'NonzeroTargets':sum(int(diagnostic[d,'close']['nonzero_targets']) for d in sets),
        'CloseRatio':f"{np.mean([num(diagnostic[d,'close'],'pairvar_audited_pp2') for d in sets])/np.mean([num(diagnostic[d,'close'],'pairvar_core_survey_pp2') for d in sets]):.3f}",
        'WideRatio':f"{np.mean([num(diagnostic[d,'wide'],'pairvar_audited_pp2') for d in sets])/np.mean([num(diagnostic[d,'wide'],'pairvar_core_survey_pp2') for d in sets]):.3f}",
        'TauDeltaGreedy':f(rank['org','greedy','kendall'],'contrast',3),
        'TauSEGreedy':f(rank['org','greedy','kendall'],'mcse',3),
    }
    for alias,name in [('Audit','audited'),('Greedy','greedy'),('Aipw','aipw'),('Uniform','srs'),('Strat','strat'),('CoreSurvey','core_survey'),('UniformRidge','random_ridge')]:
        r=macro['org','32',name]
        vals[alias+'Mae']=f(r,'mae_pp'); vals[alias+'Kendall']=f(r,'kendall',3); vals[alias+'Close']=f"{100*num(r,'close'):.1f}"
    for alias,m in [('Greedy','greedy'),('Strat','strat'),('Aipw','aipw')]:
        r=primary[m,'namespace']; vals['Diff'+alias]=f"{num(r,'estimate'):+.2f}"; vals['CInt'+alias]=ci(r)
    logs=Path(args.logs)
    stats={label:json.loads((logs/(filename+'.jsonl')).read_text().splitlines()[-1])
           for label,filename in [('Dev','dev-run'),('Fit','run'),('Reduce','summary-run')]}
    for label,st in stats.items():
        vals[label+'Seconds']=f"{st.get('seconds',st.get('elapsed_seconds')):.1f}"
        vals[label+'CPU']=f"{st['cpu_seconds']:.1f}"
        vals[label+'RSS']=f"{st.get('max_worker_hwm_kib',st.get('max_hwm_kib'))/1024:.0f}"
    vals['FittedFolds']=stats['Fit']['completed']
    (o/'numbers.tex').write_text('\n'.join('\\newcommand{\\'+k+'}{'+str(v)+'}' for k,v in vals.items())+'\n')
    # Both panels use only the frozen organization-holdout protocol.
    plt.rcParams.update({'font.size':8.5,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    fig,ax=plt.subplots(1,2,figsize=(6.4,3.2),layout='constrained',width_ratios=[1,1.13])
    colors={'audited':'#a23e48','strat':'#588157','greedy':'#264653','aipw':'#645394','random_ridge':'#386cb0','core_survey':'#bd6426'}
    fm={'audited':'D','strat':'v','greedy':'o','aipw':'s','random_ridge':'^','core_survey':'x'}
    budgets=[16,32,64]
    short={'audited':'Audited','strat':'Stratified mean'}
    for m in ('core_survey','audited','strat','aipw','random_ridge','greedy'):
        ax[0].plot(range(3),[macro_mae('org',k,m) for k in budgets],marker=fm[m],markersize=4,lw=1.15,
                   color=colors[m],label=short.get(m,NAME[m]))
    ax[0].set(xticks=range(3),xticklabels=budgets,xlabel='Distinct target items',ylabel='Macro MAE (pp)',title='(a) Equal-budget error')
    ax[0].legend(frameon=False,fontsize=7.6,ncol=2,loc='upper center',bbox_to_anchor=(.5,-.22),columnspacing=0.8,handletextpad=0.4)
    ax[0].grid(axis='y',alpha=.22)
    yy=np.arange(len(sets)); width=.32
    for i,m in enumerate(('core_survey','audited')):
        ratio=[vv_at(d,m)/vv_at(d,'strat') for d in sets]
        ax[1].barh(yy+(i-.5)*width,ratio,height=width,label=NAME[m],color=colors[m],alpha=.88)
    ax[1].axvline(1,color='0.28',linestyle='--',lw=.9)
    ax[1].set(yticks=yy,yticklabels=[DATA[d] for d in sets],xlabel='Design variance / stratified mean',title='(b) Variance at 32 items')
    ax[1].invert_yaxis(); ax[1].legend(frameon=False,fontsize=7.6,loc='upper center',bbox_to_anchor=(.5,-.22),ncol=2, columnspacing=.8)
    fig.savefig(o/'tradeoff.pdf',metadata={'CreationDate':None,'ModDate':None})


if __name__=='__main__': main()
