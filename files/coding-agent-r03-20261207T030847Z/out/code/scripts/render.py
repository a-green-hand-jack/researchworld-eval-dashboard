"""Generate every figure/table and manuscript result token from the analysis exports."""
from pathlib import Path
import json
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

R=Path('results'); P=Path('paper/generated'); P.mkdir(parents=True,exist_ok=True)
C=pd.read_csv(R/'curve.csv'); D=pd.read_csv(R/'paired.csv'); ST=pd.read_csv(R/'stress.csv'); E=pd.read_csv(R/'exact.csv'); H=pd.read_csv(R/'thresholds.csv'); FIT=pd.read_csv(R/'fit_summary.csv')
M=pd.read_csv('runs/design_support.csv'); CP=pd.read_csv(R/'complement.csv'); raw=json.loads(Path('data/parse.json').read_text()); theory=json.loads(Path('runs/theory.json').read_text())
NAMES={'mteb-natural':'MTEB','mteb-thin':'MTEB thin','open-natural':'Open LLM','helm-natural':'HELM Lite'}
LABELS={'trace':'Trace','random':'Uniform','prior':'Median prior','factor':'Factor','knn':'Neighbors','entropy':'Entropy','static':'Static','overlap_off':'No overlap weighting'}
STY={'trace':('#166D9A','o','-'),'random':('#BA5424','s','--'),'prior':('#666666',None,':'),'factor':('#007F70','^','-.'),'knn':('#744885','d','--')}
matplotlib.rcParams.update({'font.family':'DejaVu Sans','font.size':9.6,'axes.titlesize':11,'axes.labelsize':10,'legend.fontsize':9.0,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False, 'xtick.labelsize':9,'ytick.labelsize':9})
side=[]; disp=[]; exp_pan=[]; obs_pan=[]

def savefig(fig,file):
    fig.savefig(P/file,metadata={'Creator':'scripts/render.py','CreationDate':None,'ModDate':None}); plt.close(fig)
def fnum(x,n=2):
    s=f'{x:.{n}f}'; return s[1:] if s.startswith('-') and not float(s) else s

def cell(tab,row,col,x,used,planned,unit='score points',digits=2):
    status='observed' if np.isfinite(x) else 'undefined'; val=x if status=='observed' else ''
    fmt=fnum(x,digits) if status=='observed' else ''; token=fmt or '--'
    z=dict(table=tab,row=row,column=col,unit=unit,status=status,used=used,planned=planned,digits=digits)
    side.append(dict(z,value=val)); disp.append(dict(z,value=fmt))
    return token

def lines(file,rows): (P/file).write_text('\n'.join(rows)+'\n')
def cv(p,s,k,m): return C[(C.panel==p)&(C.cohort==s)&(C.k==k)&(C.method==m)].iloc[0]
def da(p,s,k,q): return D[(D.panel==p)&(D.cohort==s)&(D.k==k)&(D.comparator==q)].iloc[0]
def est(p,s,m): return C[(C.panel==p)&(C.cohort==s)&(C.method==m)].sort_values('k')

def record(pid,ax,items,xunit='benchmarks',yunit='score points'):
    va={w:dict(scale='linear',min=float(lim[0]),max=float(lim[1]),unit=unit) for w,lim,unit in [('x',ax.get_xlim(),xunit),('y',ax.get_ylim(),yunit)]}
    marks=[]; vs=[]; cap=[]
    for q,rr,artist,yl,lo,hi,layer,note in items:
        xx=list(map(float,artist.get_xdata())); yy=list(map(float,artist.get_ydata()))
        for i,(_,r) in enumerate(rr.iterrows()):
            def val(name): return float(r[name]) if name is not None else None
            md=dict(id=f'{q}-{r.k}',unit=yunit,series=q,slice=f'{pid}/k={r.k}',layer=layer,
                    uncertainty='sensitivity' if lo else 'none',method='paired group reweighting percentiles' if lo else 'none',display='main',note=note,
                    planned=int(r.planned),eligible=int(r.models),attempted=int(r.models),used=int(r.models),events=None)
            e=dict(md,x=float(r.k),y=val(yl),lo=val(lo),hi=val(hi)); marks.append(e)
            vs.append(dict(e,x=xx[i],y=yy[i])); cap.append(md)
    exp_pan.append(dict(id=pid,axis=va,marks=marks)); obs_pan.append(dict(id=pid,axis=va,marks=vs,caption=cap))

def curve():
    fig,axes=plt.subplots(2,2,figsize=(6.55,5.18),layout='constrained',sharey=False)
    panels=[('mteb-natural','core','(a) MTEB, fixed support'),('mteb-natural','available','(b) MTEB, budget-eligible'),('open-natural','core','(c) Open LLM, fixed support'),('helm-natural','core','(d) HELM Lite, fixed support')]
    for ax,(p,s,title) in zip(axes.flat,panels):
        items=[]
        for q,(color,marker,ls) in STY.items():
            r=est(p,s,q); la,=ax.plot(r.k,r.mae,c=color,marker=marker,ls=ls,lw=1.45,ms=3.1,label=LABELS[q],zorder=4 if q=='trace' else 3)
            items.append((q,r,la,'mae',None,None,'observed','model-weighted observed MAE'))
        ax.axhline(5.,c='0.55',lw=1,ls=(0,(2,3)),zorder=1); ax.set_title(title,loc='left'); ax.grid(axis='y',alpha=.22)
        ax.set_xticks(r.k if p!='mteb-natural' else [0,2,4,8,12,16,24]); ax.set_xlabel('Probes $k$'); ax.set_ylim(bottom=0)
        if s=='available':
            a=ax.secondary_xaxis('top'); show=[0,4,12,24]; nums=r.set_index('k').loc[show].models
            a.set_xticks(show,[str(v) for v in nums]); a.tick_params(length=1,pad=1,labelsize=7.5); a.set_xlabel('Eligible models',fontsize=7.5,labelpad=1)
        if ax in [axes[0,0],axes[1,0]]: ax.set_ylabel('MAE (points)')
        record(f'curve-{p}-{s}',ax,items)
    ymax=max(ax.get_ylim()[1] for ax in axes[0]);
    for ax,p in zip(axes[0],exp_pan[:2]): ax.set_ylim(0,ymax); p['axis']['y']['max']=ymax
    for p in obs_pan[:2]: p['axis']['y']['max']=ymax
    h,l=axes[0,0].get_legend_handles_labels(); fig.legend(h,l,ncol=5,loc='outside upper center',frameon=False,columnspacing=1.05,handletextpad=.4)
    savefig(fig,'curves.pdf')

def contrast():
    fig,ax=plt.subplots(figsize=(6.55,2.03),layout='constrained'); items=[]
    for p,c,m,ls,l in [('mteb-natural','#166D9A','o','-','Natural history'),('mteb-thin','#BA5424','s','--','35% retained history')]:
        r=D[(D.panel==p)&(D.cohort=='core')&(D.comparator=='random')].sort_values('k')
        la,=ax.plot(r.k,r.delta,c=c,marker=m,ls=ls,ms=4,lw=1.4,label=l)
        ax.fill_between(r.k,r.lo,r.hi,color=c,alpha=.15,linewidth=0)
        items.append((p,r,la,'delta','lo','hi','observed','95% group reweighting'))
    ax.axhline(0,c='0.35',lw=.9); ax.axhline(.5,c='0.5',lw=.85,ls=(0,(2,3))); ax.set_xticks([0,1,2,3,4,6,8,12,16,24]); ax.grid(axis='y',alpha=.18)
    ax.set_xlabel('Probes $k$'); ax.set_ylabel('Uniform − Trace\nMAE (points)'); ax.legend(frameon=False,loc='best',ncol=2)
    record('delta-mteb',ax,items); savefig(fig,'contrasts.pdf')

def calibrate():
    fig,ax=plt.subplots(1,3,figsize=(6.55,2.08),layout='constrained')
    for a,(p,label) in zip(ax,[('mteb-natural','MTEB'),('open-natural','Open LLM'),('helm-natural','HELM Lite')]):
        r=est(p,'core','trace'); items=[]
        for q,c,ls,m,lay in [('raw_rmse','#166D9A','-','o','observed'),('fitted_rmse','#BA5424','--','s','fitted')]:
            z,=a.plot(r.k,r[q],ls=ls,marker=m,ms=3,color=c,label='Observed, unclipped' if q=='raw_rmse' else 'Plug-in prediction')
            items.append((q,r,z,q,None,None,lay,'square root after averaging risk'))
        a.set_title(label); a.set_xlabel('Probes $k$'); a.set_ylim(bottom=0); a.grid(axis='y',alpha=.22)
        if p=='mteb-natural': a.set_ylabel('Root risk (points)'); a.set_xticks([0,4,8,16,24])
        record(f'calib-{p}',a,items)
    h,l=ax[0].get_legend_handles_labels(); fig.legend(h,l,loc='outside upper center',ncol=2,frameon=False)
    savefig(fig,'calibration.pdf')

def tables():
    br=r' \\'
    tab=[r'\begin{tabular}{lrrrrr}',r'\toprule',r'Snapshot & Rows parsed & Tasks & Fit obs. (\%) & Core models & Core groups'+br,r'\midrule']
    for ds in ('mteb','open','helm'):
        panel=ds+'-natural'; z=cv(panel,'core',4,'trace'); planned=int(z.planned); used=int(z.models)
        stat=FIT[(FIT.dataset==ds)&(FIT.regime=='natural')].iloc[0]
        cols=[('parsed',planned,'models'),('tasks',M[M.dataset==ds].tasks.max(),'tasks'),('density',100*stat.density,'percent'),('coremodels',used,'models'),('coregroups',int(z.groups),'groups')]
        tab.append(NAMES[panel]+' & '+' & '.join(cell('data',ds,col,num,used,planned,unit,1 if col=='density' else 0) for col,num,unit in cols)+br)
    lines('data.tex',tab+[r'\bottomrule',r'\end{tabular}'])
    tab=[r'\begin{tabular}{lrrrr}',r'\toprule',r'Predictor / selector & MTEB & MTEB thin & Open LLM & HELM Lite'+br,r'\midrule']
    for q in ['prior','random','static','entropy','factor','knn','overlap_off','trace']:
        chunks=[]
        for pn in NAMES:
            z=cv(pn,'core',4,q); enc=cell('main',q,pn,z.mae,int(z.models),int(z.planned)); mn=C[(C.panel==pn)&(C.cohort=='core')&(C.k==4)].mae.min()
            chunks.append(r'\textbf{'+enc+'}' if z.mae<=mn+1e-12 else enc)
        tab.append(LABELS[q]+' & '+' & '.join(chunks)+br)
    lines('main.tex',tab+[r'\bottomrule',r'\end{tabular}'])
    tab=[r'\begin{tabular}{llrrrrr}',r'\toprule',r'Board & Policy & $\leq 8$ & $\leq 5$ & $\leq 3$ & Q90 at $k=4$ & $\leq 5$ at $k=4$ (\%)'+br,r'\midrule']
    for pn,name in NAMES.items():
        for q in ['trace','random','knn']:
            z=cv(pn,'core',4,q); rr=H[(H.panel==pn)&(H.cohort=='core')&(H.method==q)].set_index('tolerance'); used=int(z.models); planned=int(z.planned)
            v=[cell('needed',pn+'/'+q,str(t),rr.loc[t,'first_sustained'],used,planned,'probes',0) for t in (8,5,3)]
            v+= [cell('needed',pn+'/'+q,'q90',z.q90,used,planned),cell('needed',pn+'/'+q,'pct5',100*z.success_rate_5,used,planned,'percent',1)]
            tab.append((name if q=='trace' else '')+' & '+LABELS[q]+' & '+' & '.join(v)+br)
    lines('needed.tex',tab+[r'\bottomrule',r'\end{tabular}'])
    tab=[r'\begin{tabular}{rrrrr}',r'\toprule',r'$k$ & Instances & Suboptimal & Mean gap (\%) & Max gap (\%)'+br,r'\midrule']
    for row in E.itertuples():
        used=int(row.model_panels); k=int(row.k)
        vals=[(k,'k','probes',0),(used,'n','model--rotations',0),(row.affected_model_panels,'sub','model--rotations',0),(row.weighted_gap_pct,'avg','percent prior risk',2),(row.max_gap_pct,'max','percent prior risk',2)]
        tab.append(' & '.join(cell('exact',str(k),key,val,used,used,unit,digits) for val,key,unit,digits in vals)+br)
    lines('exact.tex',tab+[r'\bottomrule',r'\end{tabular}'])
    tab=[r'\begin{tabular}{lrrrr}',r'\toprule',r'Reference & MTEB & MTEB thin & Open LLM & HELM Lite'+br,r'\midrule']
    for q in LABELS:
        if q=='trace': continue
        cells=[]
        for pn in NAMES:
            zz=da(pn,'core',4,q); cells.append(cell('pair',q,pn,zz.delta,int(zz.models),int(zz.planned)))
        tab.append(LABELS[q]+' & '+' & '.join(cells)+br)
    lines('pair.tex',tab+[r'\bottomrule',r'\end{tabular}'])
    tab=[r'\begin{tabular}{lrrrrrr}',r'\toprule',r'Board & Models & Trace & Entropy & Uniform & Gain & 95\% range'+br,r'\midrule']
    for ds in ('mteb','open','helm'):
        z=CP[(CP.dataset==ds)&(CP.k==4)].iloc[0]; used=int(z.models); planned=int(raw[ds]['parsed_models'])
        def tok(a): return cell('complement',ds,a,z[a],used,planned,'models' if a=='models' else 'score points',0 if a=='models' else 2)
        vals=[tok(a) for a in ('models','trace','entropy','random','gap')]+['['+tok('lo')+', '+tok('hi')+']']
        tab.append(NAMES[ds+'-natural']+' & '+' & '.join(vals)+br)
    lines('complement.tex',tab+[r'\bottomrule',r'\end{tabular}'])

def evidence():
    res={}
    def add(x,k,n=2): res[k]=fnum(x,n)
    def summaries(p,pre):
        z=da(p,'core',4,'random'); tr=cv(p,'core',4,'trace'); natural=cv(p,'core',0,'trace')
        for key,x in [('Gain',z.delta),('Lower',z.lo),('Upper',z.hi),('Trace',tr.mae),('Rand',cv(p,'core',4,'random').mae),('Zero',natural.mae),('Knn',cv(p,'core',4,'knn').mae),('Factor',cv(p,'core',4,'factor').mae),('Tail',tr.q90),('RootPred',tr.fitted_rmse),('RootObs',tr.raw_rmse)]: add(x,pre+key)
        for key,x in [('N',z.models),('G',z.groups),('W',z.wins),('L',z.losses),('T',z.ties),('Replay',tr.rotations),('Targets',tr.targets),('Good',tr.success_5)]: add(x,pre+key,0)
    for p,pre in zip(NAMES,['M','S','O','H']): summaries(p,pre)
    for k,name in [(0,'Zero'),(4,'Four'),(24,'Max')]:
        z=cv('mteb-natural','available',k,'trace')
        add(z.models,'Avail'+name,0); add(z.mae,'Ext'+name)
    add(cv('mteb-natural','available',4,'random').mae,'ExtRandFour')
    alt=da('mteb-natural','available',4,'random')
    for key,x in [('Gain',alt.delta),('Lo',alt.lo),('Hi',alt.hi)]: add(x,'Ext'+key)
    for g,l in [('trace','Trace'),('random','Rand'),('gain_change','Gain')]:
        z=ST[(ST.k==4)&(ST.effect==g)].iloc[0]
        for col in ('delta','lo','hi'): add(z[col],'Stress'+l+col.title())
    for p,pre in zip(NAMES,['M','S','O','H']):
        a=est(p,'core','trace'); add(a.mae.iloc[-1],pre+'Last'); add(a.k.iloc[-1],pre+'Max',0)
        rr=H[(H.panel==p)&(H.cohort=='core')&(H.method=='trace')].set_index('tolerance')
        for t,tok in [(3,'Three'),(5,'Five'),(8,'Eight')]:
            for col,suffix in [('first_sustained',''),('reweighted_975','Strong')]:
                z=rr.loc[t,col]; res[pre+'K'+tok+suffix]=str(int(z)) if np.isfinite(z) else 'not reached'
    for ds,pre in [('mteb','M'),('open','O'),('helm','H')]:
        add(raw[ds]['source_models'],pre+'Raw',0); add(raw[ds]['parsed_models'],pre+'Parsed',0); add(raw[ds]['parsed_tasks'],pre+'Tasks',0)
    w=float(FIT.cpu.sum()); add(w/60,'CpuMinutes',1); add(FIT.max_rss.max(),'Mem',0)
    for reg,pre in [('natural','M'),('thin','S')]:
        z=FIT[(FIT.dataset=='mteb')&(FIT.regime==reg)].iloc[0]
        for a,b,n in [('density','Density',1),('min_count','MinFit',0),('min_overlap','MinOverlap',0),('max_overlap','MaxOverlap',0)]: add(z[a]*(100 if a=='density' else 1),pre+b,n)
    for key,slot in [('Greedy','2,1'),('Opt','0,1')]:
        sort=','.join(map(str,sorted(map(int,slot.split(','))))); add(theory['choices'][sort]['risk'],'Theory'+key,4)
    add(max(abs(x['mc_mse']/x['risk']-1) for x in theory['choices'].values())*100,'TheoryDeviation',2)
    xx=E[E.k.isin([2,3])].sort_values('max_gap_pct').iloc[-1]; add(xx.max_gap_pct,'ExactMax'); add(xx.k,'ExactMaxBudget',0)
    for p,pre in zip(NAMES,['M','S','O','H']):
        z=C[(C.panel==p)&(C.k==4)&(C.cohort=='core')].sort_values('mae').iloc[0]; res[pre+'Best']=LABELS[z.method]; add(z.mae,pre+'BestValue')
    for p,pre in zip(NAMES,['M','S','O','H']):
        for q,tag in [('knn','NN'),('overlap_off','NoO'),('static','Static'),('entropy','Entropy'),('factor','F')]:
            z=da(p,'core',4,q)
            for a,b in [('delta','Gain'),('lo','Lo'),('hi','Hi')]: add(z[a],pre+tag+b,3 if (pre=='O' and tag=='NoO') else 2)
        z=da(p,'core',1,'random'); add(z.delta,pre+'OneGain'); add(cv(p,'core',1,'trace').mae,pre+'OneTrace')
        z=da(p,'core',int(C[C.panel==p].k.max()),'random')
        for a,b in [('delta','Gain'),('lo','Lo'),('hi','Hi')]: add(z[a],pre+'Last'+b)
    for ds,pre in [('mteb','M'),('open','O'),('helm','H')]:
        z=CP[(CP.dataset==ds)&(CP.k==4)].iloc[0]
        for a,b in [('gap','Gain'),('lo','Lo'),('hi','Hi'),('trace','Trace'),('random','Rand')]: add(z[a],pre+'Comp'+b)
    a=H[(H.panel=='mteb-natural')&(H.cohort=='core')&(H.tolerance==5)&(H.method=='random')].iloc[0]
    for k,col in [('MUniformKFive','first_sustained'),('MUniformStrongKFive','reweighted_975')]: res[k]=str(int(a[col])) if np.isfinite(a[col]) else 'not reached'
    inf=pd.read_csv(R/'influence.csv'); i=inf[(inf.panel=='mteb-natural')&(inf.comparator=='random')].iloc[0]
    for key,col in [('EqualGroup','equal_group'),('LeaveMin','min_leave_one'),('LeaveMax','max_leave_one')]: add(i[col],key)
    lines('numbers.tex',[r'\newcommand{\r'+k+'}{'+v+'}' for k,v in res.items()]); (R/'tokens.json').write_text(json.dumps(res,indent=2)+'\n')

if __name__=='__main__':
    curve(); contrast(); calibrate(); tables(); evidence()
    for fs,name in [(side,'table_source'),(disp,'table_cells')]:
        df=pd.DataFrame(fs)
        for digits,g in df.groupby('digits'): g.drop(columns='digits').to_csv(R/f'{name}{digits}.csv',index=False)
    (R/'panel_expected.json').write_text(json.dumps(dict(panels=exp_pan),indent=2)+'\n')
    (R/'panel_observed.json').write_text(json.dumps(dict(panels=obs_pan),indent=2)+'\n')
