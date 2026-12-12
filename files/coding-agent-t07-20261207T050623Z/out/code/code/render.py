#!/usr/bin/env python3
"""Generate all TeX table bodies and vector figures from the checked replay ledger."""
import argparse
import json
from pathlib import Path
import re
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'): os.environ[k]='1'
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from run import PLAN, ROOT, BUDGETS, fingerprint

NAME=dict(mean='Uniform mean',diff='Uniform diff.',rand_ridge='Random-Ridge',aipw='AIPW',jack='JACK',
          strat_mean='Strat. mean',strat_diff='Strat. diff.',strat_aipw='Strat. AIPW',strat_jack='Strat. JACK',
          anchor='Anchor',anchor_ridge='Anchor-Ridge',irt='IRT',gp_irt='GP-IRT')
DNAME=dict(arc_challenge='ARC-Challenge',bbh='BBH',gpqa='GPQA',ifeval='IFEval',mmlu_pro='MMLU-Pro',musr='MuSR',
           openllm_math='Math L5',commonsense='Commonsense',gsm='GSM',legalbench='LegalBench',math='HELM Math',
           med_qa='MedQA',mmlu='HELM MMLU',macro='Macro')
RNAME=dict(row='Random row',organization='Namespace',frontier='Score frontier')
ORDER=['mean','diff','rand_ridge','anchor','anchor_ridge','irt','gp_irt','aipw','jack','strat_mean','strat_diff','strat_aipw','strat_jack']


def fmt(v,d=2):
    if not np.isfinite(v): return '--'
    s=f'{float(v):.{d}f}'
    return s[1:] if s.startswith('-') and float(s)==0 else s


def tabular(out,name,align,headers,rows):
    p=out/f'{name}.tex'
    with p.open('w') as f:
        f.write('\\begin{tabular}{'+align+'}\n\\toprule\n')
        for h in headers: f.write(h+'\n')
        f.write('\\midrule\n')
        for row in rows:
            cells=[r'\ensuremath{'+str(v)+'}' if re.fullmatch(r'-\d+\.\d+',str(v)) else str(v) for v in row]
            f.write(' & '.join(cells)+' \\\\\n')
        f.write('\\bottomrule\n\\end{tabular}\n')


def flow(out, audit):
    g=json.loads((ROOT/'research/flow.json').read_text())
    pos={'source':(.115,.69,.205),'design':(.37,.83,.18),'query':(.665,.83,.245),'fit':(.665,.46,.29),
         'hidden':(.20,.13,.21),'eval':(.665,.13,.245)}
    bb=.158
    fig,ax=plt.subplots(figsize=(7.0,1.82)); ax.set(xlim=(0,1),ylim=(0,1)); ax.axis('off')
    used={'nodes':[],'edges':[]}
    for n in g['nodes']:
        x,y,w=pos[n['id']]; tint={'source':'#e2edf4','output':'#e2edf4','lock':'#f2e8cb'}.get(n['role'],'#f4f4f4')
        ax.add_patch(FancyBboxPatch((x-w/2,y-bb/2),w,bb,boxstyle='round,pad=0.011',fc=tint,ec='#415565',lw=.8,zorder=2))
        ax.text(x,y,n['label'],ha='center',va='center',fontsize=9,zorder=3)
        used['nodes'].append(n)
    for e in g['edges']:
        x,y,w=pos[e['source']]; X,Y,V=pos[e['target']]
        if x==X: u,v=(x,y-bb/2-.015),(X,Y+bb/2+.015)
        else: u,v=(x+w/2+.012,y),(X-V/2-.012,Y)
        ax.add_patch(FancyArrowPatch(u,v,arrowstyle='-|>',mutation_scale=10,color='#495965',lw=.8,zorder=1))
        used['edges'].append(e)
    desc={n['id']:n['label'].replace('\n',' / ') for n in g['nodes']}
    text={'nodes':[],'edges':[]}
    with (audit/'flow.txt').open('w') as f:
        for e in g['edges']:
            f.write(f"{desc[e['source']]} -> {desc[e['target']]}: {e['label']} ({e['condition']}).\n")
            text['edges'].append(e)
        text['nodes']=[n for n in g['nodes'] if n['id'] in desc]
    for label, data in [('flow_render',used),('flow_text',text)]: (audit/f'{label}.json').write_text(json.dumps(data,indent=2)+'\n')
    fig.subplots_adjust(0,0,1,1)
    fig.savefig(out/'flow.pdf',metadata={'CreationDate':None}); plt.close(fig)


def generate(a, raw, out, audit, logfile):
    out.mkdir(parents=True,exist_ok=True); audit.mkdir(parents=True,exist_ok=True)
    S=pd.read_csv(a/'summary.csv').set_index(['dataset','regime','budget','method'])
    C=pd.read_csv(a/'contrasts.csv').set_index(['dataset','regime','budget','a','b','metric'])
    I=pd.read_csv(a/'inventory.csv').set_index('dataset'); D=pd.read_csv(a/'split_diagnostics.csv');
    BY=pd.read_csv(a/'frontier_by_target.csv'); blocks=pd.read_csv(a/'blocks.csv')
    R=PLAN['regimes']; P=PLAN['primary']['budget']; q='frontier'
    def stat(g,m,k='mae',b=P,d='macro'): return S.loc[(d,g,b,m),k+'_mean']
    def delta(g,u,v,k='mae',b=P,d='macro'): return C.loc[(d,g,b,u,v,k)]
    hdr=(r' & '+ ' & '.join(r'\multicolumn{3}{c}{'+RNAME[g]+'}' for g in R)+r' \\',
         r'\cmidrule(lr){2-4}\cmidrule(lr){5-7}\cmidrule(lr){8-10}')
    for label,metrics,names,n in [('main_table',['mae','rmse','tau'],r'MAE & RMSE & $\tau_b$',(2,2,3)),
                         ('secondary_table',['rho','close_error','bias'],r'$\rho$ & Pair loss & Bias',(3,1,2))]:
        best={(g,k):(min if metric in ('mae','rmse','close_error') else max)(stat(g,m,metric) for m in ORDER) for g in R for k,metric in enumerate(metrics) if metric!='bias'}
        tabular(out,label,'l'+'r'*9,[*hdr,'Method & '+' & '.join([names]*3)+r' \\'],
              [[NAME[m]]+[(lambda v,kk: (r'\textbf{'+fmt(v,n[kk])+'}') if (g,kk) in best and v==best[g,kk] else fmt(v,n[kk]))(stat(g,m,k),j) for g in R for j,k in enumerate(metrics)] for m in ORDER])
    tabular(out,'data_table','llrrrrr',[r'Benchmark & Source & Raw rows & Eligible & Items & Groups & Zero \\'],[
        (DNAME[d],'Leaderboard' if v.source=='open' else 'HELM',v.raw_rows,v.rows,v['items'],v.namespaces or '--',v.zero_rows) for d,v in I.iterrows()])
    tabular(out,'stress_table','lrrrrrr',[r' & & \multicolumn{3}{c}{MAE} & \multicolumn{2}{c}{Signed error} \\',
        r'\cmidrule(lr){3-5}\cmidrule(lr){6-7}',r'Benchmark & Targets & Diff. & AIPW & JACK & AIPW & JACK \\'],[
        [DNAME[d], int(D[(D.dataset==d)&(D.regime==q)].n_target.iloc[0])]+[fmt(stat(q,m,k,d=d)) for m,k in
         [('diff','mae'),('aipw','mae'),('jack','mae'),('aipw','bias'),('jack','bias')]] for d in I.index])
    tabular(out,'sensitivity_table','lrrrrrr',[r' & \multicolumn{3}{c}{Uniform} & \multicolumn{3}{c}{Stratified} \\',
             r'\cmidrule(lr){2-4}\cmidrule(lr){5-7}',r'Penalty & AIPW & JACK & $\Delta$ & AIPW & JACK & $\Delta$ \\'],[
             [v]+[fmt(z,3) for s in ('','strat_') for z in (stat(q,s+'aipw'+t),stat(q,s+'jack'+t),
                    delta(q,s+'aipw'+t,s+'jack'+t).delta)] for v in sorted([PLAN['alpha']]+PLAN['ridge_sensitivity'])
                    for t in ('' if v==PLAN['alpha'] else '_'+str(v),)])

    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'axes.spines.right':False,'axes.spines.top':False,
                         'axes.labelsize':10,'axes.titlesize':10,'legend.fontsize':8})
    flow(out,audit)
    pointrows=[]; pmanifest={'snapshot':fingerprint(),'panels':{}}
    def panel(key, ax, unit, measure='macro'):
        pmanifest['panels'][key]={'unit':unit,'population':'Fixed archive targets: '+measure,'independent_unit':'replay block',
                                 'y_min':float(ax.get_ylim()[0]),'y_max':float(ax.get_ylim()[1]),'series':{}}
    def mark(key, name, point, y, label, lo=None, up=None):
        ci=lo is not None
        ax=pmanifest['panels'][key]['series']; val=ax.setdefault(name,{'quantity':'estimate','contrast':label,'points':[],
                                    'support':'all eligible replay blocks (target cohort varies by benchmark or regime)',
                                    'method':'paired replay t' if ci else 'none','interval':'ci' if ci else 'none',
                                    'scope':'pointwise' if ci else 'none','level':.95 if ci else None})
        val['points'].append(str(point))
        pointrows.append(dict(panel=key,series=name,point=str(point),snapshot=fingerprint(),status='measured',estimate=y,
            lower=lo,upper=up,interval='ci' if ci else 'none',scope='pointwise' if ci else 'none',level=.95 if ci else None,
            n_independent=PLAN['seeds'],n_eligible=PLAN['seeds'],n_evaluated=PLAN['seeds'],n_events=None))
    ordered=['macro']+I.index.tolist(); forest=[delta(q,'aipw','jack',d=d) for d in ordered]
    fig,ax=plt.subplots(figsize=(7.25,2.64)); x=np.arange(len(forest));
    ax.axhline(0,color='#34393d',lw=.9); ax.axhline(PLAN['primary']['useful_pp'],color='#64737c',ls='--',lw=.9)
    ends=[f.lower for f in forest]+[f.upper for f in forest]+[0,PLAN['primary']['useful_pp']]
    mn,mx=min(ends),max(ends); pad=.11*(mx-mn); ax.set_ylim(mn-pad,mx+pad)
    for j,row in enumerate(forest):
        ax.vlines(j,row.lower,row.upper,color='#426b85' if j else '#ad4515',lw=1.25)
        ax.plot(j,row.delta,'D' if not j else 'o',ms=4.5,color='#ad4515' if not j else '#426b85')
    ax.set_xticks(x,[DNAME[k] for k in ordered],rotation=44,ha='right',rotation_mode='anchor',fontsize=8.7)
    ax.set_ylabel('AIPW − JACK MAE (pp)'); ax.margins(x=.045); ax.spines['left'].set_color('#555')
    ax.axvline(.5,color='.8',lw=.6); fig.subplots_adjust(left=.114,right=.986,top=.968,bottom=.32)
    panel('forest',ax,'percentage points','frontier benchmarks and macro')
    for d,row in zip(ordered,forest): mark('forest','JACK',d,row.delta,'AIPW minus JACK MAE', row.lower,row.upper)
    fig.savefig(out/'forest.pdf',metadata={'CreationDate':None}); plt.close(fig)

    fig,axs=plt.subplots(2,2,figsize=(7.1,5.30)); vis=['mean','rand_ridge','anchor_ridge','gp_irt','aipw','jack','strat_jack']
    colors=['#555555','#1a65a3','#853b75','#765323','#e28a30','#af4525','#147d70']
    letters='osv^DXP'; styles=[':','--','-.','-.','--','-',':']
    axes=[(axs[0,0],'row','mae','A  Random rows: error'),(axs[0,1],q,'mae','B  Score frontier: error'),
          (axs[1,0],q,'tau','C  Score frontier: rank')]
    for ax,g,k,title in axes:
        vals={m:[stat(g,m,k,b=b) for b in BUDGETS] for m in vis}
        for m,xcol,mk,ls in zip(vis,colors,letters,styles):
            ax.plot(BUDGETS,vals[m],label=NAME[m],color=xcol,marker=mk,linestyle=ls,lw=1.3,ms=4.2)
        ax.set_xticks(BUDGETS); ax.set_title(title,loc='left',fontweight='bold',pad=4)
        ax.set_ylabel('MAE (pp)' if k=='mae' else r'Kendall $\tau_b$')
        if ax is axs[1,0]: ax.set_xlabel('Queried items')
        ax.grid(axis='y',alpha=.18)
        panel(g+'_'+k,ax,'pp' if k=='mae' else 'correlation',g+' macro')
        for m, v in vals.items():
            for b,y in zip(BUDGETS,v): mark(g+'_'+k,m,b,y,'absolute level')
    ax=axs[1,1]; ax.axhline(0,color='#444',lw=.8)
    dx=[(m,bb,delta(q,'aipw',m,b=bb)) for m in ['jack','strat_jack'] for bb in BUDGETS]
    for j,m in enumerate(['jack','strat_jack']):
        this=[(b,r) for mm,b,r in dx if mm==m]; xx=np.array([b for b,r in this])+(-1.35 if j==0 else 1.35)
        ax.vlines(xx,[r.lower for b,r in this],[r.upper for b,r in this],color=colors[-2+j],lw=1.25)
        ax.plot(xx,[r.delta for b,r in this],color=colors[-2+j],marker=letters[-2+j],ls=styles[-2+j],ms=4.2)
    ax.set(xticks=BUDGETS,xlabel='Queried items',ylabel='AIPW − method MAE (pp)')
    ax.set_title('D  Score frontier: paired gain',loc='left',fontweight='bold',pad=4)
    panel('gain',ax,'pp',q+' macro')
    for m,b,r in dx: mark('gain',m,b,r.delta,'AIPW minus method MAE',r.lower,r.upper)
    handles,labels=axs[0,0].get_legend_handles_labels()
    fig.legend(handles,labels,ncol=4,loc='lower center',bbox_to_anchor=(.51,.008),frameon=False,columnspacing=1.4)
    fig.subplots_adjust(left=.116,right=.98,bottom=.19,top=.94,hspace=.40,wspace=.34)
    fig.savefig(out/'curves.pdf',metadata={'CreationDate':None}); plt.close(fig)
    pd.DataFrame(pointrows).to_csv(audit/'points.csv',index=False)
    (audit/'panels.json').write_text(json.dumps(pmanifest,indent=2)+'\n')

    d0=delta(q,'aipw','jack'); ds=delta(q,'aipw','strat_jack'); n=len(I)
    receipts=[json.loads((raw/f'{d}.receipt.json').read_text()) for d in I.index]
    wall=float(re.findall(r'wall_seconds_total ([\d.]+)',logfile.read_text())[-1]); cpu=sum(v['cpu_seconds'] for v in receipts)
    diagnostics={}
    for rid in ('aipw','jack','strat_jack','rand_ridge','anchor_ridge','gp_irt'):
        zz=BY[(BY.budget==P)&(BY.method==rid)]
        diagnostics[rid]=zz.assign(absbias=lambda f:f.bias_pp.abs()).groupby('dataset').absbias.mean().mean()
    macros={
        'benchmarks':len(I),'strata':PLAN['strata'],'alpha':PLAN['alpha'],'budgets':','.join(map(str,BUDGETS)),
        'close-gap':2,'reps':PLAN['seeds'],'margin':fmt(PLAN['primary']['useful_pp']), 'primary-budget':P,
        'sens-alphas':' and '.join(map(str,PLAN['ridge_sensitivity'])),'wall-min':fmt(wall/60,1),
        'cpu-min':fmt(cpu/60,1),'rss-mib':round(max(v['max_rss_KiB'] for v in receipts)/1024),
        'n-complete':sum(r['completed'] for r in receipts),'n-cells':len(blocks),
        'n-model-min':int(I.rows.min()),'n-model-max':int(I.rows.max()),'n-item-min':int(I['items'].min()),
        'n-item-max':int(I['items'].max()),'b-min-share':fmt(P/I['items'].max()*100,2),'b-max-share':fmt(P/I['items'].min()*100,2),
        'frontier-gap':fmt(d0.delta,3),'frontier-lo':fmt(d0.lower,3),'frontier-hi':fmt(d0.upper,3),
        'strat-gap':fmt(ds.delta,3),'strat-lo':fmt(ds.lower,3),'strat-hi':fmt(ds.upper,3),
        'frontier-score-sd':fmt(D[D.regime==q].groupby('dataset').score_sd_pp.mean().mean()),
        'row-score-sd':fmt(D[D.regime=='row'].groupby('dataset').score_sd_pp.mean().mean()),
        'rank-constant':int(blocks[(blocks.budget==P)&blocks.method.isin(ORDER)].rank_constant.sum()),
        'smin':int(D[D.regime=='organization'].n_target.min()),'smax':int(D[D.regime=='organization'].n_target.max()),
        'model-group-min':int(D[D.regime=='organization'].target_namespaces.min()),
        'model-group-max':int(D[D.regime=='organization'].target_namespaces.max()),
    }
    for g in R:
        for m in ORDER:
            for k in ('mae','rmse','bias','rho','tau','close_error','range_out'):
                macros[f'{g}/{m}/{k}']=fmt(stat(g,m,k),3 if k in ('rho','tau') else 2)
    for m, val in diagnostics.items(): macros['abs-mc-bias/'+m]=fmt(val)
    for tag,u,v,metric in [('mean-gain','mean','jack','mae'),('design-gain','mean','strat_mean','mae'),
            ('jack-strat','jack','strat_jack','mae'),('strat-swap','strat_aipw','strat_jack','mae'),
            ('fixdiff-jack','diff','jack','mae'),('stratdiff-jack','strat_diff','strat_jack','mae'),
            ('bias-gap','aipw','jack','bias')]:
        for g in R:
            d=delta(g,u,v,k=metric)
            for key,col in [('gap','delta'),('lo','lower'),('hi','upper')]: macros[f'{tag}/{g}/{key}']=fmt(d[col],3)
    for g in R:
        d=delta(g,'aipw','jack')
        for key,col in [('gap','delta'),('lo','lower'),('hi','upper')]: macros[f'aipw-jack/{g}/{key}']=fmt(d[col],3)
    for m in ('aipw','jack','strat_aipw','strat_jack'):
        zz=BY[(BY.budget==P)&(BY.method==m)].assign(v=lambda f:f.sd_pp**2)
        macros['sampling-rms/'+m]=fmt(np.sqrt(zz.groupby('dataset').v.mean().mean()))
    macros['frontier-targets']=int(D[(D.regime==q)&(D.rep==0)].n_target.sum())
    macros['figure-musr-delta']=fmt(delta(q,'aipw','jack',d='musr').delta,3)
    macros['figure-musr-lower']=fmt(delta(q,'aipw','jack',d='musr').lower,3)
    macros['figure-musr-upper']=fmt(delta(q,'aipw','jack',d='musr').upper,3)
    major={'frontier-gap':d0.delta,'frontier-lo':d0.lower,'frontier-hi':d0.upper,'strat-gap':ds.delta,'strat-lo':ds.lower,'strat-hi':ds.upper}
    with (out/'numbers.tex').open('w') as f:
        for k,v in macros.items():
            token=r'\claimnum{'+k+'}{'+str(v)+'}' if k in major else str(v)
            if re.fullmatch(r'-\d+\.\d+',str(v)): token=r'\ensuremath{'+token+'}'
            f.write(r'\expandafter\def\csname stat:'+k+r'\endcsname{'+token+'}\n')
    claims=[]; vals=[]
    for ID,value in major.items():
        vals.append(dict(row_id=ID,arm='jack' if ID.startswith('frontier') else 'strat_jack',metric=ID,unit='pp',split=q,
                         cohort='benchmark macro',denominator='replay block',n=PLAN['seeds'],aggregation='paired',scope='frontier-50',value=float(value)))
        claims.append(dict(id=ID,value_row=ID,op='identity',digits=3))
    (audit/'number_claims.json').write_text(json.dumps(claims,indent=2)+'\n')
    (audit/'number_rows.json').write_text(json.dumps(vals,indent=2)+'\n')
    print('rendered',len(pointrows),'quantitative marks and',len(macros),'number macros')

if __name__=='__main__':
    app=argparse.ArgumentParser()
    app.add_argument('--analysis',type=Path,default=ROOT/'results/analysis')
    app.add_argument('--raw',type=Path,default=ROOT/'results/raw')
    app.add_argument('--out',type=Path,default=ROOT/'paper/generated')
    app.add_argument('--audit',type=Path,default=ROOT/'results/view_audit')
    app.add_argument('--logfile',type=Path,default=ROOT/'results/production.log')
    o=app.parse_args(); generate(o.analysis,o.raw,o.out,o.audit,o.logfile)
