"""Generate every paper figure/table and result macro from the completed analysis."""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

from .run import POP, SCORES
from .summarize import load

LABELS = ['Dirichlet · interior','Dirichlet · near face','Log-ratio normal · interior',
          'Log-ratio normal · near face','Equal-scale control · near face']
COLORS = ('#006a9c','#a94100','#822880')
SYMBOLS = ('o','^','s')
plt.rcParams.update({'font.size':9.1,'axes.spines.top':False,'axes.spines.right':False,
                     'pdf.fonttype':42,'axes.labelsize':9.2,'figure.facecolor':'white'})


def get(exp,name):
    with (exp/f'{name}.csv').open(newline='') as f:
        rows=list(csv.DictReader(f))
    keys=tuple(k for k in rows[0] if k not in ('est','lo','hi','batches','theory','events'))
    return {tuple(r[k] for k in keys):r for r in rows}


def bars(ax,r,y,color,symbol):
    m,l,h=(100*float(r[k]) for k in ('est','lo','hi'))
    ax.errorbar(m,y,xerr=[[m-l],[h-m]],fmt=symbol,ms=4.1,color=color,elinewidth=1.02,capsize=1.8)


def save(fig, out):
    fig.savefig(out,bbox_inches='tight',pad_inches=.035,metadata={'CreationDate':None,'ModDate':None})
    plt.close(fig)


def coverage(rel,n,out):
    fig,axs=plt.subplots(2,3,figsize=(6.72,4.14),sharey=True,sharex=True)
    for row,cal in enumerate(('pooled','stratified')):
        for j,grp in enumerate(('common','rare','marginal')):
            ax=axs[row,j]
            ax.set_title(f'{cal.title()} · {grp}',loc='left',fontweight='bold',fontsize=9.1)
            for i,pop in enumerate(POP):
                for s,sc in enumerate(SCORES[:3]):
                    bars(ax,rel[(pop,str(n),sc,cal,grp,'mean')],i+(s-1)*.20,COLORS[s],SYMBOLS[s])
            ax.axvline(90,ls='--',lw=.88,c='#494949',zorder=-1)
            ax.grid(axis='x',color='#dedede',lw=.58)
            ax.set_yticks(range(5),LABELS)
            ax.tick_params(axis='both',length=0,pad=4)
            ax.set_xlim(0,101)
            ax.set_xticks([0,30,60,90])
    axs[0,0].set_ylim(4.55,-.55)
    fig.supxlabel('Mean achieved coverage (%)',x=.62,y=.096)
    fig.subplots_adjust(left=.30,right=.99,bottom=.21,top=.93,hspace=.44,wspace=.13)
    handles=[Line2D([],[],marker=s,color=c,ls='none',label=l,ms=5)
             for s,c,l in zip(SYMBOLS,COLORS,SCORES[:3])]
    fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.62,-.010),ncol=3,frameon=False)
    save(fig,out)


def shape(cmp,out):
    fig,axs=plt.subplots(1,3,figsize=(6.75,3.77),sharey=True)
    colors=['#006a9c','#a94100']; symbols=['o','s']
    for ax,(a,b) in zip(axs,(('Aitchison','Area oracle'),('Hellinger','TV'),('Aitchison','TV'))):
        ax.axvline(0,ls='--',lw=.88,c='#494949',zorder=-1)
        ax.set_title(f'{a} − {b}',loc='left',fontsize=9,fontweight='bold')
        ax.grid(axis='x',color='#dedede',lw=.58)
        for i,pop in enumerate(POP[:4]):
            for g,grp in enumerate(('common','rare')):
                for f,ref in enumerate(('uniform','logratio')):
                    bars(ax,cmp[(pop,grp,ref,a,b)],2*i+g+(f-.5)*.28,colors[f],symbols[f])
        ax.tick_params(axis='both',length=0,pad=3)
        for y in (1.5,3.5,5.5):
            ax.axhline(y,c='#ececec',lw=.7,zorder=-2)
        ax.set_xscale('symlog',linthresh=.5)
        ax.set_xlim(-62,118)
        ax.set_xticks([-50,0,50],['−50','0','50'])
        ax.set_xticks([-5,-.5,.5,5],minor=True)
        ax.grid(axis='x',which='minor',color='#f0f0f0',lw=.54)
    axs[0].set_yticks(range(8),[f'{p} · {g}' for p in POP[:4] for g in ('common','rare')])
    axs[0].set_ylim(7.55,-.55)
    fig.supxlabel('Matched-content mass difference (percentage points)',x=.57,y=.12)
    fig.subplots_adjust(left=.19,right=.98,top=.91,bottom=.22,wspace=.17)
    fig.legend(handles=[Line2D([],[],marker=s,color=c,ls='none',label=l,ms=5)
                        for s,c,l in zip(symbols,colors,['Uniform area','Log-ratio reference'])],
               loc='lower center',bbox_to_anchor=(.57,-.006),ncol=2,frameon=False)
    save(fig,out)


def fmt(x, d=1):
    num=round(100*float(x),d)
    return f'{num if num else 0:.{d}f}'.replace('-',r'\ensuremath{-}')


def interval(r,d=1):
    if r is None:
        return r'\textemdash'
    m,l,h=(fmt(r[k],d) for k in ('est','lo','hi'))
    return f'{m} [{l}, {h}]'


def theory_table(rel,out):
    lines=[r'\begin{tabular}{llrrr}',r'\toprule',
           r'$n$ & Population & Mean content (\%) & Below 85\% (\%) & Full simplex (\%) \\',r'\midrule']
    for n in ('100','1000'):
        for p in ('Theory',)+POP:
            rs=[rel[((POP[0] if p=='Theory' else p),n,'Aitchison','stratified','rare',m)] for m in ('mean','tail','full')]
            items=[fmt(r['theory'],2) if p=='Theory' else interval(r) for r in rs]
            if p=='Theory' and n=='1000':
                mant, exp = f"{100*float(rs[-1]['theory']):.2e}".split('e')
                items[-1]=rf'${mant}\times10^{{{int(exp)}}}$'
            lines.append(' & '.join([n,p]+items)+r' \\')
        lines.append(r'\midrule' if n=='100' else r'\bottomrule')
    out.write_text('\n'.join(lines+[r'\end{tabular}'])+'\n')


def deploy_table(dep,out):
    lines=[r'\begin{tabular}{@{}lrrrr@{}}',r'\toprule',
           r'& \multicolumn{2}{c}{Uniform area (\%)} & \multicolumn{2}{c}{Log-ratio reference (\%)} \\',
           r'Population & $n=100$ & $n=1000$ & $n=100$ & $n=1000$ \\',r'\midrule']
    for p in POP:
        items=[interval(dep[(p,n,'Aitchison','stratified','rare',f)],2) for f in ('uniform','logratio') for n in ('100','1000')]
        lines.append(' & '.join([p]+items)+r' \\')
    out.write_text('\n'.join(lines+[r'\bottomrule',r'\end{tabular}'])+'\n')


def audit_table(exp,out):
    labels={'rare content':'Rare content', 'content at coarse matched radius':r'Fine content at coarse matched radius vs. 90\%',
            'matched mass':'Matched mass (all scores and references)',
            'uniform: Aitchison minus Area oracle':'Aitchison minus oracle (uniform)',
            'logratio: Aitchison minus Area oracle':'Aitchison minus oracle (log-ratio)',
            'logratio Aitchison integration (coarse)':'Coarse log-ratio mass vs. analytic mass at same radius',
            'logratio Aitchison integration (fine)':'Fine log-ratio mass vs. analytic mass at same radius',
            'L-edge Aitchison coverage vs analytic':'L-edge Aitchison content vs. analytic content'}
    lines=[r'\begin{tabular}{lrrr}',r'\toprule',r'Quantity & Entries & Mean abs.\ (pp) & Max abs.\ (pp) \\',r'\midrule']
    with (exp/'audit.csv').open() as f:
        rs={r['metric']:r for r in csv.DictReader(f)}
    for k,l in labels.items():
        r=rs[k]
        lines.append(' & '.join([l,r['entries'],fmt(r['avg_abs'],3),fmt(r['max_abs'],3)])+r' \\')
    out.write_text('\n'.join(lines+[r'\bottomrule',r'\end{tabular}'])+'\n')
    return (round(float(rs['rare tail indicator']['avg_abs'])*int(rs['rare tail indicator']['entries'])),
            int(rs['rare tail indicator']['entries']),
            *(rs[f'{ref}: L-edge rare oracle sensitivity'] for ref in ('uniform','logratio')))


def macros(rel,delta,cmp,tail_audit,out):
    def ext(rows,k,fun):
        return fmt(fun(float(r[k]) for r in rows))
    diff=[delta[(p,'1000',s,'rare')] for p in POP[:4] for s in SCORES[:3]]
    control=[delta[(POP[4],'1000',s,'rare')] for s in SCORES[:3]]
    marg=[rel[(p,'1000',s,'pooled','marginal','mean')] for p in POP for s in SCORES[:3]]
    th=[rel[('D-edge',n,'Aitchison','stratified','rare',m)]['theory'] for n in ('100','1000') for m in ('full','tail')]
    vals=dict(GainRange=ext(diff,'est',min)+' to '+ext(diff,'est',max),
              GainMinLo=ext(diff,'lo',min), ControlLo=ext(control,'lo',min), ControlHi=ext(control,'hi',max),
              PooledMargRange=ext(marg,'est',min)+' to '+ext(marg,'est',max),
              SmallFull=fmt(th[0],1), SmallTail=fmt(th[1],1), LargeTail=fmt(th[3],1),
              LargeACMarg=interval(rel[('L-edge','1000','Aitchison','pooled','marginal','mean')]),
              LargeACRare=interval(rel[('L-edge','1000','Aitchison','pooled','rare','mean')]),
              LargeACStr=interval(rel[('L-edge','1000','Aitchison','stratified','rare','mean')]),
              ControlPoolTail=interval(rel[('L-equal','1000','Aitchison','pooled','rare','tail')]),
              ControlStratTail=interval(rel[('L-equal','1000','Aitchison','stratified','rare','tail')]),
              ShapeRareU=interval(cmp[('L-edge','rare','uniform','Aitchison','Area oracle')],3),
              ShapeRareL=interval(cmp[('L-edge','rare','logratio','Aitchison','Area oracle')],2),
              AcheD=interval(cmp[('D-edge','rare','uniform','Aitchison','TV')],2),
              AcheLog=interval(cmp[('L-edge','rare','uniform','Aitchison','TV')],2),
              HEDir=interval(cmp[('D-edge','rare','uniform','Hellinger','TV')],2),
              HEDirL=interval(cmp[('D-edge','rare','logratio','Hellinger','TV')],2),
              FineU=fmt(tail_audit[2]['mean_fine'],3), FineL=fmt(tail_audit[3]['mean_fine'],2),
              CoarseU=fmt(tail_audit[2]['mean_coarse'],3), CoarseL=fmt(tail_audit[3]['mean_coarse'],2),
              TailChanged=str(tail_audit[0]), TailEntries=str(tail_audit[1]))
    out.write_text(''.join('\\newcommand{\\'+k+'}{'+v+'}\n' for k,v in vals.items()))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('exp',type=Path)
    ap.add_argument('out',type=Path)
    a=ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    load(a.exp)
    r,d,c,v=(get(a.exp,k) for k in ('reliability','delta','shape_diff','deployed_mass'))
    for n in ('100','1000'):
        coverage(r,n,a.out/f'coverage_{n}.pdf')
    shape(c,a.out/'shape.pdf')
    theory_table(r,a.out/'theory.tex')
    deploy_table(v,a.out/'deploy.tex')
    tail_audit=audit_table(a.exp,a.out/'audit.tex')
    macros(r,d,c,tail_audit,a.out/'numbers.tex')


if __name__=='__main__':
    main()
