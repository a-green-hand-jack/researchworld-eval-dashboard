"""Rebuild every paper table, figure, and empirical macro from recorded backtests."""
from functools import lru_cache
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'outputs'
GEN = ROOT/'paper'/'generated'
GEN.mkdir(parents=True,exist_ok=True)
B=2000
BOOT_SEED=57138
DATASETS={'mteb':'MTEB English','helm':'HELM Lite','oll':'Open LLM v2'}
REGIMES=[('mteb','group'),('helm','group'),('oll','group'),('oll','future')]
LABELS={('mteb','group'):'MTEB / publisher',('helm','group'):'HELM / provider',
        ('oll','group'):'Open LLM / architecture',('oll','future'):'Open LLM / later submissions'}
FOCUS={('mteb','group'):8,('helm','group'):2,('oll','group'):2,('oll','future'):2}


@lru_cache(None)
def weights(n):
    rng=np.random.default_rng(BOOT_SEED)
    return rng.multinomial(n,np.full(n,1/n),size=B).astype(float)


def byrow(p):
    a=p.groupby(['model','cluster'],sort=True,as_index=True)[['sq','absolute','count','rawsq','variance','visible','fourth']].mean()
    keep=a['count']>0
    a['mse']=a['sq']/a['count']
    a['mae']=a['absolute']/a['count']
    a['rawmse']=a['rawsq']/a['count']
    a['prior']=a['variance']/a['count']
    return a, keep


def boot(a):
    b=a.groupby(level='cluster',sort=True).agg(['sum','size'])
    w = weights(len(b))
    return 100*np.sqrt((w@b['sum'].to_numpy())/(w@b['size'].to_numpy()))


def pair(pa,pb):
    a,_=byrow(pa); b,_=byrow(pb)
    z=a[['mse']].join(b[['mse']],lsuffix='_a',rsuffix='_b').dropna()
    d=100*(np.sqrt(z.mse_a.mean())-np.sqrt(z.mse_b.mean()))
    lo,hi=np.quantile(boot(z.mse_a)-boot(z.mse_b),[.025,.975])
    return (d,lo,hi,len(z))


def aggregate(p):
    a,keep=byrow(p)
    a=a[keep]
    v=a.mse
    ci=np.quantile(boot(v),[.025,.975])
    return dict(rmse=100*np.sqrt(v.mean()),lo=ci[0],hi=ci[1],mae=100*a.mae.mean(),p90=100*a.mae.quantile(.9),
                raw_rmse=100*np.sqrt(a.rawmse.mean()),forecast=100*np.sqrt(a.prior.mean()),
                gmacro_rmse=100*np.sqrt(a.mse.groupby(level='cluster').mean().mean()),
                n_groups=a.index.get_level_values('cluster').nunique(), n_models=len(a),
                all_models=len(keep), targets=a['count'].mean(),visible=a.visible.mean())


def tex_table(file, rows):
    (GEN/f'{file}.tex').write_text('\n'.join(rows)+'\n')


def line(*args):
    return ' & '.join(str(a) for a in args) + r' \\'


def fmt(v, digits=2):
    return f'{v:.{digits}f}' if abs(v)>=0.5*10**(-digits) else f'{0:.{digits}f}'


def numci(v,lo,hi,digits=2):
    return f'{fmt(v,digits)} [{fmt(lo,digits)}, {fmt(hi,digits)}]'


def diffstr(p,digits=2):
    return numci(*p[:3],digits=digits)


def main():
    read=pd.read_csv(OUT/'losses.csv.gz',keep_default_na=False)
    # Numeric NaN is only written for KNN's unavailable analytic risk; IDs are preserved verbatim.
    read['variance']=pd.to_numeric(read.variance,errors='coerce')
    complete=read[(read.dataset=='mteb') & (read.split=='group') & read.complete & (read.history=='Native')].copy()
    complete['split']='complete'
    p=pd.concat([read,complete],ignore_index=True)
    keys=['dataset','split','history','design','method','k']
    g=p.groupby(keys,sort=True,observed=True)
    summaries={key:aggregate(sub) for key,sub in g}
    s=pd.DataFrame.from_dict(summaries,orient='index').rename_axis(keys).reset_index()
    s.to_csv(OUT/'summary.csv',index=False)
    folds=pd.read_csv(OUT/'folds.csv')
    ex=pd.read_csv(OUT/'exact.csv')
    lookup=lambda d,sp,des,m,k,h='Native':summaries[d,sp,h,des,m,k]
    paired=lambda d,sp,des,m1,k,m2,h1='Native',h2='Native':pair(g.get_group((d,sp,h1,des,m1,k)),g.get_group((d,sp,h2,des,m2,k)))
    macros={}
    def put(key,val,form=None):
        macros[key]=format(val, form) if form else str(val)
    def putdiff(key, contrast):
        put(key,diffstr(contrast).replace('-',r'\ensuremath{-}'))

    tab=[]
    for d in DATASETS:
        j=json.loads((ROOT/'data'/f'{d}_summary.json').read_text())
        tab.append(line(DATASETS[d],f"{j['rows']:,}",j['tasks'],f"{100*j['density']:.1f}\\%",j['complete'],j['groups']))
        put(d.title()+'Rows',f"{j['rows']:,}")
        put(d.title()+'Tasks',j['tasks'])
        put(d.title()+'Density',100*j['density'],'.1f')
        put(d.title()+'Complete',j['complete'])
    tex_table('data_rows',tab)

    rowlist=[]; audit=[]; risks=[]; budgets=[]; pairs=[]
    for d,sp in REGIMES:
        key=d.title()+sp.title()
        lab=LABELS[d,sp]
        k=FOCUS[d,sp]
        for des in ['deployment','audit']:
            for k0 in s.query('dataset==@d and split==@sp and design==@des and history=="Native" and method=="Trace"').k:
                for m in ['Random','Variance','Transfer','NoInfo','Rank1','MeanFill','KNN']:
                    di=paired(d,sp,des,'Trace',k0,m)
                    pairs.append([d,sp,des,k0,'Trace',m,*di])
        r=lambda m,k0=k,design='deployment':lookup(d,sp,design,m,k0)
        rm=lambda m,k0=k,design='deployment':fmt(r(m,k0,design)['rmse'])
        out=r('Trace')
        rowlist.append(line(lab,k,rm('Trace',0),rm('NoInfo'),rm('Random'),rm('Variance'),rm('Trace'),rm('Rank1'),rm('KNN')))
        audit.append(line(lab,k,rm('NoInfo',k,'audit'),rm('Random',k,'audit'),rm('Variance',k,'audit'),
                          rm('Trace',k,'audit'),rm('Rank1',k,'audit'),diffstr(paired(d,sp,'audit','Trace',k,'Random'))))
        risks.append(line(lab,k,fmt(out['forecast']),fmt(out['raw_rmse']),fmt(out['mae']),fmt(out['p90']),
                          fmt(out['visible']),out['n_models']))
        mteb_labels={'group':'publisher','iid':'random row','complete':'complete rows'}
        put(key+'Base',r('Trace',0)['rmse'],'.2f')
        put(key+'Native',out['rmse'],'.2f')
        putdiff(key+'AuditDiff',paired(d,sp,'audit','Trace',k,'Random'))
        putdiff(key+'DeployDiff',paired(d,sp,'deployment','Trace',k,'Random'))
        put(key+'Forecast',out['forecast'],'.2f')
        put(key+'Raw',out['raw_rmse'],'.2f')
        put(key+'Pninety',out['p90'],'.2f')
        put(key+'Target',out['targets'],'.1f')
        q=s.query('dataset==@d and split==@sp and history=="Native" and design=="deployment" and method=="Trace" and k>0').sort_values('k')
        first=lambda cut,c: str(q.loc[q[c]<=cut,'k'].iloc[0]) if (q[c]<=cut).any() else r'--'
        last=q.iloc[-1]
        budgets.append(line(lab,int(last.k),numci(last.rmse,last.lo,last.hi),fmt(last.p90),first(5,'rmse'),first(5,'hi'),first(5,'p90')))
        put(key+'MinK',first(5,'rmse'))
        put(key+'MinUpperK',first(5,'hi'))
        put(key+'LastK',int(last.k))
        put(key+'LastRMSE',last.rmse,'.2f')
        put(key+'LastTail',last.p90,'.2f')
        put(key+'LastVisible',last.visible,'.2f')
        audit_curve=s.query('dataset==@d and split==@sp and history=="Native" and design=="audit" and method=="Trace" and k>0')
        put(key+'AuditBest',audit_curve.rmse.min(),'.2f')
    putdiff('MtebVarianceDelta',paired('mteb','group','deployment','Trace',8,'Variance'))
    putdiff('MtebMeanFillDelta',paired('mteb','group','deployment','Trace',8,'MeanFill'))
    putdiff('FutureKnnDeployDelta',paired('oll','future','deployment','Trace',2,'KNN'))
    putdiff('FutureKnnAuditDelta',paired('oll','future','audit','Trace',2,'KNN'))
    put('MtebEarlyVisible',lookup('mteb','group','deployment','Trace',8)['visible'],'.2f')
    put('MtebCompleteFocusUpper',lookup('mteb','complete','deployment','Trace',8)['hi'],'.2f')
    put('MtebMnarLast',lookup('mteb','group','deployment','Trace',32,'MNAR')['rmse'],'.2f')
    put('OllGroupKthree',lookup('oll','group','deployment','Trace',3)['rmse'],'.2f')
    put('OllFutureKthree',lookup('oll','future','deployment','Trace',3)['rmse'],'.2f')
    first_probes=pd.read_csv(OUT/'panels.csv',keep_default_na=False).query('design=="deployment" and method=="Trace"')
    compare=first_probes.query('dataset=="oll" and split in ["future","group"] and k==3').probes.unique()
    if len(compare) != 1:
        raise ValueError('Reported shared three-probe Open LLM panel changed')
    put('OllPanel',', '.join(compare[0].split(';')))
    for stem,rows in [('deployment_rows',rowlist),('audit_rows',audit),('risk_rows',risks),('budget_rows',budgets)]:
        tex_table(stem,rows)
    pd.DataFrame(pairs,columns=['dataset','split','design','k','method','baseline','delta','lo','hi','paired_models']).to_csv(OUT/'contrasts.csv',index=False)

    sensitivity=[]
    for d,sp,kind in [('mteb','iid','Random row'),('mteb','complete','Complete test rows'),('helm','iid','Random row'),('oll','iid','Random row')]:
        k=8 if d=='mteb' else 2
        out=lookup(d,sp,'deployment','Trace',k)
        auditrow=lookup(d,sp,'audit','Trace',k)
        main=lookup(d,'group','deployment','Trace',k)
        sensitivity.append(line(DATASETS[d],kind,out['n_models'],k,fmt(main['rmse']),fmt(out['rmse']),fmt(auditrow['rmse']),fmt(out['visible'])))
        put(d.title()+sp.title()+'Focus',out['rmse'],'.2f')
    tex_table('sensitivity_rows',sensitivity)

    hist=[]
    for h in ['Native','MCAR','MNAR']:
        f=folds.query('dataset=="mteb" and split=="group" and history==@h')
        nums=[lookup('mteb','group','deployment','Trace',k,h) for k in [0,4,8,16,32]]
        di='--' if h=='Native' else diffstr(paired('mteb','group','deployment','Trace',8,'Trace',h,'Native'))
        hist.append(line(h,f'{100*f.train_density.mean():.1f}\\%',*[fmt(q['rmse']) for q in nums],di))
        put(h.title()+'Density',100*f.train_density.mean(),'.1f')
        if h!='Native':
            put(h.title()+'Stress',diffstr(paired('mteb','group','deployment','Trace',8,'Trace',h,'Native')).replace('-',r'\ensuremath{-}'))
    tex_table('stress_rows',hist)

    fit=[]
    for d,sp in REGIMES:
        f=folds.query('dataset==@d and split==@sp and history=="Native"')
        fit.append(line(LABELS[d,sp],int(f.train.min()),int(f.train.max()),int(f.test.min()),int(f.test.max()),
                        f'{f["corr"].median():.2f}',int(f.EM_steps.max()),int((~f.converged).sum())))
        put(d.title()+sp.title()+'Test',int(f.test.sum()))
        put(d.title()+sp.title()+'Train',int(f.train.iloc[0]))
    tex_table('fit_rows',fit)
    put('UnconvergedNative',int((~folds.loc[folds.history=='Native','converged']).sum()))
    put('UnconvergedStress',int((~folds.loc[folds.history!='Native','converged']).sum()))
    put('StressFits',int((folds.history!='Native').sum()))

    exact=[]
    for d,sp in REGIMES[1:]:
        e=ex.query('dataset==@d and split==@sp')
        k=FOCUS[d,sp]
        di=paired(d,sp,'deployment','Trace',k,'Exact')
        exact.append(line(LABELS[d,sp],len(e),int(e.same.sum()),f'{100*e.relative_gap.max():.2f}\\%',k,diffstr(di)))
    tex_table('exact_rows',exact)

    # Subgroup risk estimates: all top architecture groups and rows in matched random split.
    subgroup=[]
    d,sp,des,k='oll','group','deployment',2
    base,_=byrow(g.get_group((d,sp,'Native',des,'Trace',k)))
    iid,_=byrow(g.get_group((d,'iid','Native',des,'Trace',k)))
    for group,n in base.groupby(level='cluster').size().nlargest(6).items():
        rx=lambda a: 100*np.sqrt(a.xs(group,level='cluster').mse.mean())
        subgroup.append(line(group,n,fmt(rx(base)),fmt(rx(iid))))
    tex_table('arch_rows',subgroup)
    if (OUT/'cap_losses.csv').exists():
        cp=pd.read_csv(OUT/'cap_losses.csv',keep_default_na=False)
        fcp=pd.read_csv(OUT/'cap_fits.csv')
        cr=[]; changes=[]
        for h in ['Native','MCAR','MNAR']:
            for k in [8,32]:
                old=cp.query('history==@h and cap==80 and k==@k')
                long=cp.query('history==@h and cap==500 and k==@k')
                a,b=aggregate(old),aggregate(long)
                ss=fcp.query('history==@h and cap==500 and k==@k')
                diff=pair(long,old)
                changes.append(abs(diff[0]))
                cr.append(line(h,k,fmt(a['rmse'],3),fmt(b['rmse'],3),diffstr(diff,3),
                               f'{ss.overlap.mean():.1f}',int(ss.converged.sum())))
        put('CapMaxDelta',max(changes),'.3f')
        tex_table('cap_rows',cr)

    th=json.loads((OUT/'theory.json').read_text())
    put('SimDraws',f"{th['draws']:,}")
    put('SimRel',100*th['max_mc_rel'],'.2f')
    put('SimZ',th['max_mc_z'],'.2f')
    (GEN/'numbers.tex').write_text('\n'.join('\\newcommand{\\'+key+'}{'+val+'}' for key,val in macros.items())+'\n')
    (OUT/'paper_numbers.json').write_text(json.dumps(macros,indent=2)+'\n')
    for design in ['deployment','audit']:
        make_figure(s,design)


def make_figure(summary,design):
    plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,
                         'axes.labelsize':9,'axes.titlesize':10,'legend.fontsize':8})
    styles={'Trace':('#006f77','o','-'),'Random':('#ce6f17','s','--'),
            'Variance':('#5e5188','^','-.'),'NoInfo':('#737373','x',':')}
    fig, axarr = plt.subplots(2,2,figsize=(7.0,4.45),layout='constrained')
    for i,((d,sp),ax) in enumerate(zip(REGIMES,axarr.flat)):
        p=summary.query('dataset==@d and split==@sp and design==@design and history=="Native"')
        for method,(color,m,ls) in styles.items():
            q=p[p.method==method].sort_values('k'); a=q.k.to_numpy(); b=q.rmse.to_numpy()
            if method=='Trace':
                ax.fill_between(a,q.lo,q.hi,color=color,alpha=.15,lw=0)
            ax.plot(a,b,label=method,color=color,marker=m,ms=3.2,ls=ls,lw=1.15)
        ax.axhline(5,color='black',alpha=.4,lw=.7,ls=(0,(3,4)))
        ax.set_title(f'({chr(97+i)}) {LABELS[d,sp]}',loc='left')
        ticks=sorted(p.k.unique())
        ax.set_xticks([0,4,8,16,24,32] if d=='mteb' else ticks)
        ax.set_ylim(bottom=0)
        ax.set_xlabel('Attempted benchmarks $k$')
        if i%2==0: ax.set_ylabel('RMSE (score points)')
        ax.grid(axis='y',alpha=.2,lw=.5)
    handles,labels=axarr.flat[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='outside upper center',ncols=4,frameon=False)
    filename='budget_curves' if design=='deployment' else 'audit_curves'
    fig.savefig(GEN/f'{filename}.pdf',metadata={'CreationDate':None,'ModDate':None})
    plt.close(fig)

if __name__=='__main__':
    main()
