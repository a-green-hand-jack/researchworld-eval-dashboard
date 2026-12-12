"""Verify, reduce and render the archived checkpoint observations."""
import argparse
import csv
import json
from pathlib import Path
import re
import numpy as np
from scipy.stats import beta, t, binomtest
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from batch import grid, SEEDS
from train import path_for

BOOT_SEED = 4729
N_BOOT = 20000
H = 2500
FRACTIONS = (.55,.8)
WIDTHS = (16,64,192)
DECAYS = (.25,.8)
COLORS = ['#475264','#007c82','#b84c00']
CLS = ['step','train_correct','holdout_correct','train_ce','holdout_ce','param_sqnorm']

def load(root, stage):
    where = root/stage
    cfgs = list(grid(stage)); paths = [path_for(where,c) for c in cfgs]
    assert set(paths)==set(where.glob('*.json')), (set(paths)-set(where.glob('*.json')), set(where.glob('*.json'))-set(paths))
    data=[]; hashes={}; splits={}
    for c,p in zip(cfgs,paths):
        r=json.loads(p.read_text()); h=np.asarray(r['history'],dtype=float)
        expected=sorted(set(range(0,c['steps']+1,c['every']))|{c['steps']})
        assert (h[:,0]==expected).all() and np.isfinite(h).all() and r['columns']==CLS and r['config']==c
        assert r['n_train']==int(c['p']**2*c['fraction']) and r['n_train']+r['n_test']==c['p']**2
        assert (h[:,1:3]>=0).all() and (h[:,1:3]<=[r['n_train'],r['n_test']]).all() and (h[:,1:3]%1==0).all()
        assert r['n_params']==3*c['p']*c['width'] and (h[:,3:]>=0).all()
        if stage!='pilot':
            assert r['n_trainable']==(1 if c.get('features')=='frozen' else 3)*c['p']*c['width']
        s=(c['p'],c['seed'],c['fraction']); l=(*s,c['labels'])
        assert splits.setdefault(s,r['split_sha256'])==r['split_sha256']
        assert hashes.setdefault(l,r['train_y_sha256'])==r['train_y_sha256']
        r['h']=h; data.append(r)
    # Check shuffled labels actually differ from true labels in every observed split with both.
    for (p,s,f,l),value in hashes.items():
        if l=='shuffle':
            assert value!=hashes[(p,s,f,'rule')]
    return data

def first(step, correct, total, pct, k):
    count = np.convolve((correct*100>=pct*total).astype(int), np.ones(k,dtype=int),'valid') if len(step)>=k else []
    i=np.flatnonzero(np.asarray(count)==k)
    return int(step[i[0]]) if len(i) else None

def metrics(r,pct=98,k=3,gap=100):
    h=r['h']; c=r['config']; horizon=c['steps']; n_train=r['n_train']; n_test=r['n_test']
    f=first(h[:,0],h[:,1],n_train,pct,k); g=first(h[:,0],h[:,2],n_test,pct,k)
    d=g-f if g is not None and f is not None else None
    # Numerically coded flags keep paired subtraction meaningful.
    return dict(F=f,G=g,lag=d,fit=int(f is not None),generalized=int(g is not None),
                delayed=int(d is not None and d>=gap),fit_only=int(f is not None and g is None),
                both_short=int(d is not None and d<gap),no_fit=int(f is None),g_without_fit=int(f is None and g is not None),
                capped_F=horizon if f is None else f,capped_G=horizon if g is None else g,
                long_fit_only=int(f is not None and g is None and horizon-(k-1)*c['every']-f>=gap),
                terminal=int(h[-1,2]*100>=pct*n_test), lost=int(g is not None and h[-1,2]*100<pct*n_test),
                terminal_acc=h[-1,2]/n_test, peak_acc=h[:,2].max()/n_test)

def arm(c):
    return 'frozen' if c.get('features')=='frozen' else c['labels']

def key(c):
    return (arm(c),c['fraction'],c['decay'],c['width'])

def cp(n,N,alpha=.05):
    return (0. if not n else beta.ppf(alpha/2,n,N-n+1), 1. if n==N else beta.ppf(1-alpha/2,n+1,N-n))

def ci(xs,boots,alpha=.05):
    return np.quantile(np.asarray(xs)[boots].mean(axis=1),[alpha/2,1-alpha/2])

def tci(xs,alpha=.05):
    xs=np.asarray(xs); m=xs.mean(); radius=t.ppf(1-alpha/2,len(xs)-1)*xs.std(ddof=1)/len(xs)**.5
    return m-radius,m+radius

def dump_csv(path, rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def group(data):
    cells={}
    for r in data:
        cells.setdefault(key(r['config']),[]).append(r)
    for rs in cells.values():
        assert [r['config']['seed'] for r in rs]==list(SEEDS)
    return cells

def vector(rs,name,**kw):
    return np.array([metrics(r,**kw)[name] for r in rs])

def cells_summary(cells,boots):
    rows=[]
    for (a,f,d,w),rs in sorted(cells.items()):
        row=dict(arm=a,fraction=f,decay=d,width=w,n_seeds=len(rs),n_train=rs[0]['n_train'],n_holdout=rs[0]['n_test'],
                 params=rs[0]['n_params'],trainable=rs[0]['n_trainable'])
        for m in ('fit','generalized','delayed','terminal','no_fit','fit_only','both_short','g_without_fit','lost','long_fit_only'):
            n=int(vector(rs,m).sum()); row[m+'_n']=n
            row[m+'_lo'],row[m+'_hi']=cp(n,len(rs))
        assert row['delayed_n']+row['fit_only_n']+row['both_short_n']+row['no_fit_n']==len(rs)
        for m in ('capped_F','capped_G','terminal_acc','peak_acc'):
            x=vector(rs,m); row[m]=x.mean(); row[m+'_lo'],row[m+'_hi']=ci(x,boots)
        rows.append(row)
    return rows

def incidence_intervals(effects):
    intervals={}
    for f,x in effects.items():
        p_lo,p_hi=cp(int((x==1).sum()),len(x),.05/4)
        m_lo,m_hi=cp(int((x==-1).sum()),len(x),.05/4)
        intervals[f]=(p_lo-m_hi,p_hi-m_lo)
    low,high=intervals[.55],intervals[.8]
    intervals['interaction']=(high[0]-low[1],high[1]-low[0])
    return intervals


def contrast_summary(cells,boots,group_only=False):
    pairs=[]; results=[]
    N=len(SEEDS)
    def diff(a,f,d,m,**kw):
        return vector(cells[a,f,d,192],m,**kw)-vector(cells[a,f,d,16],m,**kw)
    def add(name,a,f,d,m,x,margin,alpha=.05,exact=(None,None),kw=None):
        bl,bh=ci(x,boots,alpha); tl,th=tci(x,alpha)
        win,loss=int((x>0).sum()),int((x<0).sum())
        results.append(dict(name=name,arm=a,fraction=f,decay=d,metric=m,n=N,estimate=x.mean(),boot_lo=bl,boot_hi=bh,t_lo=tl,t_hi=th,
                            boot_t_alpha=alpha,exact_sim_lo=exact[0],exact_sim_hi=exact[1],n_pos=win,n_neg=loss,
                            sign_p=binomtest(win,win+loss).pvalue if win+loss else 1.,margin=margin,
                            cutoff=(kw or {}).get('pct',98),persistence=(kw or {}).get('k',3),gap=(kw or {}).get('gap',100)))
        pairs.extend(dict(name=name,seed=s,effect=v) for s,v in zip(SEEDS,x))
    if not group_only:
        for a in ('rule','shuffle'):
            for f in FRACTIONS:
                add(f'fit_{a}_{f}',a,f,.8,'capped_F',diff(a,f,.8,'capped_F'),-20,.05/4)
    effects={f:diff('rule',f,.8,'generalized') for f in FRACTIONS}
    intervals=incidence_intervals(effects)
    for f,x in effects.items():
        add(f'G_{f}', 'rule',f,.8,'generalized',x,.2,exact=intervals[f])
    add('G_interaction','rule','.8 minus .55',.8,'generalized',effects[.8]-effects[.55],.2,exact=intervals['interaction'])
    if group_only:
        return results,pairs
    for f in FRACTIONS:
        for d in DECAYS:
            for m in ('capped_G','delayed','terminal_acc'):
                add(f'{m}_{f}_{d}','rule',f,d,m,diff('rule',f,d,m),None)
        for w in WIDTHS:
            x=vector(cells['rule',f,.8,w],'capped_G')-vector(cells['rule',f,.25,w],'capped_G')
            add(f'decay_capped_G_{f}_{w}',f'rule_w{w}',f,'.8 minus .25','capped_G',x,None)
    for label,kw in [('p95',{'pct':95}),('p99',{'pct':99}),('k1',{'k':1}),('k5',{'k':5}),('gap50',{'gap':50}),('gap200',{'gap':200})]:
        for f in FRACTIONS:
            for m in ('generalized','delayed'):
                add(f'{label}_{m}_{f}','rule',f,.8,m,diff('rule',f,.8,m,**kw),None,kw=kw)
        add(f'{label}_interaction','rule','.8 minus .55',.8,'generalized',diff('rule',.8,.8,'generalized',**kw)-diff('rule',.55,.8,'generalized',**kw),None,kw=kw)
    return results,pairs

def tex_tables(out, summaries, contrasts, gs, gc, pilot, smoke, data, grouped):
    byk={(r['arm'],r['fraction'],r['decay'],r['width']):r for r in summaries}
    src={r['name']:r for r in contrasts}
    def write(name,lines):
        (out/(name+'.tex')).write_text('\n'.join(lines)+'\n')
    def row(xs):
        return ' & '.join(map(str,xs))+r' \\'
    def intr(a,b):
        return f'[{a:.0f}, {b:.0f}]'
    def er(r,m):
        return f"{r[m+'_n']}/{r['n_seeds']}"
    write('table_cells',[row([f'{f:.2f}',f'{d:.2f}',w,er(r,'fit'),er(r,'generalized'),er(r,'delayed'),er(r,'terminal'),
                              f"{r['capped_G']:.0f} "+intr(r['capped_G_lo'],r['capped_G_hi'])])
                          for f in FRACTIONS for d in DECAYS for w in WIDTHS for r in [byk['rule',f,d,w]]])
    labels=[('G_0.55',r'Width at 55\%'),('G_0.8',r'Width at 80\%'),('G_interaction','Coverage interaction')]
    for name,byname in [('table_primary',src),('table_group_effects',{r['name']:r for r in gc})]:
        write(name,[row([l,f"{100*r['estimate']:+.0f}",intr(100*r['exact_sim_lo'],100*r['exact_sim_hi']),
                         intr(100*r['boot_lo'],100*r['boot_hi']),f"{r['n_pos']}/{r['n_neg']}"])
                    for i,l in labels for r in [byname[i]]])
    write('table_group_cells',[row([f"{r['fraction']:.2f}",r['width'],er(r,'fit'),er(r,'generalized'),er(r,'delayed'),er(r,'terminal')])
                              for r in gs])
    write('table_controls',[row([a.capitalize(),f'{f:.2f}',w,er(r,'fit'),
                                *(('--','--') if a=='shuffle' else (er(r,'generalized'),er(r,'delayed'))),
                                f"{r['capped_F']:.0f}",intr(r['capped_F_lo'],r['capped_F_hi'])])
                             for a in ('rule','shuffle','frozen') for f in FRACTIONS for w in (16,192) for r in [byk[a,f,.8,w]]])
    write('table_fit',[row([a.capitalize(),f'{f:.2f}',f"{r['estimate']:+.0f}",intr(r['boot_lo'],r['boot_hi']),
                            intr(r['t_lo'],r['t_hi']),f"{r['n_neg']}/{r['n']}"])
                        for a in ('rule','shuffle') for f in FRACTIONS for r in [src[f'fit_{a}_{f}']]])
    write('table_sens',[row([label,*[f"{100*r['estimate']:+.0f} "+intr(100*r['boot_lo'],100*r['boot_hi']) for r in
                           [src[f'{s}_generalized_0.55'],src[f'{s}_generalized_0.8'],src[f'{s}_interaction'],src[f'{s}_delayed_0.8']]]])
                        for s,label in [('p95',r'95\%'),('p99',r'99\%'),('k1','1 checkpoint'),('k5','5 checkpoints'),('gap50','50 updates'),('gap200','200 updates')]])
    def macro(name,text):
        return '\\newcommand{\\'+name+'}{'+str(text)+'}'
    low_terminal=src['terminal_acc_0.55_0.8']
    wide=[metrics(r) for r in data if key(r['config'])==('rule',.8,.8,192)]
    narrow=[metrics(r) for r in data if key(r['config'])==('rule',.8,.8,16)]
    faster_decay=src['decay_capped_G_0.8_192']
    write('results_macros',[
        macro('NumSeeds',len(SEEDS)),macro('NumEval',len(data)),macro('NumGroup',len(grouped)),macro('NumPilot',len(pilot)),macro('NumSmoke',len(smoke)),
        macro('HighEffect',f"{100*src['G_0.8']['estimate']:+.0f}"),macro('LowEffect',f"{100*src['G_0.55']['estimate']:+.0f}"),
        macro('IntEffect',f"{100*src['G_interaction']['estimate']:+.0f}"),
        macro('IntInterval',intr(100*src['G_interaction']['exact_sim_lo'],100*src['G_interaction']['exact_sim_hi'])),
        macro('HighInterval',intr(100*src['G_0.8']['exact_sim_lo'],100*src['G_0.8']['exact_sim_hi'])),
        macro('HighNarrowG',er(byk['rule',.8,.8,16],'generalized')),
        macro('HighWideG',er(byk['rule',.8,.8,192],'generalized')),
        macro('LateWideG',max(m['G'] for m in wide)),macro('LateWideLag',max(m['lag'] for m in wide)),
        macro('NarrowMinPostFit',min(H-20-m['F'] for m in narrow)),
        macro('LowTerminalEffect',f"{100*low_terminal['estimate']:.0f}"),
        macro('LowTerminalInterval',intr(100*low_terminal['boot_lo'],100*low_terminal['boot_hi'])),
        macro('DecayWideEffect',f"{abs(faster_decay['estimate']):.0f}"),
        macro('DecayWideInterval',intr(-faster_decay['boot_hi'],-faster_decay['boot_lo'])),
        macro('WideLost',byk['rule',.8,.8,192]['lost_n']),
        macro('GroupWideLost',next(r for r in gs if r['fraction']==.8 and r['width']==192)['lost_n']),
        macro('EvalCpuHours',f"{sum(r['cpu_s'] for r in data)/3600:.2f}"),
        macro('PilotCpuHours',f"{sum(r['cpu_s'] for r in pilot)/3600:.3f}"),
        macro('SmokeCpuSeconds',f"{sum(r['cpu_s'] for r in smoke):.2f}"),
        macro('GroupCpuHours',f"{sum(r['cpu_s'] for r in grouped)/3600:.2f}"),
        macro('MaxRSSMiB',f"{max(r['rss_kib'] for r in data+grouped)/1024:.0f}"),
    ])

def plots(out,cells,boots):
    plt.rcParams.update({'font.size':9,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})
    def drawfig(fig,name):
        fig.savefig(out/(name+'.pdf'),bbox_inches='tight',metadata={'CreationDate':None,'ModDate':None}); plt.close(fig)
    fig,axs=plt.subplots(2,2,figsize=(7.0,3.9),layout='constrained',sharex=True,sharey=True)
    for i,f in enumerate(FRACTIONS):
        for j,(idx,name) in enumerate([(1,'Train'),(2,'Holdout')]):
            ax=axs[i,j]
            for w,color in zip(WIDTHS,COLORS):
                rs=cells['rule',f,.8,w]; n=rs[0]['n_train' if idx==1 else 'n_test']; steps=rs[0]['h'][:,0]
                vals=np.stack([r['h'][:,idx]/n for r in rs]); m=vals.mean(axis=0)
                # Compute CI in small blocks to keep endpoint replay memory bounded.
                lo,hi=np.stack([ci(v,boots) for v in vals.T]).T
                ax.plot(steps,m,color=color,lw=1.45,label=str(w)); ax.fill_between(steps,lo,hi,color=color,alpha=.15,linewidth=0)
            ax.set_xscale('symlog',linthresh=10); ax.set_xticks([0,10,100,500,2500],labels=['0','10','100','500','2500']); ax.set_ylim(-.02,1.045)
            ax.axhline(.98,color='.4',lw=.6,ls=':'); ax.set_title(f'{name}  |  {f:.0%} train coverage')
            ax.set_yticks([0,.25,.5,.75,1])
            if i==1: ax.set_xlabel('Optimizer updates')
            if j==0: ax.set_ylabel('Mean accuracy')
    axs[0,0].legend(title='Width',loc='lower right',frameon=False,ncol=3,fontsize=8)
    drawfig(fig,'curves')
    fig,axs=plt.subplots(1,2,figsize=(7.0,2.2),layout='constrained',sharey=True)
    for f,ax in zip(FRACTIONS,axs):
        for j,w in enumerate(WIDTHS):
            for d,mark,shift in [(.25,'o',-.09),(.8,'s',.09)]:
                rs=cells['rule',f,d,w]; n=len(rs); y=int(vector(rs,'delayed').sum()); lo,hi=cp(y,n)
                ax.errorbar(j+shift,y/n,[[max(0,y/n-lo)],[max(0,hi-y/n)]],fmt=mark,color=COLORS[j],mfc='white' if d==.25 else COLORS[j],
                            ms=5,capsize=2,label=f'$\\lambda={d:g}$' if j==0 else None)
        ax.set_xticks(range(3),WIDTHS); ax.set_ylim(-.07,1.07); ax.set_xlabel('Width'); ax.set_title(f'{f:.0%} train coverage')
    axs[0].set_ylabel('Delayed event probability'); axs[0].legend(frameon=False,loc='upper left',labelcolor='.15')
    drawfig(fig,'delayed')

def wall_macros(out,logs,data,grouped):
    lines=[]
    for filename,name,rs in [('eval.log','EvalWall',data),('group.log','GroupWall',grouped)]:
        log=(logs/filename).read_text().splitlines()
        footer=re.fullmatch(r'wall_s=(\d+\.\d+) workers=(\d+) jobs=(\d+) failures=(\d+)',log[-1])
        assert footer and int(footer[3])==len(rs) and int(footer[4])==0
        assert len(log)==len(rs)+1 and all(l.startswith('trained\t') for l in log[:-1])
        lines.append(f'\\newcommand{{\\{name}}}{{{float(footer[1])/60:.2f}}}')
    (out/'wall.tex').write_text('\n'.join(lines)+'\n')


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--root',type=Path,default=Path('results'))
    p.add_argument('--out',type=Path,default=Path('paper/generated')); p.add_argument('--smoke',action='store_true')
    p.add_argument('--logs',type=Path,default=Path('logs'),help='original one-wave training logs; use --skip-wall for resumed runs')
    p.add_argument('--skip-wall',action='store_true')
    a=p.parse_args(); smoke=load(a.root,'smoke')+load(a.root,'group-smoke')
    assert first(np.array([0,10,20,30,40]),np.array([1,49,50,48,50]),50,98,2)==10
    assert first(np.array([0,10]),np.array([50,50]),50,98,3) is None
    assert cp(0,20)[1]>0 and cp(20,20)[0]<1
    if a.smoke:
        rows=[metrics(r) for r in smoke]; assert len(rows)==10 and all(r['capped_G']<=30 for r in rows)
        print('Smoke: verified ten traces and the endpoint reducer.'); return
    data=load(a.root,'eval'); pilot=load(a.root,'pilot'); cells=group(data)
    grouped=load(a.root,'group'); group_cells=group(grouped)
    boots=np.random.default_rng(BOOT_SEED).integers(0,len(SEEDS),(N_BOOT,len(SEEDS)))
    a.out.mkdir(parents=True,exist_ok=True)
    estimates=cells_summary(cells,boots); contrasts,pairs=contrast_summary(cells,boots)
    dump_csv(a.out/'cells.csv',estimates); dump_csv(a.out/'contrasts.csv',contrasts); dump_csv(a.out/'paired.csv',pairs)
    gs=cells_summary(group_cells,boots); gc,gp=contrast_summary(group_cells,boots,group_only=True)
    for prefix,rs in [('',data),('group_',grouped)]:
        dump_csv(a.out/(prefix+'events.csv'),[{**r['config'],'features':r['config'].get('features','trained'),
                                    'n_train':r['n_train'],'n_holdout':r['n_test'],**metrics(r)} for r in rs])
    for name,rs in [('cells',gs),('contrasts',gc),('paired',gp)]:
        dump_csv(a.out/('group_'+name+'.csv'),rs)
    tex_tables(a.out,estimates,contrasts,gs,gc,pilot,smoke,data,grouped); plots(a.out,cells,boots)
    if not a.skip_wall:
        wall_macros(a.out,a.logs,data,grouped)
    print(f'Verified {len(data)} ordered, {len(grouped)} grouped, {len(pilot)} pilot, {len(smoke)} smoke records, '
          f'{len(estimates)+len(gs)} cells and {len(contrasts)+len(gc)} contrasts.')

if __name__=='__main__':
    main()
