#!/usr/bin/env python3
"""Reduce frozen ledgers, generate all statistical figures, TeX tables, and numeric macros."""
import argparse
import csv
import json
import heapq
from pathlib import Path
import numpy as np
from scipy.stats import beta
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as tick

from fetch import ROOT, sha
from run import get_plan, fingerprint, jobs

LABEL={'arena':'Arena', 'mt_h':'MT Human', 'mt_g':'MT GPT-4', 'arena100':'Arena ($\\geq$100)',
       'mt_h_full':'MT Human (unmatched)', 'mt_g_full':'MT GPT-4 (unmatched)'}
ARMS={'uniform':'Uniform rows','matchup':'Matchup burst','question':'Question burst'}
COLORS={'uniform':'#006caa','matchup':'#b44817','question':'#674296'}
MARKERS={'uniform':'o','matchup':'s','question':'^'}
FIELDS=['max_runner_lead','local_max_runner_lead','kendall_count','runner_gap','local_runner_gap']


def dump(path,obj):
    path.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')


def write_csv(path,rows):
    rows=iter(rows); first=next(rows)
    with open(path,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(first)); w.writeheader(); w.writerow(first); w.writerows(rows)


def load(res):
    plan=get_plan(); manifest=json.loads((res/'manifest.json').read_text()); reps=plan['reps']
    assert manifest['plan']==plan and manifest['reps']==reps and not manifest['canary']
    assert manifest['tag']==fingerprint(plan,reps,False)
    assert set(q.stem for q in res.glob('*.npz'))==set(jobs(plan))
    meta, trials, masks={}, {}, {}
    for j in jobs(plan):
        with np.load(res/f'{j}.npz',allow_pickle=False) as z:
            assert str(z['tag'])==manifest['tag']
            ds=json.loads(str(z['metadata'])); names=['mt_h','mt_g'] if j=='mt_pair' else [j]
            assert names==[d['panel'] for d in ds]
            arms=plan['arms']+(['question'] if j=='mt_pair' else [])
            assert set(z.files)=={'tag','metadata','ks',*arms,*(a+'_masksha' for a in arms)}
            for i,d in enumerate(ds):
                p=d['panel']; assert p not in meta
                ks=[max(1,d['n']*f//10000) for f in plan['fractions_per_10000']]
                assert list(z['ks'])==ks
                d['ks']=ks; meta[p]=d
                for a in arms:
                    x=z[a]; assert x.shape==(len(ds),reps,len(ks),len(FIELDS)) and np.isfinite(x).all()
                    sub=x[i]; cnt=sub[:,:,2]
                    assert np.all(cnt==cnt.astype(int)) and (cnt>=0).all() and (cnt<=d['possible_pairs']).all()
                    assert np.all(sub[:,:,0]>=-sub[:,:,3]-1e-12)
                    trials[p,a]=sub; masks[p,a]=str(z[a+'_masksha'])
    return manifest,meta,trials,masks


def cp(x,n,alpha=.05):
    return (float(beta.ppf(alpha/2,x,n-x+1)) if x else 0.,
            float(beta.ppf(1-alpha/2,x+1,n-x)) if x<n else 1.)


def delta(x,y):
    # Match by replay ID; for contrasts of mechanisms the two streams are independent.
    n=len(x); a=int((x&~y).sum()); b=int((y&~x).sum())
    lo_a,hi_a=cp(a,n,.025); lo_b,hi_b=cp(b,n,.025)
    return dict(value=(a-b)/n,lower=lo_a-hi_b,upper=hi_a-lo_b,plus=a,minus=b,draws=n)


def summarize(manifest,meta,trials):
    plan=manifest['plan']; N=manifest['reps']; tol=plan['rank_tol']; fs=plan['fractions_per_10000']
    rows={}
    for (p,a),v in trials.items():
        d=meta[p]
        for i,(f,k) in enumerate(zip(fs,d['ks'])):
            x=v[:,i,:]; top=x[:,0]>=-tol; pin=int(top.sum()); lo,hi=cp(pin,N)
            m,s=d['uniform_moments'][i]
            rows[p,a,f]={'panel':p,'arm':a,'fraction_10000':f,'k':k,'n':d['n'],'draws':N,
                         'actual_fraction':k/d['n'],'events':pin,'risk':pin/N,'lo':lo,'hi':hi,
                         'numerical_ties':int((np.abs(x[:,0])<=tol).sum()),
                         'mean_kendall':float(x[:,2].mean()/d['possible_pairs']),
                         'local_disagreements':int((top!=(x[:,1]>=-tol)).sum()),
                         'mean_runner_change':float(x[:,3].mean()-d['gap']),
                         'sd_runner_change':float(x[:,3].std(ddof=1)),
                         'local_runner_change_mean':float(x[:,4].mean()-d['gap']),
                         'local_runner_change_sd':float(x[:,4].std(ddof=1)),
                         'uniform_runner_change_mean_theory':m, 'uniform_runner_change_sd_theory':s**.5,
                         'runner_loss_events':int((x[:,3]<=tol).sum()),
                         'near_zero_runner_change':float((np.abs(x[:,3]-d['gap'])<=d['gap']/2).mean()),
                         'runner_linear_mae':float(np.abs(x[:,3]-x[:,4]).mean())}
    diffs={}
    for p in plan['panels']:
        for f in fs:
            i=fs.index(f)
            x=trials[p,'matchup'][:,i,0]>=-tol; y=trials[p,'uniform'][:,i,0]>=-tol
            diffs[p,'M-U',f]=delta(x,y)
    for a in ['uniform','matchup','question']:
        for f in fs:
            i=fs.index(f)
            diffs['MT-G-H',a,f]=delta(trials['mt_g',a][:,i,0]>=-tol,trials['mt_h',a][:,i,0]>=-tol)
    return rows,diffs


def vecplot(assets,res,manifest,meta,rows,diffs,trials):
    plt.rcParams.update({'font.size':9,'axes.titlesize':10,'axes.labelsize':9,'axes.spines.top':False,
                         'axes.spines.right':False,'xtick.labelsize':8,'ytick.labelsize':8,'pdf.fonttype':42,
                         'legend.fontsize':8,'legend.frameon':False,'lines.linewidth':1.15})
    plan=manifest['plan']; tag=manifest['tag']; N=manifest['reps']; fs=plan['fractions_per_10000']
    anchor=plan['anchor_per_10000']; ys=plan['nba_years']; nbas=[f'nba{y}' for y in ys]
    fig,axs=plt.subplots(2,2,figsize=(5.50,5.08),layout='constrained'); fig.get_layout_engine().set(h_pad=.10,w_pad=.08)
    P=[]; S={}
    def reg(ax,panel,series,x,keys,dr,arm,style,contrast='none',is_diff=False,label=None):
        ds=list(dr)
        y,lo,hi=(np.asarray([d[key] for d in ds])*100 for key in (('value','lower','upper') if is_diff else ('risk','lo','hi')))
        c=COLORS.get(arm,'#333333'); m=MARKERS.get(arm,'D')
        ax.vlines(x,lo,hi,color=c,lw=.8,zorder=2)
        ax.plot(x,y, linestyle=style,marker=m,c=c,ms=4.1,mfc='white' if style=='--' else c,label=label,zorder=3)
        for point,v,ll,uu,d in zip(keys,y,lo,hi,ds):
            P.append(dict(panel=panel,series=series,point=point,snapshot=tag,status='measured',estimate=v,
                          lower=ll,upper=uu,interval='ci',scope='pointwise',level=.95,n_independent=N,n_eligible=N,
                          n_evaluated=N,n_events='',source_events='' if is_diff else d['events']))
        S.setdefault(panel,{})[series]={'quantity':'estimate','contrast':contrast,'points':list(keys),
                           'support':f'{N} independent random edit masks per point, fixed archive(s)', 'interval':'ci',
                           'scope':'pointwise','level':.95,'method':'Bonferroni rectangle on discordances' if is_diff else 'Clopper-Pearson',
                           'display_scale':'percentage points' if is_diff else 'percentage of replays'}
    for i,(panel,panels,label) in enumerate([('arena',['arena'],'(a) Arena'),('mt',['mt_h','mt_g'],'(b) Matched MT-Bench')]):
        ax=axs[0,i]; ax.set_title(label,loc='left',fontweight='bold')
        for ip,p in enumerate(panels):
            for ia,a in enumerate(['uniform','matchup']):
                x=np.array(fs)/100
                if i:
                    x=x*np.exp(.074*(ip*2+ia-1.5))
                leg=ARMS[a] if not i else ('Human' if ip==0 else 'GPT-4')+' / '+('rows' if ia==0 else 'burst')
                reg(ax,panel,f'{p}:{a}',x,[str(f) for f in fs],[rows[p,a,f] for f in fs],a,
                    '--' if ip==1 else '-',label=leg)
        ax.set_xscale('log'); ax.set_xticks(np.array(fs)/100,labels=['0.1','0.25','0.5','1','2'])
        ax.xaxis.set_minor_locator(tick.NullLocator()); ax.set_xlim(.077,2.65)
        ax.set_xlabel('Nominal rows reversed (%)'); ax.set_ylabel('Top-1 loss (%)'); ax.legend(loc='upper left',ncol=1 if not i else 2, columnspacing=.8)
        ax.set_ylim((-1,35) if not i else (-.075,1.08)); ax.grid(axis='y',alpha=.2)
    ax=axs[1,0]; ax.set_title('(c) NBA: per-season risk',loc='left',fontweight='bold')
    for a,offset in [('uniform',-.12),('matchup',.12)]:
        reg(ax,'nba',a,np.arange(len(ys))+offset,[str(y) for y in ys],[rows[p,a,anchor] for p in nbas],a,'none')
    ax.set_ylabel('Top-1 loss (%)'); ax.set_ylim(-1.9,43); ax.grid(axis='y',alpha=.2)
    ax=axs[1,1]; ax.set_title('(d) NBA: burst minus rows',loc='left',fontweight='bold')
    ax.axhline(0,c='.5',lw=.8,ls='--',zorder=1)
    reg(ax,'nba_delta','difference',np.arange(len(ys)),[str(y) for y in ys],
        [diffs[p,'M-U',anchor] for p in nbas],None,'none','matchup burst minus uniform rows',True)
    ax.set_ylabel('Risk difference (pp)'); ax.set_ylim(-14,12); ax.grid(axis='y',alpha=.2)
    for ax in axs[1]:
        ax.set_xticks(range(len(ys)),labels=[str(y)[-2:] for y in ys]); ax.set_xlim(-.55,len(ys)-.45)
        ax.set_xlabel('Season end year')
    fig.savefig(assets/'risk.pdf',metadata={'CreationDate':None,'ModDate':None}); plt.close(fig)
    pmap={k:{'unit':('percentage points' if k=='nba_delta' else 'percent'),
             'population':('ten fixed NBA seasons' if k.startswith('nba') else 'fixed '+k+' archive(s)'),
             'independent_unit':'edit replay','y_min':ax.get_ylim()[0],'y_max':ax.get_ylim()[1], 'series':S[k]}
          for k,ax in zip(['arena','mt','nba','nba_delta'],axs.flat)}
    # Reference display for the proof checker uses fractions, not percent, for the
    # rate type. Here the axis and estimates are explicitly stored in percent units.
    write_csv(res/'plot_points.csv',P); dump(res/'plot_panels.json',dict(snapshot=tag,panels=pmap))

    fig,axs=plt.subplots(1,2,figsize=(5.50,2.38),layout='constrained',sharey=True); fig.get_layout_engine().set(w_pad=.09)
    ec=[]; i=fs.index(anchor)
    smallest=min(nbas,key=lambda p:meta[p]['gap'])
    for p,ax,letter,title in zip(['arena',smallest],axs,['(a)','(b)'],['Arena',f'NBA {smallest[-4:]}']):
        gap=meta[p]['gap']; radius=0.
        for a in ['uniform','matchup']:
            losses=gap-trials[p,a][:,i,3]
            x,c=np.unique(losses,return_counts=True)
            # Pre convention is P(loss >= x), including each knot.
            tail=(N-np.r_[0,c.cumsum()[:-1]])/N
            ax.step(x,tail,where='pre',c=COLORS[a],ls='-' if a=='uniform' else '--',label=ARMS[a])
            ec.extend(dict(panel=p,arm=a,loss=float(xx),tail=float(yy),at_knot=int(nn)) for xx,yy,nn in zip(x,tail,c))
            radius=max(radius,float(np.max(np.abs(x))))
        ax.axvline(gap,ls=':',lw=1.1,c='#222222',label='Original gap')
        ax.set_title(letter+' '+title,loc='left',fontweight='bold')
        ax.set_xscale('symlog',linthresh=.05); ax.set_xlim(-1.08*radius,1.08*radius)
        ticks=[-.25,-.05,0,.05,.25,1.]
        tx=[x for x in ticks if abs(x)<1.08*radius]; ax.set_xticks(tx,labels=[format(x,'.2f').rstrip('0').rstrip('.') for x in tx]); ax.xaxis.set_minor_locator(tick.NullLocator())
        ax.set_ylim(-.02,1.03)
        ax.grid(axis='y',alpha=.23)
    axs[0].set_ylabel('Survival fraction'); axs[1].legend(loc='upper right',bbox_to_anchor=(1,1),labelspacing=.25)
    fig.supxlabel('Refitted drop in the original runner-up gap (log-odds)',fontsize=9)
    fig.savefig(assets/'tails.pdf',metadata={'CreationDate':None,'ModDate':None}); plt.close(fig)
    write_csv(res/'tail_points.csv',ec)


def pct(x,p=2): return f'{100*x:.{p}f}'
def integer(x): return f'{x:,}'
def head(w): return '--' if w is None else str(w['k'])
def bracket(z): return f"{pct(z['risk'])} [{pct(z['lo'])}, {pct(z['hi'])}]"
def signz(x,p=2): return f'{100*x:+.{p}f}'.lstrip('+')
def safew(d): return f"{d['safe_k']}" if d['safe_k']>=0 else '--'


def tables_macros(assets,res,manifest,meta,rows,diffs):
    plan=manifest['plan']; f=plan['anchor_per_10000']; N=manifest['reps']; ys=plan['nba_years']; nba=[meta[f'nba{y}'] for y in ys]
    def table(file,cols,header,body):
        (assets/file).write_text('\\begin{tabular}{'+cols+'}\n\\toprule\n'+header+' \\\\\n\\midrule\n'+'\n'.join(' & '.join(row)+' \\\\' for row in body)+'\n\\bottomrule\n\\end{tabular}\n')
    def wit(d): return [head(d['witnesses'][a]) for a in plan['witness_rules']]
    def core(d): return [LABEL[d['panel']],integer(d['n']),str(d['m']),str(d['pairs']),f"{d['gap']:.3f}",str(d['cap']),safew(d),*wit(d)]
    def rnge(vec):
        return f'{min(vec):,}--{max(vec):,}' if min(vec)!=max(vec) else str(min(vec))
    table('cohorts.tex','lrrrrrrrrr',r'Archive & Rows & Items & Pairs & Gap & Cap & Safe & H2H & Endpt. & Graph',
          [core(meta[p]) for p in ['arena','mt_h','mt_g']]+[ ['NBA (season ranges)',rnge([d['n'] for d in nba]),'30','435',
              f"{min(d['gap'] for d in nba):.3f}--{max(d['gap'] for d in nba):.3f}",rnge([d['cap'] for d in nba]),
              rnge([d['safe_k'] for d in nba]),'see App.',rnge([d['witnesses']['incident']['k'] for d in nba]),rnge([d['witnesses']['graph']['k'] for d in nba])]])
    def nb(d):
        p=d['panel']; u,m=rows[p,'uniform',f],rows[p,'matchup',f]; zz=diffs[p,'M-U',f]
        return [p[-4:],str(u['k']),pct(u['risk']),pct(m['risk']),f"{signz(zz['value'])} [{signz(zz['lower'])}, {signz(zz['upper'])}]",str(d['cap']),safew(d),*wit(d)]
    table('nba.tex','rrrrrrrrrr',r'Year & $k$ & Rows (\%) & Burst (\%) & Diff. [95\% interval] (pp) & Cap & Safe & H2H & Endpt. & Graph',[nb(d) for d in nba])
    table('sensitivity.tex','lrrrrrr',r'Archive & Rows & Items & $k$ & Uniform risk (\%) & Burst risk (\%) & Graph',
          [[LABEL[p],integer(meta[p]['n']),str(meta[p]['m']),str(rows[p,'uniform',f]['k']),bracket(rows[p,'uniform',f]),
            bracket(rows[p,'matchup',f]),head(meta[p]['witnesses']['graph'])] for p in ['arena100','mt_h_full','mt_g_full']])
    table('mt_extra.tex','llrrr',r'Mechanism & Budget & Human loss (\%) & GPT-4 loss (\%) & GPT-4 minus Human (pp)',
          [[ARMS[a],f'{z/100:g}\\%',bracket(rows['mt_h',a,z]),bracket(rows['mt_g',a,z]),
            f"{signz(diffs['MT-G-H',a,z]['value'])} [{signz(diffs['MT-G-H',a,z]['lower'])}, {signz(diffs['MT-G-H',a,z]['upper'])}]" ]
           for z in [f,plan['fractions_per_10000'][-1]] for a in ['uniform','matchup','question']])
    best=max(nba,key=lambda d:diffs[d['panel'],'M-U',f]['value'])
    worst=min(nba,key=lambda d:diffs[d['panel'],'M-U',f]['value'])
    F=plan['fractions_per_10000'][-1]
    v=[]
    def add(name,value,places=0,**kw):
        v.append(dict(id=name,value=value,places=places,shown=f'{value:.{places}f}',**kw))
    def r(name,p,a,f=f):
        row=rows[p,a,f]; key=f'{p}:{a}:{f}'
        for lab,metric in [('Risk','risk'),('Lo','lo'),('Hi','hi'),('Kendall','mean_kendall')]:
            add(name+lab,100*row[metric],2,key=key,metric=metric)
        add(name+'Events',row['events'],key=key,metric='events')
        add(name+'K',row['k'],key=key,metric='k')
    def dif(name,p,a,fr=f):
        for l,k in [('Diff','value'),('Lo','lower'),('Hi','upper')]:
            add(name+l,100*diffs[p,a,fr][k],2,key=f'{p}:{a}:{fr}',metric=k)
    r('ArenaUniform','arena','uniform'); r('ArenaBurst','arena','matchup'); dif('ArenaD','arena','M-U')
    r('NBAWorstUniform',worst['panel'],'uniform'); r('NBAWorstBurst',worst['panel'],'matchup'); dif('NBAWorstD',worst['panel'],'M-U')
    r('NBABestUniform',best['panel'],'uniform'); r('NBABestBurst',best['panel'],'matchup'); dif('NBABestD',best['panel'],'M-U')
    r('MTHumanBig','mt_h','matchup',F); r('MTGPTBig','mt_g','matchup',F); dif('MTBigD','MT-G-H','matchup',F)
    dif('MTAnchorD','MT-G-H','matchup')
    r('ArenaSmallU','arena','uniform',plan['fractions_per_10000'][0]); r('ArenaSmallM','arena','matchup',plan['fractions_per_10000'][0]);
    r('MTHumanAnchor','mt_h','matchup'); r('MTGPTAnchor','mt_g','matchup')
    add('BestYear',int(best['panel'][-4:]),key=best['panel'],metric='year')
    add('SmallestGapYear',int(min(nba,key=lambda d:d['gap'])['panel'][-4:]),key='nba',metric='min_gap_year')
    add('WorstYear',int(worst['panel'][-4:]),key=worst['panel'],metric='year')
    add('RowsArenaRaw',manifest['flow']['arena']['raw'],key='flow:arena',metric='raw')
    add('RowsArenaTies',manifest['flow']['arena']['ties'],key='flow:arena',metric='ties')
    add('MTQuestions',manifest['flow']['mt_match']['questions'],key='flow:mt_match',metric='questions')
    add('MTDisagreement',manifest['flow']['mt_match']['label_disagreement'],key='flow:mt_match',metric='label_disagreement')
    for p,name in [('arena','Arena'),('mt_h','MTHuman'),('mt_g','MTGPT')]:
        d=meta[p]; add(name+'Gap',d['gap'],3,key=p,metric='gap'); add(name+'N',d['n'],key=p,metric='n')
        if d['witnesses']['graph'] is not None:
            w=d['witnesses']['graph']['k']; add(name+'WinAt',w,key=p,metric='graph.k'); add(name+'WinPct',w/d['n']*100,4,key=p,metric='graph.percent')
        add(name+'Safe',d['safe_k'],key=p,metric='safe_k')
    add('Replays',N,key='protocol',metric='reps')
    add('AllReplays',sum(int(x['draws']) for x in rows.values()),key='all',metric='fit_count')
    add('NBAYears',len(nba),key='nba',metric='season_count')
    add('NbaHeadMisses',sum(d['witnesses']['direct'] is None for d in nba),key='nba',metric='h2h_none')
    add('EqualWitness',sum(d['witnesses']['incident']==d['witnesses']['graph'] for d in meta.values()),key='all',metric='equal_witness')
    add('AllPanels',len(meta),key='all',metric='panels')
    add('NbaKendallNegative',sum(rows[d['panel'],'matchup',f]['mean_kendall']<rows[d['panel'],'uniform',f]['mean_kendall'] for d in nba),key='nba',metric='kendall_negative')
    add('NbaSdPositive',sum(rows[d['panel'],'matchup',f]['sd_runner_change']>rows[d['panel'],'uniform',f]['sd_runner_change'] for d in nba),key='nba',metric='sd_positive')
    for p,pre in [('arena','Arena'),(worst['panel'],'NBAWorst'),('mt_h','MTHuman'),('mt_g','MTGPT')]:
        for a,s in [('uniform','U'),('matchup','M')]:
            rr=rows[p,a,f]; key=f'{p}:{a}:{f}'
            add(pre+s+'Std',rr['sd_runner_change'],3,key=key,metric='sd_runner_change');
            add(pre+s+'LocalStd',rr['local_runner_change_sd'],3,key=key,metric='local_runner_change_sd');
            add(pre+s+'Near',rr['near_zero_runner_change']*100,2,key=key,metric='near_zero_runner_change');
            add(pre+s+'LinDis',rr['local_disagreements']/N*100,2,key=key,metric='local_disagreements');
    lse=[(x['local_disagreements']/N,key) for key,x in rows.items() if key[-1]==f]; mx,key=max(lse)
    add('MaxLinDis',mx*100,2,key=':'.join(map(str,key)),metric='local_disagreements')
    assert all(d['id'].isalpha() for d in v), 'TeX control words must be alphabetic'
    text=''.join('\\newcommand{\\'+d['id']+'}{\\claimnum{'+d['id']+'}{'+d['shown']+'}}\n' for d in v)
    (assets/'numbers.tex').write_text(text)
    dump(res/'numeric_sources.json',v)
    dump(res/'numeric_rows.json',[dict(row_id=d['id'],arm='as_keyed',metric=d['metric'],unit='as_displayed',split='fixed',
                  cohort=d['key'],denominator='conditional archive or draw',n=N,aggregation='see_numeric_sources',scope=manifest['tag'],value=d['value']) for d in v])
    dump(res/'numeric_claims.json',[dict(id=d['id'],value_row=d['id'],op='identity',digits=d['places']) for d in v])


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--results',type=Path,default=ROOT/'results')
    ap.add_argument('--assets',type=Path,default=ROOT/'paper/generated')
    args=ap.parse_args(); assets=args.assets; res=args.results
    assets.mkdir(parents=True,exist_ok=True)
    manifest,meta,trials,masks=load(res); rows,diffs=summarize(manifest,meta,trials)
    write_csv(res/'summary.csv',rows.values())
    write_csv(res/'contrasts.csv',(dict(panel=p,arm=a,fraction_10000=f,**d) for (p,a,f),d in diffs.items()))
    dump(res/'cohorts.json',meta)
    dump(res/'reduction_receipt.json',dict(revision=manifest['tag'],shards={p.name:sha(p) for p in sorted(res.glob('*.npz'))},
                    arms=[dict(panel=p,arm=a,masksha=m) for (p,a),m in masks.items()],trial_metrics=FIELDS))
    vecplot(assets,res,manifest,meta,rows,diffs,trials)
    tables_macros(assets,res,manifest,meta,rows,diffs)
    print('generated',len(rows),'rate cells;',len(diffs),'contrasts; from',len(meta),'archives')

if __name__=='__main__':
    main()
