"""Paper generators. Never infer results from TeX; all values come from measured JSON/logs."""
import argparse
import json
from pathlib import Path
import re
from statistics import mean

import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator
import numpy as np


def pct(x):
    return f'{100*x:.2f}'


def est(d):
    if d['value'] is None: return r'\textemdash'
    return f"{pct(d['value'])} [{pct(d['lo'])}, {pct(d['hi'])}]"


def support(d):
    return f"{d['k']:,}/{d['n']:,}" if d['n'] else r'\textemdash'


def tex_row(*fields):
    return ' & '.join(map(str,fields))+r' \\'+'\n'


def seconds(log, label):
    txt=log.read_text()
    match=re.search(rf'^{label}\s+(\d+)m([\d.]+)s$',txt,re.M)
    if match is None: raise ValueError(f'Missing completed timing in {log}')
    return 60*int(match[1])+float(match[2])


def simulate_figure(real,sim,out):
    colors=['#555555','#0072B2','#D55E00','#009E73']
    plt.rcParams.update({'font.size':10,'axes.labelsize':10.5,'axes.spines.top':False,
                         'axes.spines.right':False,'pdf.fonttype':42,'lines.linewidth':1.8})
    f, (a,b) = plt.subplots(1,2,figsize=(7.15,2.65),sharey=True,layout='constrained')
    n=[16,32,64]
    for k,c,mark in zip([1,4,16],colors,['o','s','^']):
        u=[real['grid'][f'{k}/{j}']['tune']['bias'] for j in n]
        m=np.array([d['value'] for d in u])*100
        ints=np.array([[d['lo'] for d in u],[d['hi'] for d in u]])*100
        a.errorbar(n,m,yerr=[m-ints[0],ints[1]-m],label=f'{k} prompt'+('' if k==1 else 's'),
                   color=c,marker=mark,capsize=3,ms=5)
    for scenario,c,mark,label in [('0/0',colors[2],'^','Low sharing'),('0.75/0',colors[1],'s','High sharing')]:
        group=sim['groups'][scenario]
        mat=100*np.array([[p['grid'][f'16/{j}']['tune']['bias']['value'] for j in n] for p in group])
        b.fill_between(n,mat.min(axis=0),mat.max(axis=0),alpha=.2,color=c)
        b.plot(n,mat.mean(axis=0),color=c,marker=mark,ms=5,label=label)
    for ax,t in zip((a,b),('A  Qwen / MMLU-Pro','B  Equal-accuracy simulation')):
        ax.axhline(0,color='0.6',lw=.75,zorder=0)
        ax.set(title=t,xlabel='Tuning questions',xticks=n)
        ax.yaxis.set_major_locator(MultipleLocator(5))
        ax.legend(frameon=False,loc='upper right',fontsize=9)
    a.set_ylabel('Tune score − complement (pp)')
    f.savefig(out/'optimism.pdf',metadata={'Creator':'code/render.py','CreationDate':None,'ModDate':None}); plt.close(f)


def outputs(real,sim,out,logs):
    out.mkdir(parents=True,exist_ok=True)
    a=real['grid']['16/32']; bank=real['bank']; meta=real['data']
    kv={
        'PanelN':meta['N'], 'PanelCategories':meta['n_categories'], 'PanelTen':meta['options']['10'],
        'PanelEvals':f"{meta['evals']:,}", 'TrieTokens':f"{meta['trie_tokens']:,}",
        'LogicalTokens':f"{meta['logical_tokens']:,}",
        'EpisodeN':f"{a['R']:,}", 'TuneMean':pct(a['tune']['report']['value']),
        'TargetMean':pct(a['tune']['target']['value']), 'BaselineOverall':pct(bank['acc'][0]),
        'BankMin':pct(min(bank['acc'])), 'BankMax':pct(max(bank['acc'])),
        'BankPairDis':pct(bank['pair_dis']), 'BankCorr':f"{bank['pair_corr']:.2f}",
        'MainBias':pct(a['tune']['bias']['value']), 'MainBiasLo':pct(a['tune']['bias']['lo']),
        'MainBiasHi':pct(a['tune']['bias']['hi']), 'AuditBias':est(a['audit']['bias']),
        'AuditCov':pct(a['ci_audit']['coverage']['value']), 'NaiveCov':pct(a['ci_marg']['coverage']['value']),
        'NaiveFalseN':f"{a['naive']['false_all']['k']:,}", 'NaiveApproveN':f"{a['naive']['approval']['k']:,}",
        'NaiveFalsePct':pct(a['naive']['false_given_approval']['value']),
        'PairedApproveN':f"{a['paired']['approval']['k']:,}", 'PairedFalseN':f"{a['paired']['false_all']['k']:,}",
        'RealTruePos':f"{a['target_positive']['k']:,}", 'RealPairObs':f"{a['obs_disagree']['value']:.1f}",
        'RealBaselineChosen':f"{a['selected_baseline']['k']:,}", 'RealTrueGain':est(a['true_gain']),
        'RealPairedGap':est(a['paired_gap']), 'StageRows':f"{a['audit_n']['value']:.2f}",
        'StageEarlyN':round((64-a['audit_n']['value'])*a['R']/32),
        'SimPanels':sim['panels'], 'SimReps':f"{sim['episodes_per_panel']:,}", 'SimPanelN':sim['N'],
        'RealWallMin':f"{seconds(logs/'main.log','real')/60:.2f}",
        'RealCPUmin':f"{(seconds(logs/'main.log','user')+seconds(logs/'main.log','sys'))/60:.2f}",
        'SimWallSec':f"{seconds(logs/'sim.log','real'):.1f}",
        'AnalysisWallSec':f"{seconds(logs/'real.log','real'):.1f}",
        'PilotWallSec':f"{seconds(logs/'pilot.log','real'):.2f}",
    }
    lines=[]
    for m,label,n,cost in [('tune','Reuse',32,512),('equal_tune','More tuning + reuse',40,640),('audit','Audit',32,640)]:
        s=a[m]; lines.append(tex_row(label,n,cost,est(s['target']),est(s['bias']),est(s['rmse'])))
    (out/'scores.tex').write_text(''.join(lines)+r'\bottomrule'+'\n')
    lines=[]
    for label,k in [('Reuse, marginal','ci_marg'),('Reuse, simultaneous','ci_bonf'),
                    ('Audit, fixed','ci_audit'),('Audit, staged','ci_staged')]:
        s=a[k]; lines.append(tex_row(label,est(s['coverage']),est(s['width'])))
    (out/'coverage.tex').write_text(''.join(lines)+r'\bottomrule'+'\n')
    lines=[]
    for label,k in [('Naive reuse','naive'),('Audit, marginal bounds','marginal'),('Audit, paired','paired'),
                    ('Audit, paired staged','staged')]:
        s=a[k]; lines.append(tex_row(label,support(s['approval']),est(s['false_all']),
                                    est(s['false_given_approval']),support(s['approval_given_positive'])))
    (out/'decisions.tex').write_text(''.join(lines)+r'\bottomrule'+'\n')
    lines=[]
    for scenario,s in sim['groups'].items():
        group=[p['grid']['16/32'] for p in s]; a,b=scenario.split('/')
        disagreement=mean(p['bank']['pair_dis'] for p in s)
        value=mean(g['tune']['bias']['value'] for g in group)
        low=min(g['tune']['bias']['value'] for g in group); high=max(g['tune']['bias']['value'] for g in group)
        true=sum(g['target_positive']['k'] for g in group)
        def sim_cell(m):
            bad=sum(g[m]['false_all']['k'] for g in group)
            R=sum(g['R'] for g in group)
            hit=sum(g[m]['approval_given_positive']['k'] for g in group)
            hit_text=f'{100*hit/true:.1f}' if true else r'\textemdash'
            return f'{100*bad/R:.2f} / {hit_text}'
        kv[('SimEq' if not int(b) else 'SimSig')+('High' if float(a)>0 else 'Low')+'Bias']=pct(value)
        lines.append(tex_row('High' if float(a)>0 else 'Low','Yes' if int(b) else 'No',pct(disagreement),
                             rf'\shortstack{{{pct(value)}\\{{[{pct(low)}, {pct(high)}]}}}}',f'{true:,}',
                             *[sim_cell(m) for m in ('naive','marginal','paired','staged')]))
    (out/'simulations.tex').write_text(''.join(lines)+r'\bottomrule'+'\n')
    (out/'macros.tex').write_text(''.join(f'\\newcommand{{\\{name}}}{{{value}}}\n' for name,value in kv.items()))
    src=Path(__file__).with_name('infer.cpp').read_text()
    blocks=[json.loads('['+re.search(rf'{name}=\{{(.*?)\}};',src,re.S)[1]+']') for name in ('instructions','stems')]
    assert all(len(x)==4 for x in blocks)
    (out/'prompts.tex').write_text(''.join(tex_row(i,a,b or '(empty)') for i,(a,b) in enumerate(zip(*blocks)))+r'\bottomrule'+'\n')
    simulate_figure(real,sim,out)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--results',type=Path,default=Path('results'))
    p.add_argument('--logs',type=Path,default=Path('logs')); p.add_argument('--out',type=Path,default=Path('generated'))
    a=p.parse_args()
    outputs(*(json.loads((a.results/f'{n}.json').read_text()) for n in ['real','sim']),a.out,a.logs)
