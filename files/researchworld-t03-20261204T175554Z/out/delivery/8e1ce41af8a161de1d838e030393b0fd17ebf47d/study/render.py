"""Render every data-derived paper display from study/analyze.py summaries."""
from argparse import ArgumentParser
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, FixedLocator, NullLocator
import numpy as np
import pandas as pd

SETS = {'german':'German Credit','acs_ca':'ACS--CA','acs_tx':'ACS--TX','diabetes':'Pima Diabetes'}
MODELS = {'tree':'Boosted trees','neural':'MLP'}
METHOD = {'kernel':'Kernel','leverage':'Leverage','permutation':'Permutation','kernel10':'Kernel--10'}
STYLE = {'kernel':('#00638e','o','-'),'leverage':('#bd4600','s','-'),
         'permutation':('#23774b','^','-'),'kernel10':('#632b80','d',':')}
GATES = {'single':('Single margin','#00638e','o'), 'mean':('Split mean margin','#bd4600','s'),
         'confirm':('Split confirmation','#23774b','^')}
BUDGET = [40,80,160,320,640]
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'axes.titlesize':8.5,
                     'axes.labelsize':8.5,'legend.fontsize':8,'pdf.fonttype':42,
                     'xtick.labelsize':8,'ytick.labelsize':8,'axes.spines.right':False,
                     'axes.spines.top':False,'axes.linewidth':.6})


def select(t, **terms):
    for k,v in terms.items():
        t = t[t[k]==v]
    return t


def highlight(ax, cut=.05):
    ax.axhline(cut,color='0.35',linestyle=(0,(4,3)),lw=.8,zorder=0)
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1,decimals=0))
    ax.grid(axis='y',lw=.4,color='.87',zorder=0)


def layout():
    fig, ax = plt.subplots(2,4,figsize=(5.5,3.05),sharey='col',sharex=True)
    fig.subplots_adjust(left=.124,right=.969,bottom=.195,top=.83,wspace=.31,hspace=.31)
    return fig, ax


def budget_plot(t,dest):
    fig, axs = layout()
    full_ceiling = max(.11,np.ceil(t.wrong_hi.max()*10)/10+.01)
    zoom_ceiling = max(.062,np.ceil(t[t.dataset!='german'].wrong_hi.max()*50)/50+.003)
    fig.supylabel('Wrong signed reason',x=.01,fontsize=8.5)
    for i,(model,modelname) in enumerate(MODELS.items()):
        for j,(ds,dsname) in enumerate(SETS.items()):
            a=axs[i,j]
            highlight(a)
            ceiling = full_ceiling if j==0 else zoom_ceiling
            a.set_ylim(-.03*ceiling,ceiling)
            a.set_yticks(np.arange(0,ceiling,.1 if j==0 else .02))
            a.tick_params(axis='y',labelleft=(j<2))
            a.set_xscale('log',base=2)
            a.xaxis.set_major_locator(FixedLocator([40,160,640]))
            a.set_xticks([40,160,640],labels=['40','160','640'])
            a.xaxis.set_minor_locator(NullLocator())
            a.set_xlim(32,780)
            if i==0:
                a.set_title(dsname.replace('--','–'),pad=5)
            if j==0:
                a.text(.96,.95,modelname,transform=a.transAxes,va='top',ha='right',fontsize=8)
            for method,name in METHOD.items():
                b=select(t,dataset=ds,model=model,method=method).sort_values('cap')
                if not b.empty:
                    co,ma,ls=STYLE[method]
                    a.fill_between(b.cap,b.wrong_lo,b.wrong_hi,color=co,alpha=.11,linewidth=0)
                    a.plot(b.cap,b.wrong,color=co,marker=ma,ms=3,linestyle=ls,lw=1,label=name.replace('--','–'))
    fig.legend(*axs[0,0].get_legend_handles_labels(),loc='upper center',ncols=4,frameon=False,
               bbox_to_anchor=(.55,1.00),columnspacing=1.2,handlelength=1.6)
    fig.supxlabel('Interior coalition cap per explanation',y=.025,fontsize=8.5)
    fig.savefig(dest/'budget.pdf')
    plt.close(fig)


def gate_plot(curve,picked,dest):
    fig,axs=layout()
    curve=select(curve,method='leverage',cap=80)
    picked=select(picked,method='leverage',cap=80)
    # Sparse curve points may be extreme by construction. Keep every nonempty
    # operating point visible, without implying low risk for empty releases.
    full_ceiling = max(.13,np.ceil(10*max(curve.wrong.max(),picked.wrong_hi.max()))/10+.01)
    zoom_max = max(curve[curve.dataset!='german'].wrong.max(),picked[picked.dataset!='german'].wrong_hi.max())
    zoom_ceiling = max(.062,np.ceil(zoom_max*50)/50+.003)
    for i,(model,modelname) in enumerate(MODELS.items()):
        for j,(ds,dsname) in enumerate(SETS.items()):
            a=axs[i,j]
            ceiling = full_ceiling if j==0 else zoom_ceiling
            a.set_xlim(-.04,1.075); a.set_ylim(-.03*ceiling,ceiling)
            a.set_xticks([0,.5,1],labels=['0','50','100'])
            a.set_yticks(np.arange(0,ceiling,.05 if j==0 else .02))
            a.tick_params(axis='y',labelleft=(j<2))
            highlight(a)
            if i==0:
                a.set_title(dsname.replace('--','–'),pad=5)
            if j==0:
                a.text(.96,.96,modelname,transform=a.transAxes,ha='right',va='top',fontsize=8)
            for gate,(label,co,mark) in GATES.items():
                b=select(curve,dataset=ds,model=model,gate=gate).sort_values('threshold')
                a.plot(b.coverage,b.wrong,color=co,marker=mark,ms=2,lw=.85,alpha=.75,label=label)
                p=select(picked,dataset=ds,model=model,gate=gate).iloc[0]
                if p.coverage>0:
                    a.plot(p.coverage,p.wrong,mark,ms=5,color=co,mec='white',mew=.45,zorder=8)
                    a.vlines(p.coverage,p.wrong_lo,p.wrong_hi,color=co,lw=.75,zorder=4)
    fig.legend(*axs[0,0].get_legend_handles_labels(),loc='upper center',ncols=3,frameon=False,
               bbox_to_anchor=(.55,1.00),columnspacing=1.0,handlelength=1.6)
    fig.supylabel('Wrong among released',x=.01,fontsize=8.5)
    fig.supxlabel('Audit release coverage (%)',y=.025,fontsize=8.5)
    fig.savefig(dest/'policy.pdf'); plt.close(fig)


def pct(x,digits=1):
    return '---' if pd.isna(x) else f'{100*x:.{digits}f}'


def interval(p,field, digits=1):
    return f'{pct(p[field],digits)} [{pct(p[field+"_lo"],digits)}, {pct(p[field+"_hi"],digits)}]'


def table(dest,name,rows):
    body=''.join(' & '.join(map(str,row))+r'\\%'+'\n' for row in rows)
    (dest/(name+'.tex')).write_text(r'\expandafter\def\csname auditrows'+name+r'\endcsname{%'+'\n'+body+'}\n')


def paper_tables(tables,dest):
    b,g,p,c,t,bg,o=(tables[k] for k in ('budget','gap','policy','risk_curves','timing','background','models'))
    rows=[]
    for ds,name in SETS.items():
        x=select(o,dataset=ds,model='tree').iloc[0]
        y=select(o,dataset=ds,model='neural').iloc[0]
        rows.append([name,int(x.n),int(x.d),int(x.n_train),int(x.n_val),int(x.n_cal),int(x.n_audit),
                     f'{x.auroc:.3f}',f'{y.auroc:.3f}'])
    table(dest,'cohorts',rows)
    rows=[]; gaprows=[]; polrows=[]
    for ds,name in SETS.items():
        for family in MODELS:
            label = 'GBT' if family=='tree' else 'MLP'
            x=select(b,dataset=ds,model=family,cap=80,method='leverage').iloc[0]
            h=select(bg,dataset=ds,model=family).iloc[0]
            rows.append([name,label,pct(x.wrong),pct(x.pair_agreement),interval(x,'wrong_given_agree'),
                         pct(x.top3_overlap),pct(x.p90_case_median_rel_l2),interval(h,'swap')])
            f=select(g,dataset=ds,model=family,cap=80,method='leverage').sort_values('gap_lo')
            gaprows.append([name,label]+[f'{pct(r.wrong)} ({int(r.n)})' for r in f.itertuples()])
            pm=select(p,dataset=ds,model=family,cap=80,method='leverage')
            polrows.append([name,label]+[f'{pct(a.coverage)} / {pct(a.wrong)}' for k in GATES
                                        for a in [pm[pm.gate==k].iloc[0]]])
    table(dest,'repeat_background',rows)
    table(dest,'gap',gaprows)
    table(dest,'policy',polrows)
    for ds,name in SETS.items():
        for family in MODELS:
            a=select(b,dataset=ds,model=family)
            rows=[]
            for method,label in METHOD.items():
                for q in BUDGET:
                    y=select(a,method=method,cap=q)
                    if y.empty:
                        continue
                    x=y.iloc[0]
                    rows.append([label,q,interval(x,'wrong'),pct(x.pair_agreement),pct(x.wrong_and_agree),
                                 pct(x.top3_overlap),pct(x.median_case_median_rel_l2),pct(x.not_identified),
                                 f'{x.avg_queries:.0f}'])
            table(dest,f'grid_{ds}_{family}',rows)
    rows=[]
    for ds,name in SETS.items():
        for family in MODELS:
            x=select(t,dataset=ds,model=family)
            latency=lambda method,q: (select(x,method=method,cap=q).iloc[0].median_ms
                                      if not select(x,method=method,cap=q).empty else np.nan)
            vals=[latency(m,80) for m in ('kernel','leverage','permutation')]
            vals+=[latency('leverage',640),latency('tree_exact',0)]
            rows.append([name, 'GBT' if family=='tree' else 'MLP']+[f'{v:.2f}' if np.isfinite(v) else '---' for v in vals])
    table(dest,'latency',rows)
    if 'background_size' in tables:
        sizes = tables['background_size']
        rows = []
        for ds,name in SETS.items():
            for family in MODELS:
                s = select(sizes,dataset=ds,model=family).sort_values('size')
                big = s.iloc[-1]
                rows.append([name,'GBT' if family=='tree' else 'MLP',
                             *[pct(v) for v in s.swap],
                             interval(big,'delta_from_32')])
        table(dest,'background_size',rows)


def paper_numbers(tables, verification, dest):
    b,g,p,t,bg,o,c=(tables[k] for k in ('budget','gap','policy','timing','background','models','contrasts'))
    point=lambda tab,**kwargs:select(tab,**kwargs).iloc[0]
    pp=lambda x:f'{100*x:.1f}\\%'
    rng=lambda x:f'{100*x.min():.1f}--{100*x.max():.1f}\\%'
    ci=lambda row,k: f'{pp(row[k])} [{100*row[k+"_lo"]:.1f}, {100*row[k+"_hi"]:.1f}]'
    delta=lambda row,k,digits=1: (f'{100*row[k]:.{digits}f} pp '
                                  f'[{100*row[k+"_lo"]:.{digits}f}, {100*row[k+"_hi"]:.{digits}f}]')
    ms=lambda x:f'{x.min():.2f}--{x.max():.2f} ms'
    sci=lambda x: '$'+f'{x:.2e}'.split('e')[0]+r'\times 10^{'+str(int(f'{x:.2e}'.split('e')[1]))+'}$'
    lev=select(b,method='leverage',cap=80)
    germ=select(b,dataset='german')
    g80=select(g,method='leverage',cap=80)
    s=point(germ,model='neural',method='kernel10',cap=640)
    d=point(germ,model='neural',method='kernel',cap=640)
    pc=select(p,method='leverage',cap=80,dataset='german',model='neural')
    one=point(pc,gate='single'); two=point(pc,gate='confirm')
    disc=lambda r:pp(r.coverage)+' coverage at '+pp(r.wrong)+' error'
    gc=select(c,method='leverage',cap=80,dataset='german',kind='policy')
    ab=point(c,model='neural',dataset='german',cap=640,left='kernel10',right='kernel')
    tight=select(c,dataset='german',cap=40,left='leverage',right='permutation')
    concentration=point(lev,dataset='german',model='neural')
    z={
        'LevEightyRange':rng(lev.wrong), 'LevEightyBootPass':int((lev.wrong_hi < .05).sum()),
        'LevEightyCPPass':int((lev.first_seed_cp_hi < .05).sum()),
        'GermanLevEightyFirst':pp(point(lev,dataset='german',model='neural').first_seed_cp_hi),
        'GermanLevFortyTree':ci(point(germ,model='tree',method='leverage',cap=40),'wrong'),
        'GermanLevFortyNeural':ci(point(germ,model='neural',method='leverage',cap=40),'wrong'),
        'GermanPermFortyTree':ci(point(germ,model='tree',method='permutation',cap=40),'wrong'),
        'GermanPermFortyNeural':ci(point(germ,model='neural',method='permutation',cap=40),'wrong'),
        'GermanFortyTreeDelta':delta(point(tight,model='tree'),'delta_wrong'),
        'GermanFortyNeuralDelta':delta(point(tight,model='neural'),'delta_wrong'),
        'GermanEightyConcentration':round(concentration.case_wrong_fraction_ge_half*concentration.n),
        'GermanKernelRank':pp(point(germ,model='neural',method='kernel',cap=40).not_identified),
        'GermanLevRank':pp(point(germ,model='neural',method='leverage',cap=40).not_identified),
        'SparseLargeErr':ci(s,'wrong'), 'DenseLargeErr':ci(d,'wrong'),
        'SparseLargeAgree':pp(s.pair_agreement), 'SparseLargeWrongAgree':pp(s.wrong_given_agree),
        'SparseUnanimous':int(s.cases_unanimous_wrong), 'SparseDelta':delta(ab,'delta_wrong'),
        'GapSmallRange':rng(select(g80,gap_lo=0).wrong),
        'GapLargerMax':pp(g80[g80.gap_lo>=.02].wrong.max()),
        'LeverageTopMin':pp(lev.top3_overlap.min()),'LeverageVecRange':rng(lev.p90_case_median_rel_l2),
        'SplitTreeRiskDelta':delta(point(gc,model='tree',left='mean_ungated',right='single_ungated'),'delta_wrong'),
        'SplitNeuralRiskDelta':delta(point(gc,model='neural',left='mean_ungated',right='single_ungated'),'delta_wrong'),
        'SingleCoverageRisk':disc(one),'ConfirmCoverageRisk':disc(two),
        'ConfirmCoverageDelta':delta(point(gc,model='neural',left='confirm',right='single'),'delta_coverage'),
        'ConfirmRiskDelta':delta(point(gc,model='neural',left='confirm',right='single'),'delta_wrong',2),
        'SingleAltMismatch':ci(one,'alt_disagreement'),
        'BgSwapRange':rng(bg.swap),'BgPoolRange':rng(bg.pooled),
        'ExactTreeMs':ms(select(t,method='tree_exact').median_ms),
        'LevTreeMs':ms(select(t,method='leverage',cap=80,model='tree').median_ms),
        'LevNeuralMs':ms(select(t,method='leverage',cap=80,model='neural').median_ms),
        'CpuMinutes':f'{o.cpu_s.sum()/60:.1f}',
        'MaxEff':sci(o.efficiency.max()), 'MaxVerify':sci(max(a['max_abs_error'] for a in verification)),
    }
    if 'background_size' in tables:
        sizes=tables['background_size']
        big=select(sizes,size=128)
        base=select(sizes,size=32)
        z.update(BgLargeRange=rng(big.swap),BgLargeAnyRange=rng(big.at_least_one),
                 BgPrimaryAnyRange=rng(base.at_least_one),
                 BgLowerPoint=int((big.delta_from_32<0).sum()),
                 BgLowerInterval=int((big.delta_from_32_hi<0).sum()),
                 BgSweepAnchorMax=sci(big.anchor_max_abs_error.max()),
                 BgSweepEffMax=sci(big.efficiency_max_abs_error.max()),
                 BgSweepMinutes=f'{big.cpu_s.sum()/60:.1f}')
    (dest/'numbers.tex').write_text('% Generated by study/render.py from the result artifact.\n'+''.join(
        f'\\newcommand{{\\{k}}}{{{v}}}\n' for k,v in z.items()))


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--summary',type=Path,default=Path('results/summary'))
    p.add_argument('--verification',type=Path,default=Path('results/verification.json'))
    p.add_argument('--out',type=Path,default=Path('paper/generated'))
    args=p.parse_args(); args.out.mkdir(parents=True,exist_ok=True)
    tabs={f.stem:pd.read_csv(f) for f in args.summary.glob('*.csv')}
    budget_plot(tabs['budget'],args.out)
    gate_plot(tabs['risk_curves'],tabs['policy'],args.out)
    paper_tables(tabs,args.out)
    paper_numbers(tabs,json.loads(args.verification.read_text()),args.out)
