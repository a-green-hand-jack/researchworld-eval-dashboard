"""Generate every paper display and repeated headline string from keyed results."""
import argparse, csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from reduce import write_csv, write_json
from experiment import CELLS, SYN, REAL, METHODS as BASE_METHODS
METHODS=BASE_METHODS[:2]+('bet',)+BASE_METHODS[2:]

LABELS=dict(zip(SYN+REAL,['Flat','Bend .20','Bend .40','Bend .495','Affine','Rare','Wine','Red','White']))
MS=dict(zip(METHODS,['HG','Err','Bet','F2','S4','F4','Wald','Fix','GREG','Post']))

def load(p,key):
    with p.open() as f: return {tuple(r[k] for k in key):r for r in csv.DictReader(f)}

def main(inp,out):
    out.mkdir(exist_ok=True,parents=True)
    s=load(inp/'summary.csv',('cell','method')); s.update(load(inp/'bet_summary.csv',('cell','method')))
    d=load(inp/'contrasts.csv',('cell','candidate','reference')); d.update(load(inp/'bet_contrasts.csv',('cell','candidate','reference')))
    assert len(s)==len(CELLS)*len(METHODS)
    display=[]; source=[]
    def tabval(name,row,col,val,unit):
        num=f'{val:.2f}'; props=dict(table=name,row=row,column=col,unit=unit,status='observed',used=6000,planned=6000)
        source.append(dict(**props,value=val)); display.append(dict(**props,value=num)); return num
    def v(c,m,stat): return 100*float(s[c,m][stat])
    def gain(c,a,b,k): return 100*float(d[c,a,b][k])
    def table(name,cells,stat):
        outrows=[r'\begin{tabular}{lr'+'r'*len(METHODS)+'}',r'\toprule',r'& & \multicolumn{6}{c}{Finite-sample valid} & \multicolumn{4}{c}{Wald approximations} \\',
                 r'\cmidrule(lr){3-8}\cmidrule(lr){9-12}', 'Frame & $n$ & '+' & '.join(MS[m] for m in METHODS)+r' \\ \midrule']
        for f,n in cells:
            c=f'{f}-{n}'; unit='pp' if stat=='width' else 'percent'
            outrows.append(' & '.join([LABELS[f],str(n)]+[tabval(name,c,m,v(c,m,stat),unit) for m in METHODS])+r' \\')
        (out/(name+'.tex')).write_text('\n'.join(outrows+[r'\bottomrule',r'\end{tabular}','']))
    table('width256',[(f,n) for f,n in CELLS if n==256],'width')
    table('fullwidth',CELLS,'width'); table('fullcoverage',CELLS,'cov')
    rows=[r'\begin{tabular}{llrrr}',r'\toprule',r'Cell & Method & Covered & Coverage (MC interval) & Width \\ \midrule']
    for j,(f,n,methods) in enumerate([('bend495',256,('hg','bet','sidak4','fisher4')),('bend495',1024,('hg','bet','sidak4','fisher4','post')),('rare',64,('hg','fisher4','greg','post')),('wine',256,('hg','bet','fisher4','greg','post'))]):
        c=f'{f}-{n}'
        for i,m in enumerate(methods):
            key=c+'-'+m; cov,l,h,w=[tabval('coveragekey',key,k,v(c,m,k),'pp' if k=='width' else 'percent') for k in ('cov','covlo','covhi','width')]
            rows.append(' & '.join([LABELS[f]+f', {n}' if i==0 else '',MS[m],s[c,m]['covered'],f'{cov} [{l}, {h}]',w])+r' \\')
        if j<3: rows.append(r'\addlinespace')
    (out/'coveragekey.tex').write_text('\n'.join(rows+[r'\bottomrule',r'\end{tabular}','']))
    claims={}
    def ck(stem,c,a,b,lev='95',loss=False):
        k1,k2=('lo','hi') if lev=='95' else ('lo97','hi97')
        for k,t in [('saving',''),(k1,'Lo'),(k2,'Hi')]:
            kk={k1:k2,k2:k1}.get(k,k) if loss else k
            claims[stem+t]=(-1 if loss else 1)*gain(c,a,b,kk)
    ck('SharpSmall','bend495-256','fisher4','hg','97'); ck('SharpLarge','bend495-1024','fisher4','hg','97')
    ck('SharpSidak','bend495-1024','fisher4','sidak4'); ck('Moderate','bend40-256','fisher4','hg')
    ck('FlatLoss','flat-256','fisher4','hg',loss=True); ck('AffineLoss','affine-256','fisher4','hg',loss=True)
    ck('WineLoss','wine-256','fisher4','hg',loss=True); ck('WineGreg','wine-256','greg','wald')
    ck('PostBend','bend40-256','post','greg'); ck('PostAffineLoss','affine-1024','post','greg',loss=True)
    ck('SharpBetSmall','bend495-256','fisher4','bet'); ck('SharpBet','bend495-1024','fisher4','bet'); ck('WineBet','wine-256','fisher4','bet')
    diag=load(inp/'diagnostics.csv',('cell',))
    v256=diag[('bend40-256',)]; v1024=diag[('bend40-1024',)]
    for label,row in [('Small',v256),('Large',v1024)]:
        claims['TheoryVar'+label]=100*float(row['pop_var_post_first_order'])/float(row['pop_var_scalar'])
        claims['ReplayVar'+label]=100*float(row['emp_var_post_complete'])/float(row['emp_var_greg'])
    for name,c,m in [('PostSharpCov','bend495-1024','post'),('RareGregCov','rare-64','greg'),('WineGregCov','wine-256','greg'),('BendExactCov','bend40-256','fisher4')]:
        for k,t in [('cov',''),('covlo','Lo'),('covhi','Hi')]: claims[name+t]=v(c,m,k)
    for name,c,m,k in [('RareFallback','rare-64','post','fallbacks'),('RepCount','flat-64','hg','reps'),('SharpCovered','bend495-256','fisher4','covered'),('WineM','wine-64','hg','M'),('RedM','red-64','hg','M'),('WhiteM','white-64','hg','M'),('WineK','wine-64','hg','K')]: claims[name]=int(s[c,m][k])
    tokens={k:(f'{a:,}'.replace(',','{,}') if type(a)==int else f'{a:.2f}') for k,a in claims.items()}
    (out/'numbers.tex').write_text(''.join(f'\\newcommand{{\\{k}}}{{{v}}}\n' for k,v in tokens.items()))
    write_json(out/'numbers.json',tokens)
    write_csv(out/'table_source.csv',source); write_csv(out/'table_cells.csv',display)
    plt.rcParams.update({'font.size':8,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'text.usetex':False})
    fig,axs=plt.subplots(1,2,figsize=(5.50,2.56),sharey=True,layout='constrained')
    panels=[]; fmt=[('o','#0072B2','-'),('s','#D55E00','--'),('^','#009E73',':')]
    for i,(ax,(a,b)) in enumerate(zip(axs,[('fisher4','hg'),('post','greg')])):
        marks=[]; axis=dict(x=dict(min=-.25,max=3.25,unit='bend index',scale='linear'),y=dict(min=-48,max=104,unit='relative percent',scale='linear'))
        ax.axhline(0,ls='-',lw=.65,c='0.62'); ax.set(xticks=range(4),xticklabels=['0','.20','.40','.495'],xlabel='Bend amplitude $a$',xlim=(-.25,3.25),ylim=(-48,104),yticks=[-40,0,40,80]);
        ax.set_title(('(a) Exact: F4 vs HG','(b) Wald: Post vs GREG')[i],loc='left',fontsize=9,weight='bold')
        for j,(n,(marker,color,style)) in enumerate(zip((64,256,1024),fmt)):
            g=np.array([[gain(f'{f}-{n}',a,b,k) for k in ('saving','lo','hi')] for f in SYN[:4]])
            xs=np.arange(4)+(.07*(j-1))
            ax.errorbar(xs,g[:,0],yerr=np.array([g[:,0]-g[:,1],g[:,2]-g[:,0]]),ls=style,marker=marker,c=color,ms=4.5,lw=1,capsize=1.7,label=f'{n:,}')
            for f,x,(y,l,h) in zip(SYN[:4],xs,g):
                marks.append(dict(id=f'{f}-{n}',x=float(x),y=float(y),lo=float(l),hi=float(h),planned=6000,eligible=6000,attempted=6000,used=6000,
                                  events=None,unit='relative percent',series=str(n),slice=f,layer='observed',uncertainty='mc',method='paired delta 95%',display='main'))
        panels.append(dict(id=f'{a}-{b}',axis=axis,marks=marks,caption=[{k:v for k,v in r.items() if k not in ('x','y','lo','hi')} for r in marks]))
    axs[0].set_ylabel('Relative width saving (%)'); axs[0].legend(title='Audit size',loc='upper left',fontsize=7,frameon=False)
    fig.savefig(out/'bend.pdf',metadata={'CreationDate':None,'ModDate':None}); plt.close(fig)
    write_json(out/'panel_observed.json',dict(panels=panels))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--results',default='results',type=Path); p.add_argument('--out',default='paper/generated',type=Path); a=p.parse_args(); main(a.results,a.out)
