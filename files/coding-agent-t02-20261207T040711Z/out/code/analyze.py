#!/usr/bin/env python3
"""Validate inputs, estimate block-level summaries, and generate manuscript assets."""
import argparse, csv, json, math, os, re
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.stats import t, norm
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
from run import CK, H, PANELS, W, read_trace, completed, digest

PLOT_RC={'font.size':8.4, 'axes.titlesize':9.2, 'axes.labelsize':8.7, 'legend.fontsize':7.7,
         'pdf.fonttype':42, 'axes.spines.top':False, 'axes.spines.right':False, 'savefig.dpi':140}
plt.rcParams.update(PLOT_RC)
BLUE, RED, GREEN, GREY = '#0072a8','#bd4b14','#007e62','#64676b'
TOK={32:'Small',64:'MidSmall',128:'MidLarge',256:'Wide'}
LABEL={'base':'31 / 45%, decay','zero':'31 / 45%, no decay','sparse':'31 / 30%, decay',
       'dense':'31 / 60%, decay','larger':'47 / 45%, decay','frozen':'Frozen features', 'shuffle':'Shuffled labels'}


def savecsv(path, rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def crossing(counts, den, pct=99):
    good = counts*100 >= pct*den
    valid = np.flatnonzero(good[:-2]&good[1:-1]&good[2:])
    return int(valid[0]*CK) if len(valid) else None


def blockrows(j,trace,pct=99,delay=500):
    n=int(j['p']**2*j['fraction']); m=j['p']**2-n
    a=crossing(trace['train_correct'],n,pct); b=crossing(trace['test_correct'],m,pct)
    o=crossing(np.rint(trace['orbit_acc']*m).astype(int),m,pct)
    at_a=(int(trace['test_correct'][a//CK]) if a is not None else None)
    grok=bool(a is not None and b is not None and b-a>=delay and 2*at_a<=m)
    cls=('grok' if grok else 'other_b' if b is not None else 'fit_only' if a is not None else 'neither')
    a0= a if a is not None else H
    b0= b if b is not None else H
    o0= o if o is not None else H
    # Checkpoint ceiling restricts timing; observed counts and event flags are separately published.
    idx=1000//CK; cm=(H*W[0]//j['width'])//CK
    return dict(**j,n_fit=n,n_held=m,fit_at=a,test_at=b,orbit_at=o,A=a0,B=b0,O=o0,
                gap=max(0,b0-a0),expression=b0-o0,category=cls,grok=int(grok),
                slow_candidate=int(a is not None and b is None and 2*at_a<=m),test_correct_at_A=at_a,
                final_test_correct=int(trace['test_correct'][-1]),matched_test_correct=int(trace['test_correct'][cm]),
                matched_updates=int(cm*CK),rd1000=float(trace['residual_rms'][idx]),
                or1000=float(trace['orbit_rms'][idx]),rm1000=float(trace['test_rule_margin'][idx]),
                em1000=float(trace['test_residual_margin'][idx]),raw1000=int(trace['test_correct'][idx]),
                half1000=int(trace['r50_correct'][idx]),orb1000=float(trace['orbit_acc'][idx]))


def as_arrays(trace):
    return {k: np.array([r[k] for r in trace]) for k in trace[0]}


def ci(x):
    x=np.asarray(x,dtype=float); n=len(x); mean=float(x.mean())
    hw=float(t.ppf(.975,n-1)*x.std(ddof=1)/np.sqrt(n)); return mean, mean-hw, mean+hw


def wilson(k,n):
    p=k/n; z=norm.ppf(.975); a=z*z/n; center=(p+a/2)/(1+a)
    half=z/(1+a)*np.sqrt(p*(1-p)/n+a/(4*n))
    return p,max(0.,center-half),min(1.,center+half)


def boot(x, n_draw=10000, seed=912, both=True):
    x=np.asarray(x,dtype=float); rng=np.random.default_rng(seed)
    # Multiplicity weights avoid allocating draws x blocks x checkpoints.
    weight=rng.multinomial(len(x), np.full(len(x),1/len(x)), size=n_draw)/len(x)
    lo,hi=np.percentile(weight@x,[2.5,97.5],axis=0)
    return x.mean(axis=0),lo,hi


def fnum(x, decimals=0):
    if x==0: x=0.
    return f'{x:,.{decimals}f}'.replace(',','{,}')


def ci_string(x, decimals=0, ratio=1.):
    return f"{fnum(x[0]*ratio,decimals)} [{fnum(x[1]*ratio,decimals)}, {fnum(x[2]*ratio,decimals)}]"


def tab(tex, header, rows, align):
    lines=[r'\begin{tabular}{'+align+'}',r'\toprule', ' & '.join(header)+r' \\',r'\midrule']
    for row in rows:
        lines.append(r'\midrule' if row is None else ' & '.join(map(str,row))+r' \\')
    lines += [r'\bottomrule',r'\end{tabular}']
    tex.write_text('\n'.join(re.sub(r'(?<!\\)%',r'\\%',line) for line in lines)+'\n')


class PanelLedger:
    def __init__(self,snapshot):
        self.panels={};self.rows=[];self.snapshot=snapshot
    def marks(self,p,s,points,stats,n,axis,unit,population,method='none',hits=None,contrast='none'):
        conf=method!='none'; count=len(points)
        if p not in self.panels:
            self.panels[p]=dict(unit=unit,population=population,independent_unit='split and initialization block',
                                y_min=axis[0],y_max=axis[1],series={})
        self.panels[p]['series'][s]=dict(quantity='rate' if hits is not None else 'estimate',contrast=contrast,
                                       points=list(map(str,points)),support=f'{n} independent seed blocks',
                                       interval='ci' if conf else 'none',scope='pointwise' if conf else 'none',
                                       level=.95 if conf else None,method=method)
        assert count==len(stats)
        for i,(point,(mu,lo,hi)) in enumerate(zip(points,stats)):
            self.rows.append(dict(panel=p,series=s,point=point,snapshot=self.snapshot,status='measured',
                                  estimate=mu,lower=lo,upper=hi,interval='ci' if conf else 'none',
                                  scope='pointwise' if conf else 'none',level=.95 if conf else '',
                                  n_independent=n,n_eligible=n,n_evaluated=n,n_events='' if hits is None else hits[i]))
    def save(self,out):
        savecsv(out/'points.csv',self.rows)
        (out/'panels.json').write_text(json.dumps(dict(snapshot=self.snapshot,panels=self.panels),indent=2)+'\n')


def timeaxis(ax,max_x=8000):
    ax.set_xscale('symlog',linthresh=100)
    ticks={0:'0',100:'100',1000:'1k',8000:'8k'}
    ax.set_xticks([v for v in ticks if v<=max_x]); ax.set_xticklabels([s for v,s in ticks.items() if v<=max_x])
    ax.set_xlim(0,max_x); ax.set_xlabel('Optimizer updates')
    ax.grid(alpha=.22,axis='y')


def acc_axis(ax):
    ax.set_ylim(0,1.02); ax.set_yticks(np.linspace(0,1,5));ax.yaxis.set_major_formatter(PercentFormatter(1,0))


def plot_curves(data,groups,plotdir,ledger):
    steps=np.arange(0,H+1,CK)
    fig,axs=plt.subplots(1,2,figsize=(5.42,2.03),sharey=True,layout='constrained')
    for k,p in enumerate(['base','zero']):
        ax=axs[k]; ax.set_title(f"({chr(97+k)}) {'Weight decay $0.5$' if p=='base' else 'No weight decay'}")
        for w,c in [(32,BLUE),(256,RED)]:
            group=groups[p,w]; n=group[0]['n_fit']; m=group[0]['n_held']
            for field,div,style,name in [('train_correct',n,':','Train'),('test_correct',m,'-','Held-out'),('orbit_acc',1,'--','Orbit only')]:
                x=np.asarray([data[row['key']][field] for row in group],dtype=float)/div
                if field=='test_correct':
                    y,lo,hi=boot(x,n_draw=3000,seed=317)
                    ax.fill_between(steps,lo,hi,color=c,alpha=.12,lw=0)
                    stats=list(zip(y,lo,hi))
                else:
                    y=x.mean(axis=0);stats=[(v,'','') for v in y]
                ax.plot(steps,y,style,color=c,lw=1.25,label=f'{w}: {name}')
                ledger.marks('curves_'+p,f'{field}_{w}',steps,stats,len(group),(0,1.02),'accuracy',LABEL[p],
                             'whole-block percentile bootstrap (3000)' if field=='test_correct' else 'none')
        timeaxis(ax);acc_axis(ax)
    axs[0].set_ylabel('Mean accuracy')
    handles,labels=axs[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='outside lower center',ncol=3,frameon=False,columnspacing=1.4,handlelength=2.2)
    fig.savefig(plotdir/'trajectories.pdf');plt.close(fig)


def plot_rates(groups,effects,plotdir,ledger):
    fig,axs=plt.subplots(1,2,figsize=(5.42,2.55),gridspec_kw={'width_ratios':[1.05,1]},layout='constrained')
    panels=['base','zero','sparse','dense','larger']; colors=[RED,GREY,BLUE,GREEN,'#77568d']; styles=['o','s','^','D','v']
    ax=axs[0]
    for i,(p,c,mk) in enumerate(zip(panels,colors,styles)):
        y=[];hits=[]; lab=LABEL[p]
        for w in W:
            rows=groups[p,w]; k=sum(r['grok'] for r in rows);hits.append(k); y.append(wilson(k,len(rows)))
        val,lo,hi=np.asarray(y).T; x=np.arange(len(W))+(i-2)*.10
        ax.vlines(x,lo,hi,color=c,lw=.85); ax.plot(x,val,marker=mk,color=c,ms=3.5,lw=.85,label=lab,alpha=.95)
        ledger.marks('incidence',p,W,y,len(rows),(0,1.03),'run fraction','all assigned blocks','Wilson',hits=hits)
    ax.set(xticks=range(4),xticklabels=W,xlabel='Hidden width',title='(a) Delayed generalization',ylabel='Observed run fraction',ylim=(-.035,1.035))
    ax.yaxis.set_major_formatter(PercentFormatter(1,0)); ax.grid(alpha=.22,axis='y');ax.legend(loc='center',fontsize=6.9,framealpha=.90)
    ax=axs[1]; tick=[]
    ctu=np.asarray([effects[p,k][i] for p in panels for k in ('G','E') for i in (1,2)])
    lim=(math.floor(min(0.,ctu.min())/1000)*1000-200, math.ceil(max(0.,ctu.max())/1000)*1000+200)
    ax.axvline(0,color='#777777',lw=.7,ls=':')
    for i,p in enumerate(panels):
        tick.append(LABEL[p].split(',')[0]+(' (no WD)' if p=='zero' else ''))
        for zz,key,color,mk,lab in [(-.13,'G',RED,'o','Raw $G$'),(.13,'E',BLUE,'s','Orbit $E$')]:
            y=i+zz; mu,lo,hi=effects[p,key];ax.hlines(y,lo/1000,hi/1000,color=color,lw=1.15)
            ax.plot(mu/1000,y,marker=mk,color=color,ms=4,ls='none',label=lab if i==0 else None)
            ledger.marks('clock_'+p,key,[key],[(mu/1000,lo/1000,hi/1000)],len(groups[p,32]),
                         tuple(z/1000 for z in lim),'thousands of optimizer updates',LABEL[p],
                         'paired Student t',contrast='width 32 minus width 256')
    ax.set(yticks=range(5),yticklabels=tick,xlim=tuple(z/1000 for z in lim),xlabel='Clock shift (k updates)',title='(b) Restricted clock shifts')
    ax.invert_yaxis(); ax.grid(alpha=.17,axis='x');ax.legend(loc='center right',frameon=True)
    fig.savefig(plotdir/'width_effects.pdf');plt.close(fig)


def plot_attenuation(data,groups,plotdir,ledger):
    fig,axs=plt.subplots(1,2,figsize=(5.42,2.15),sharey=True,layout='constrained')
    for i,p in enumerate(('base','zero')):
        ax=axs[i];strp='Decay $0.5$' if p=='base' else 'No decay';ax.set_title(f'({chr(97+i)}) {strp}, update 1,000')
        for w,c,mk in [(32,BLUE,'s'),(64,GREEN,'^'),(128,GREY,'D'),(256,RED,'o')]:
            rows=groups[p,w];m=rows[0]['n_held'];idx=1000//CK
            d=np.asarray([[data[r['key']][k][idx]/d for k,d in [('orbit_acc',1),('r25_correct',m),('r50_correct',m),('r75_correct',m),('test_correct',m)]] for r in rows])
            x=np.arange(5)+(W.index(w)-1.5)*.04; mu,lo,hi=boot(d)
            ax.vlines(x,lo,hi,color=c,lw=.85);ax.plot(x,mu,marker=mk,lw=1.1,ms=3.4,color=c,label=str(w))
            ledger.marks('alpha_'+p,str(w),range(5),list(zip(mu,lo,hi)),len(rows),(0,1.02),'accuracy',LABEL[p],'whole-block percentile bootstrap (10000)')
        ax.set(xticks=range(5),xticklabels=['0','.25','.5','.75','1'],xlabel='Residual multiplier $\\alpha$');acc_axis(ax);ax.grid(alpha=.22,axis='y')
    axs[0].set_ylabel('Mean held-out accuracy')
    handles, labels=axs[1].get_legend_handles_labels()
    fig.legend(handles, labels, loc='outside lower center', ncol=4, frameon=False, title='Width')
    fig.savefig(plotdir/'attenuation.pdf');plt.close(fig)


def plot_loo(loo,data,groups,out,ledger):
    fig,axs=plt.subplots(1,3,figsize=(5.42,1.86),sharey=True,layout='constrained')
    for i,p in enumerate(('base','zero','sparse')):
        ax=axs[i];ax.set_title(f'({chr(97+i)}) {LABEL[p].replace("31 / ","")}')
        for w,c in ((32,BLUE),(256,RED)):
            rr=groups[p,w]; num=[loo[j['key']][1] for j in rr];den=[loo[j['key']][0] for j in rr]
            local=np.asarray(num)/np.asarray(den)
            steps=np.arange(0,H+1,CK)
            for name,y,ls in [('held-out orbit LOO',local,'--'),('raw logits',np.asarray([data[j['key']]['test_correct'] for j in rr])/rr[0]['n_held'],'-')]:
                mu=y.mean(axis=0);ax.plot(steps,mu,ls,color=c,lw=1.25,label=f'{w}: {name}')
                ledger.marks('loo_'+p,f'{w}_{name}',steps,[(v,'','') for v in mu],len(rr),(0,1.02),'accuracy',LABEL[p])
        timeaxis(ax);acc_axis(ax)
    axs[0].set_ylabel('Mean accuracy');handles,labels=axs[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='outside lower center',ncol=4,frameon=False,columnspacing=.6,handlelength=1.55,fontsize=7.0)
    fig.savefig(out/'holdout_orbits.pdf');plt.close(fig)


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--runs',default=Path('runs'),type=Path)
    ap.add_argument('--probes',default=Path('probes'),type=Path); ap.add_argument('--out',default=Path('results'),type=Path)
    ap.add_argument('--assets',default=Path('paper/generated'),type=Path); args=ap.parse_args()
    plan=json.loads(Path('plan.json').read_text()); jobs=plan['jobs']; out=args.out; tex=args.assets
    out.mkdir(parents=True,exist_ok=True);tex.mkdir(parents=True,exist_ok=True)
    extra={p.stem for p in args.runs.glob('*.csv')}-{j['key'] for j in jobs}; assert not extra,extra
    rows=[]; data={}; groups=defaultdict(list); snapshots=[]; receipts=[]
    for j in sorted(jobs,key=lambda j:(j['panel'],j['width'],j['block'])):
        fname=args.runs/(j['key']+'.csv')
        if not completed(args.runs,j,plan['revision']): raise ValueError(f'missing/invalid {j["key"]}')
        receipt=json.loads(fname.with_suffix('.json').read_text());snapshots.append(receipt['trace_sha256']);receipts.append(receipt)
        x=as_arrays(read_trace(fname,j));data[j['key']]=x
        row=blockrows(j,x);rows.append(row);groups[(j['panel'],j['width'])].append(row)
    import hashlib
    revision=hashlib.sha256(''.join(snapshots).encode()).hexdigest()
    savecsv(out/'blocks.csv',rows); macro={}
    macros=lambda k,v:macro.update({k:str(v)})
    macros('TotalRuns',len(rows));macros('CoreBlocks',len(groups['base',32]))
    (out/'snapshot.txt').write_text(revision+'\n')
    total_seconds=sum(r['seconds'] for r in receipts)
    hstart=min(r['start'] for r in receipts);hend=max(r['end'] for r in receipts)
    from datetime import datetime
    hb=datetime.fromisoformat(hstart);he=datetime.fromisoformat(hend)
    macros('MainWallMinutes',f'{(he-hb).total_seconds()/60:.1f}');macros('MainServiceHours',f'{total_seconds/3600:.2f}')
    macros('RunTimeRange',f'{min(r["seconds"] for r in receipts):.1f}--{max(r["seconds"] for r in receipts):.1f}')
    joblist={x['key']:x for x in jobs}
    cells=[]; alltable=[]; coretable=[]; sensitivity=[]; diag=[]
    for p in PANELS:
        pr=PANELS[p]; count=pr[4]
        for w in pr[-1]:
            rr=groups[p,w]; assert len(rr)==count
            avg={k:float(np.mean([z[k] for z in rr])) for k in ('A','B','O','gap','expression')}
            h={k:sum(z['category']==k for z in rr) for k in ('grok','other_b','fit_only','neither')}
            nA=sum(z['fit_at'] is not None for z in rr); nB=sum(z['test_at'] is not None for z in rr);nO=sum(z['orbit_at'] is not None for z in rr)
            k,lo,hi=wilson(h['grok'],count)
            final=boot([x['final_test_correct']/x['n_held'] for x in rr]); match=boot([x['matched_test_correct']/x['n_held'] for x in rr]);
            cells.append(dict(panel=p,width=w,n=count,p=pr[0],fraction=pr[1],decay=pr[2],variant=pr[3],nA=nA,nB=nB,nO=nO,
                              **h,grokrate=k,grok_lo=lo,grok_hi=hi,**avg,final_acc=final[0],final_lo=final[1],final_hi=final[2],
                              matched_acc=match[0],matched_lo=match[1],matched_hi=match[2],matched_updates=rr[0]['matched_updates']))
            word=p.title()+TOK[w]
            for key,value in [('BCount',nB),('OCount',nO),('GrokCount',h['grok']),('GrokCI',ci_string((k,lo,hi),0,100)),('BClock',fnum(avg['B'])),('OClock',fnum(avg['O'])),('AClock',fnum(avg['A'])),('Final',ci_string(final,1,100))]:
                macros(word+key,value)
            srs=[]
            for pct,dl in [(95,500),(99,500),(99,1000),(95,1000)]:
                sr=[blockrows(joblist[z['key']],data[z['key']],pct,dl) for z in rr]
                k0=sum(z['grok'] for z in sr)
                sensitivity.append(dict(panel=p,width=w,threshold=pct,minimum_lag=dl,blocks=count,n_grok=k0,n_test=sum(z['test_at'] is not None for z in sr)))
                srs.append(k0)
            if p in ('base','zero'):
                coretable.append([f'{pr[2]:g}',w,nA,nB,h['grok'],h['fit_only'],fnum(avg['A']),fnum(avg['O']),fnum(avg['B'])]);
            slow=sum(z['slow_candidate'] for z in rr)
            alltable.append([LABEL[p],w,count,nA,nB,nO,h['grok'],h['other_b'],h['fit_only'],h['neither'],slow])
            if p in ('base','zero'):
                a=np.array([[r[k] for k in ('rm1000','em1000','rd1000','or1000')] for r in rr]);
                splitacc=np.array([[z['raw1000']/z['n_held'],z['half1000']/z['n_held'],z['orb1000']] for z in rr]);
                half=boot(splitacc[:,1]-splitacc[:,0]); macros(word+'HalfGain',ci_string(half,1,100))
                for k,v in zip(['Raw','Half','Orbit'],splitacc.mean(axis=0)): macros(word+k+'Earl',fnum(v*100,1))
                diag.append(dict(panel=p,width=w, n=count, **dict(zip('rule_margin residual_margin residual_rms orbit_rms'.split(),a.mean(axis=0))),
                                 **dict(zip(['raw','half','orbit'],splitacc.mean(axis=0))),half_gain=half[0],half_lo=half[1],half_hi=half[2]))
        if p=='base': coretable.append(None)
    savecsv(out/'cells.csv',cells);savecsv(out/'sensitivity.csv',sensitivity);savecsv(out/'intervention.csv',diag)
    tab(tex/'core.tex',['$\\lambda$','$w$','Fit','Gen.','Grok','Fit only','$\\bar{A}$','$\\bar{O}$','$\\bar{B}$'],coretable,'rrrrrrrrr')
    tab(tex/'counts.tex',['Panel','$w$','$n$','Fit','Gen.','Orbit','Grok','Other gen.','Fit only','Neither','Slow$^*$'],alltable,'lrrrrrrrrrr')
    spectab=[]
    for p in ('base','zero','sparse','dense','larger'):
        for w in W:
            sr=[r for r in sensitivity if r['panel']==p and r['width']==w];spectab.append([LABEL[p],w,sr[0]['blocks'],*[x['n_grok'] for x in sr]])
    tab(tex/'sensitivity.tex',['Panel','$w$','$n$','95 / 500','99 / 500','99 / 1,000','95 / 1,000'],spectab,'lrrrrrr')
    effectrows=[]; effecttab=[]; effects={}; vectors={}; perblock=[]
    for p in PANELS:
        aa,bb=groups[p,32],groups[p,256];assert [z['block'] for z in aa]==[z['block'] for z in bb]
        field=lambda c:np.array([r[c] for r in aa])-np.array([r[c] for r in bb]);
        g,e=field('B'),field('O');r=g-e
        dic={'G':g,'E':e,'R':r,'C':r-e,'FitShift':field('A'),'GapShift':field('gap'),
             'IncidenceShift':-field('grok'), 'MatchedShift':-field('matched_test_correct')/aa[0]['n_held'],
             'FinalShift':-field('final_test_correct')/aa[0]['n_held']}
        for i,block in enumerate(aa): perblock.append(dict(panel=p,block=block['block'],**{k:v[i] for k,v in dic.items()}))
        for k,v in dic.items():
            est=ci(v);effects[p,k]=est;vectors[p,k]=v; bt=boot(v)
            effectrows.append(dict(panel=p,contrast=k,n=len(v),estimate=est[0],lower=est[1],upper=est[2],boot_lower=bt[1],boot_upper=bt[2],
                                   n_negative=int((v<0).sum()),n_tie=int((v==0).sum()),n_positive=int((v>0).sum()),sd=float(np.std(v,ddof=1))))
            macros(p.title()+k+'CI',ci_string(est,1,100) if k in ('IncidenceShift','MatchedShift','FinalShift') else ci_string(est))
            if p=='base':
                macros('Boot'+k,ci_string(bt))
                macros('Positive'+k,int((v>0).sum()))
                macros('Sign'+k,ci_string(wilson(int((v>0).sum()),len(v)),0,100))
        if p in ('base','zero','sparse','dense','larger'):
            effecttab.append([LABEL[p],len(aa),*[ci_string(effects[p,k],2,1/1000) for k in ('G','E','C','GapShift')]])
    inter=ci(vectors['base','G']-vectors['zero','G']); macros('DecayInteraction',ci_string(inter))
    effectrows.append(dict(panel='base_minus_zero',contrast='G',n=len(vectors['base','G']),estimate=inter[0],lower=inter[1],upper=inter[2],
                           boot_lower='',boot_upper='',n_negative='',n_tie='',n_positive='',sd=''))
    savecsv(out/'effects.csv',effectrows); savecsv(out/'paired_blocks.csv',perblock)
    tab(tex/'contrasts.tex',['Panel','$n$','Raw $G$','Orbit $E$','Dominance $C$','Gap shift'],effecttab,'lrrrrr')
    aux=[]
    for p in ('base','zero','frozen','shuffle'):
        for w in (32,256):
            z=next(r for r in cells if r['panel']==p and r['width']==w); aux.append([LABEL[p],w,z['nA'],z['nB'],z['n'],fnum(z['A']),ci_string((z['final_acc'],z['final_lo'],z['final_hi']),1,100)])
    tab(tex/'controls.tex',['Panel','$w$','Fit','Gen.','$n$','$\\bar A$','Final held-out (\\%)'],aux,'lrrrrrr')
    cost=[]
    for w in W:
        z=next(r for r in cells if r['panel']=='base' and r['width']==w); cost.append([w,z['matched_updates'],ci_string((z['matched_acc'],z['matched_lo'],z['matched_hi']),1,100),ci_string((z['final_acc'],z['final_lo'],z['final_hi']),1,100)])
    tab(tex/'cost.tex',['$w$','Updates at proxy cap','Accuracy at proxy cap (\\%)','Accuracy at 8,000 (\\%)'],cost,'rrrr')
    ledger=PanelLedger(revision)
    plot_curves(data,groups,tex,ledger);plot_rates(groups,effects,tex,ledger);plot_attenuation(data,groups,tex,ledger)
    probe_plan=json.loads(Path('probe_plan.json').read_text())['spec']; keys=probe_plan['keys']; ldat={}; loo_stats=[]
    for key in keys:
        path=args.probes/(key+'.csv'); r=json.loads(path.with_suffix('.json').read_text());
        assert r['exit_status']==0 and r['source']==probe_plan['probe_sha256'] and r['trace_sha256']==digest(path)
        base=(args.runs/(key+'.csv')).read_text().splitlines(); obs=path.read_text().splitlines()
        assert len(obs)==len(base) and all(x.rsplit(',',2)[0]==y for x,y in zip(obs,base)),key
        a=np.asarray([list(map(int,x.rsplit(',',2)[1:])) for x in obs[1:]])
        assert np.all(a[:,0]>0); ldat[key]=a.T
        job=next(j for j in jobs if j['key']==key);n=a[0,0];m=job['p']**2-int(job['p']**2*job['fraction']); assert np.all(a[:,0]==n)
        c=crossing(a[:,1],n);loo_stats.append(dict(key=key,n_eligible=n,n_held=m,cross_at=c,early=a[1000//CK,1]/n,final=a[-1,1]/n))
    macros('ProbeRuns',len(keys));savecsv(out/'loo.csv',loo_stats)
    for p in ('base','zero','sparse'):
        for w in (32,256):
            subset=[r for r in loo_stats if r['key'].startswith(f'{p}-w{w}-')]; word=p.title()+TOK[w];
            macros(word+'LooEarly',ci_string(boot([r['early'] for r in subset]),1,100));macros(word+'LooN',sum(r['cross_at'] is not None for r in subset))
    subset={r['key']:r for r in loo_stats}
    q=lambda key: H if subset[key]['cross_at'] is None else subset[key]['cross_at']
    loogroups=[]
    for panel in ('base','zero','sparse'):
        left,right=groups[panel,32],groups[panel,256]
        loo_e=np.array([q(a['key'])-q(b['key']) for a,b in zip(left,right)])
        for k,v in [('Orbit',loo_e),('Dominance',vectors[panel,'G']-2*loo_e)]:
            x=ci(v); macros(panel.title()+'Loo'+k,ci_string(x));
            loogroups.append(dict(panel=panel,contrast=k,n=len(v),estimate=x[0],lower=x[1],upper=x[2]))
    savecsv(out/'loo_effects.csv',loogroups)
    probe_receipts=[json.loads((args.probes/(k+'.json')).read_text()) for k in keys]
    hrs=sum((datetime.fromisoformat(r['end'])-datetime.fromisoformat(r['start'])).total_seconds() for r in probe_receipts)/3600
    macros('ProbeServiceHours',f'{hrs:.2f}'); macros('ProbeWallMinutes',f'{(datetime.fromisoformat(max(r["end"] for r in probe_receipts))-datetime.fromisoformat(min(r["start"] for r in probe_receipts))).total_seconds()/60:.1f}')
    macros('LooEligible',f'{min(r["n_eligible"]/r["n_held"] for r in loo_stats)*100:.1f}')
    plot_loo(ldat,data,groups,tex,ledger);ledger.save(out)
    (tex/'numbers.tex').write_text('% Generated by analyze.py; source: results/*.csv\n'+''.join(f'\\newcommand{{\\{k}}}{{{v}}}\n' for k,v in macro.items()))
    (out/'numbers.json').write_text(json.dumps(macro,indent=2)+'\n');print(f'{len(rows)} runs; {len(keys)} probe replays; snapshot {revision}')

if __name__=='__main__': main()
