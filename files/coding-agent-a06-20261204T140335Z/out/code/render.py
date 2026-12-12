#!/usr/bin/env python3
"""Build every numeric table, figure, and result macro for the manuscript."""
import argparse
from pathlib import Path
import json
import re

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams.update({'font.size': 9.4, 'axes.spines.top': False, 'axes.spines.right': False,
                     'pdf.fonttype': 42, 'figure.dpi': 140, 'axes.labelpad': 4})
COL = ['#0072B2', '#D55E00', '#009E73']
SYM = ['o', 's', '^']


def fmt(x, digits=1):
    s = f'{x:.{digits}f}'
    return s.lstrip('-') if float(s)==0 else s


def pct(x, d=1):
    return fmt(x*100,d)


def error_line(ax,x,v,*args,**kwargs):
    y, se = np.asarray(v).T*100
    kw=kwargs.copy(); kw.pop('label',None)
    ax.plot(x,y,*args,**kwargs)
    ax.errorbar(x,y,yerr=1.96*se,linestyle='none',capsize=2,elinewidth=.8,
                color=kw.get('color'))


def axes(ax,n):
    ax.set_xscale('log',base=2)
    ax.set_xticks(n,labels=[str(i) for i in n])
    ax.set_xlabel('Search items')
    ax.grid(axis='y',alpha=.28,linewidth=.6)


def figures(real, sim, out):
    n,k = real['n_grid'],real['k_grid']
    g=real['grid']
    fig,axs=plt.subplots(1,2,figsize=(7.05,2.35),layout='constrained')
    for j,K in enumerate(k):
        error_line(axs[0], n, [g[f'{i}/{K}']['gap'] for i in n],
                   color=COL[j],marker=SYM[j],label=f'{K} candidates')
    axs[0].set_ylabel('Accuracy optimism (pp)')
    axs[0].set_title('(a) Reuse minus unseen',loc='left',fontweight='bold')
    axs[0].legend(frameon=False,fontsize=8)
    for j,(col,text) in enumerate([('train_adv','Reuse'),('unseen_adv','Unseen')]):
        error_line(axs[1], n, [g[f'{i}/{k[-1]}'][col] for i in n],
                   color=COL[j],marker=SYM[j],label=text)
    axs[1].axhline(0,color='0.4',lw=.7,ls=':')
    axs[1].set_ylabel('Advantage over anchor (pp)')
    axs[1].set_title('(b) Same winner vs. fixed anchor',loc='left',fontweight='bold')
    axs[1].legend(frameon=False,fontsize=8)
    for ax in axs: axes(ax,n)
    fig.savefig(out/'real_grid.pdf',metadata={'CreationDate':None,'ModDate':None})
    plt.close(fig)
    fig,axs=plt.subplots(1,2,figsize=(7.05,2.27),layout='constrained',sharey=True)
    for a,spread in enumerate((0.,.08)):
        ax=axs[a]
        for j,rho in enumerate((0.,.5,.9)):
            case=sim['cases'][f'{spread:.2f}/{rho:.1f}']['grid']
            error_line(ax,n,[case[f'{i}/{k[-1]}']['gap'] for i in n],color=COL[j],marker=SYM[j],
                       label=fr'$\rho={rho:g}$')
        ax.set_title(['(a) Equal true accuracies','(b) Unequal true accuracies'][a],loc='left',fontweight='bold')
        axes(ax,n)
        ax.set_ylim(0,19.7)
    axs[0].set_ylabel('Accuracy optimism (pp)')
    axs[1].legend(frameon=False,fontsize=8)
    fig.savefig(out/'simulation.pdf',metadata={'CreationDate':None,'ModDate':None})
    plt.close(fig)


def line(*fields):
    return ' & '.join(map(str,fields))+r' \\'+'\n'


def percent_ci(p):
    return f"{pct(p['p'])} [{pct(p['ci'][0])}, {pct(p['ci'][1])}]"


def mean_ci(v, digits=2):
    return f'{pct(v[0],digits)} $\\pm$ {pct(1.96*v[1],digits)}'


def interval_row(name,m):
    return line(name,mean_ci(m['bias']),pct(m['rmse'],2),percent_ci(m['coverage']),pct(m['width'][0],2))


def tables(real, sim, out):
    prim=real['primary_metrics']; fixed=real['fixed_budget']; race=real['race']
    T={}
    T['audit_rows'] = ''.join(interval_row(label,prim[key]) for key,label in [
        ('naive','Reuse + Wilson'),('uniform','Reuse + simultaneous bound'),('audit','Sealed + exact')])
    D=prim['decision']
    T['decision_rows']=''.join(line(label,percent_ci(D[f'{key}_positive']),
                                     percent_ci(D[f'{key}_false_positive']),percent_ci(D[f'{key}_true_positive']))
                                for label,key in [('Reuse sign','naive'),('Sealed two tails','audit'),('Sealed conditional','conditional')])
    T['allocation_rows']=''.join(line(*row) for row in [
        ('Exhaustive + reuse',24*112,0,mean_ci(fixed['full_accuracy']),pct(prim['naive']['rmse'],2)),
        ('Half search + sealed',24*56,56,mean_ci(fixed['half_accuracy']),pct(fixed['metrics_half']['rmse'],2)),
        ('Race + sealed (extra items)',race['calls'],112,mean_ci(race['unseen']),pct(race['metrics']['rmse'],2)),
    ])
    T['real_rows'] = ''.join(line(n,k,mean_ci(x['gap']),pct(x['empirical_excess'][0],2),
                                  pct(x['library_regret'][0],2),pct(x['leads']['p']),
                                  percent_ci(x['negative']),pct(x['ties']['p']))
                             for n in real['n_grid'] for k in real['k_grid'] for x in [real['grid'][f'{n}/{k}']])
    T['sim_rows'] = ''.join(line(spread,rho,pct(m['naive']['coverage']['p']),pct(m['audit']['coverage']['p']),
                                 pct(m['uniform']['coverage']['p']),pct(m['naive']['width'][0],2),
                                 pct(m['audit']['width'][0],2),pct(m['uniform']['width'][0],2))
                            for (spread,rho),m in [(key.split('/'),v['intervals']) for key,v in sim['cases'].items()])
    T['sim_grid_rows'] = ''.join(line(spread,rho,n,*[mean_ci(v['grid'][f'{n}/{k}']['gap']) for k in sim['k_grid']])
                                 for (spread,rho),v in [(key.split('/'),v) for key,v in sim['cases'].items()]
                                 for n in sim['n_grid'])
    for name,body in T.items(): (out/(name+'.tex')).write_text(body)


def macros(real,sim,out,log):
    n=real['primary_n']; g=real['grid']; x=g[f'{n}/24']; k=len(real['candidate_accuracy'])
    p=real['primary_metrics']; q=real['fixed_budget']; r=real['race']; a=real['ablation']; D=p['decision']
    t=real['tokens']; S=sim['cases']
    def prim(m,d=2): return pct(x[m][0],d)
    def ci(m): return percent_ci(x[m])
    M={
        'BankN':real['N'], 'SubjectCount':len(real['subjects']), 'SubjN':real['N']//len(real['subjects']),
        'RealReps':f"{real['reps']:,}", 'SimReps':f"{sim['reps']:,}", 'FullK':k,'MainN':n,
        'GainTrain':prim('train_adv'), 'GainUnseen':prim('unseen_adv'),
        'ScoreTrain':prim('train'), 'ScoreUnseen':prim('unseen'),
        'MainGap':prim('gap'), 'MainGapCI':mean_ci(x['gap']), 'LeadRate':pct(x['leads']['p']),
        'Reversal':pct(x['negative']['p']), 'ReversalCI':ci('negative'), 'Ties':pct(x['ties']['p']),
        'FlipsCount':x['negative']['k'], 'LeadCount':f"{x['leads']['k']:,}",
        'Anchor':pct(real['candidate_accuracy'][0],2), 'MinAcc':pct(min(real['candidate_accuracy']),2),
        'Chance':pct(real['uniform_guess_accuracy'],2),
        'MaxAcc':pct(max(real['candidate_accuracy']),2),
        'ShortGap':pct(g['28/24']['gap'][0],2), 'LongGap':pct(g['224/24']['gap'][0],2),
        'FewGap':pct(g[f'{n}/4']['gap'][0],2),
        'Excess':prim('empirical_excess',3), 'Regret':prim('library_regret',3),
        'Corr':fmt(a['original_corr'],2), 'ShufCorr':fmt(np.mean(a['shuffle_corrs']),3),
        'ShufGapLo':pct(min(v[0] for v in a['shuffle_gaps']),2),
        'ShufGapHi':pct(max(v[0] for v in a['shuffle_gaps']),2),
        'ShufRef':mean_ci(a['original_gap']),
        'FirstHalfGap':mean_ci(real['halves'][0]['gap']), 'SecondHalfGap':mean_ci(real['halves'][1]['gap']),
        'NaiveCoverage':pct(p['naive']['coverage']['p']), 'AuditCoverage':pct(p['audit']['coverage']['p']),
        'AuditBias':mean_ci(p['audit']['bias']), 'UniformWidth':pct(p['uniform']['width'][0],2),
        'AuditWidth':pct(p['audit']['width'][0],2), 'NaiveWidth':pct(p['naive']['width'][0],2),
        'TargetPositive':pct(D['target_positive']['p']), 'CertCount':D['audit_positive']['k'],
        'CertFalseCount':D['audit_false_positive']['k'], 'CondCount':D['conditional_positive']['k'],
        'CondFalseCount':D['conditional_false_positive']['k'],
        'CondPower':pct(D['conditional_true_positive']['p']),
        'FixedDiff':mean_ci(q['paired_half_minus_full']), 'FixedRMSE':pct(q['metrics_half']['rmse'],2),
        'FixedCoverage':pct(q['metrics_half']['coverage']['p']),
        'NaiveRMSE':pct(p['naive']['rmse'],2), 'AuditRMSE':pct(p['audit']['rmse'],2),
        'RaceGap':mean_ci(r['gap']), 'RaceBias':mean_ci(r['metrics']['bias']),
        'RaceCoverage':pct(r['metrics']['coverage']['p']), 'RaceDiff':mean_ci(r['paired_vs_56_common']),
        'RaceCalls':f"{r['calls']:,}",
        'SimFlatIndependent':pct(S['0.00/0.0']['grid'][f'{n}/24']['gap'][0],2),
        'SimFlatCorrelated':pct(S['0.00/0.9']['grid'][f'{n}/24']['gap'][0],2),
        'SimSpreadReversal':pct(S['0.08/0.5']['grid'][f'{n}/24']['nonpositive']['p']),
        'SimWilsonLo':pct(min(x['intervals']['naive']['coverage']['p'] for x in S.values())),
        'SimWilsonHi':pct(max(x['intervals']['naive']['coverage']['p'] for x in S.values())),
        'SimSealedLo':pct(min(x['intervals']['audit']['coverage']['p'] for x in S.values())),
        'SimSealedHi':pct(max(x['intervals']['audit']['coverage']['p'] for x in S.values())),
        'Predictions':f"{real['N']*k:,}", 'LogicalTokens':f"{t['logical_tokens']:,}",
        'PhysicalTokens':f"{t['prefix_tokens']+t['suffix_tokens']:,}",
        'RealTime':fmt(real['resources']['elapsed_s'],1), 'SimTime':fmt(sim['resources']['elapsed_s'],1),
    }
    L=log.read_text()
    matches=re.findall(r'progress rows=(\d+) elapsed_s=([\d.]+) prefix_tokens=(\d+) suffix_tokens=(\d+) logical_tokens=(\d+)',L)
    rows,wall,prefix,suffix,logical=matches[-1]
    assert (int(rows),int(prefix),int(suffix),int(logical))==(real['N'],t['prefix_tokens'],t['suffix_tokens'],t['logical_tokens'])
    usr,sys,rss=re.search(r'resources cpu_user_s=([\d.]+) cpu_system_s=([\d.]+) max_rss_kib=(\d+)',L).groups()
    checks=re.findall(r'sharing_check item=\d+ mismatches=(\d+) max_logit_absdiff=([\d.]+)',L)
    M.update(InferWall=fmt(float(wall),1),InferCPU=fmt(float(usr)+float(sys),1),
             InferRSS=fmt(int(rss)/1024), CheckN=len(checks), CheckOutputs=len(checks)*k,
             CheckFlips=sum(int(v[0]) for v in checks), CheckDiff=fmt(max(float(v[1]) for v in checks),3))
    (out/'numbers.tex').write_text('% Generated by render.py; do not edit.\n'+
                                   ''.join(f'\\newcommand{{\\{key}}}{{{val}}}\n' for key,val in M.items()))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--real',type=Path,default=Path('results/real.json'))
    ap.add_argument('--sim',type=Path,default=Path('results/sim.json'))
    ap.add_argument('--infer-log',type=Path,default=Path('logs/inference.log'))
    ap.add_argument('--out',type=Path,default=Path('paper/generated'))
    args=ap.parse_args()
    real,sim=[json.loads(p.read_text()) for p in (args.real,args.sim)]
    args.out.mkdir(exist_ok=True,parents=True)
    figures(real,sim,args.out)
    tables(real,sim,args.out)
    macros(real,sim,args.out,args.infer_log)


if __name__=='__main__':
    main()
