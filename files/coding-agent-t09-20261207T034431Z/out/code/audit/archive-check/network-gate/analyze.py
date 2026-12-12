#!/usr/bin/env python3
"""Validate keyed trial ledger, then reduce repeated experiments and render exhibits."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from collections import Counter

import numpy as np
from scipy.stats import t

ROOT = Path(__file__).resolve().parent
P = json.loads((ROOT / 'plan.json').read_text())
MODELS = ('Linear','Cubic','Spline','TwoHop')
NAMES = dict(Hajek80=r'H\'ajek-80',Hajek100=r'H\'ajek-100',HT100='HT-100',None_='No spillover')
COLORS = {'DM':'#555555','Linear':'#0072B2','Cubic':'#D55E00','Spline':'#009E73','TwoHop':'#CC79A7',
          'Hajek80':'#9A6700','Hajek100':'#487C91','HT100':'#000000'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(source):
    receipt = json.loads((source/'receipt.json').read_text())
    if sha(ROOT/'plan.json') != receipt['plan'] or sha(ROOT/'simulate.py') != receipt['source']:
        raise ValueError('Stale plan/source digest')
    n = P['repeats'][receipt['phase']]
    exp = {(d,g,m,r) for d in P['designs'] for g in P['dgps'] for m in P['methods'] for r in range(n)}
    expected_graphs = [g[0] for g in P['graphs']]
    if [m['graph'] for m in receipt['graphs']] != expected_graphs:
        raise ValueError('Graph roster mismatch')
    result={}
    for meta in receipt['graphs']:
        name=meta['graph']; f=source/f'{name}.csv'
        if sha(f)!=meta['sha256']:
            raise ValueError(f'Digest mismatch {name}')
        keys=set()
        for row in csv.DictReader(f.open()):
            d,g,m,r = row['design'],row['dgp'],row['method'],int(row['rep'])
            assert row['graph']==name and (d,g,m,r) not in keys and (d,g,m,r) in exp
            keys.add((d,g,m,r))
            vals = result.setdefault((name,d,g,m),np.zeros((n,15)))
            fields='estimate truth noiseless noise_i noise_c residual rank upper low80 high80 low100 high100 treated exposure_sd'.split()
            vals[r,:14]=[float(row[k]) if row[k] else 0 for k in fields]
            assert np.isfinite(vals[r]).all()
            assert row['status'] in {'ok','rank_truncated','dm_fallback','empty_own'}
            vals[r,-1]=row['status']!='ok'
        assert keys==exp and len(keys)==meta['rows']
        for d in P['designs']:
            base = result[name,d,'None','DM'][:,7:14]
            assert np.all(base[:,:6]>=0) and np.all(base[:,:6]<=meta['nodes'])
            for g in P['dgps']:
                tr = result[name,d,g,'DM'][:,1]
                assert np.all(tr==tr[0])
                for m in P['methods']:
                    a = result[name,d,g,m]
                    assert np.array_equal(a[:,7:14],base) and np.array_equal(a[:,1],tr)
                    assert (a[:,3:5]>=0).all()
                    if m in MODELS:
                        assert (a[:,6]>=1).all()
    return receipt,result


def mean_ci(x, alpha=.05):
    avg=float(np.mean(x)); hw=float(t.ppf(1-alpha/2, len(x)-1)*x.std(ddof=1)/np.sqrt(len(x)))
    return avg,avg-hw,avg+hw


def rmse_ci(x):
    # Monte Carlo t-interval for mean squared error, then monotone transform.
    return tuple(np.sqrt(np.maximum(0,mean_ci(x))))


def reductions(data):
    stats={}
    for key,a in data.items():
        e=a[:,0]-a[:,1]; b=a[:,2]-a[:,1]; v=a[:,3:5].sum(axis=1)
        stats[key]=dict(n=len(e), truth=a[0,1], bias=mean_ci(e), mae=mean_ci(np.abs(e)),
                        rmse=rmse_ci(e*e), ideal=rmse_ci(b*b+v), proj=rmse_ci(b*b),
                        indiv=rmse_ci(a[:,3]), grouped=rmse_ci(a[:,4]), noise=rmse_ci(v),
                        fit=rmse_ci(a[:,5]**2), fallback=int(a[:,-1].sum()),
                        zero_upper=int((a[:,7]==0).sum()), both80=int(((a[:,8]>0)&(a[:,9]>0)).sum()),
                        both100=int(((a[:,10]>0)&(a[:,11]>0)).sum()),
                        min80_mean=float(np.minimum(a[:,8],a[:,9]).mean()),
                        min100_mean=float(np.minimum(a[:,10],a[:,11]).mean()),
                        sd_exposure=mean_ci(a[:,13]), q95abs=float(np.quantile(abs(e),.95)),
                        maxabs=float(np.max(abs(e))))
    primary={}
    for ident, graph, dgp, da, ma, db, mb in P['primary']:
        a=data[graph,da,dgp,ma]; b=data[graph,db,dgp,mb]
        v=np.abs(a[:,0]-a[:,1])-np.abs(b[:,0]-b[:,1])
        primary[ident]=dict(interval=mean_ci(v,P['primary_alpha']/len(P['primary'])),
                            sd=float(v.std(ddof=1)), n=len(v),
                            a=stats[graph,da,dgp,ma]['mae'][0], b=stats[graph,db,dgp,mb]['mae'][0])
    return stats,primary


def emit_csv(file,rows):
    rows=list(rows)
    with file.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)


def summary_rows(stats):
    for key,data in stats.items():
        row=dict(zip(('graph','design','dgp','method'),key))
        for k,v in data.items():
            if isinstance(v,tuple):
                row.update(zip((k,k+'_lo',k+'_hi'),v))
            else:
                row[k]=v
        yield row


def signnum(x, prec=2):
    return f'{x:.{prec}f}'


def table(path, cols, lines):
    lines=lines[:1]+['\\midrule\n'+lines[1].removeprefix('\\midrule\n')]+lines[2:]
    path.write_text('\\begin{tabular}{'+cols+'}\n\\toprule\n'+ '\\\\\n'.join(lines)+'\\\\\n\\bottomrule\n\\end{tabular}\n')


def assets(out, receipt, stats, primary):
    import matplotlib as mpl
    mpl.use('Agg')
    from matplotlib import pyplot as plt
    mpl.rcParams.update({'font.size':9.7,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,
                         'axes.labelsize':10,'axes.titlesize':10})
    pt=[]
    graph_names=[g[0] for g in P['graphs']]
    for j,graph in enumerate(graph_names):
        for d in P['designs']:
            for m in ('DM','Linear','Cubic','Spline','Hajek80'):
                stat=stats[graph,d,'Cubic',m]
                est,lo,hi=stat['mae']
                pt.append(dict(panel=d,series=m,point=graph,x=j,y=est,lower=lo,upper=hi,n=stat['n']))
    fig,axs=plt.subplots(1,2,figsize=(7.1,3.35),sharey=True,layout='constrained')
    markers=['P','o','s','^','D']; offsets=np.linspace(-.28,.28,len(markers))
    for j,(d,ax) in enumerate(zip(P['designs'],axs)):
        for i,m in enumerate(('DM','Linear','Cubic','Spline','Hajek80')):
            p=[v for v in pt if v['panel']==d and v['series']==m]
            x=np.array([v['x'] for v in p])+offsets[i]; y=np.array([v['y'] for v in p]);
            lo=np.array([v['lower'] for v in p]); hi=np.array([v['upper'] for v in p]);
            ax.errorbar(x,y,[y-lo,hi-y],fmt=markers[i],lw=1.15,capsize=2,ms=4.4,
                        label='Hájek-80' if m=='Hajek80' else m,color=COLORS[m])
        ax.set_title(d+' randomization'); ax.set_xticks(range(len(graph_names)),graph_names,rotation=54,ha='right')
        ax.set_yscale('log'); ax.grid(axis='y',which='both',alpha=.20)
    axs[0].set_ylabel('GATE mean absolute error (log scale)')
    fig.legend(*axs[0].get_legend_handles_labels(),loc='outside lower center',ncol=5,frameon=False)
    fig.savefig(out/'cubic.pdf',metadata={'CreationDate':None});
    axes_cubic={d:list(ax.get_ylim()) for d,ax in zip(P['designs'],axs)}
    plt.close(fig)
    emit_csv(out/'cubic_points.csv',pt)
    # Bias/noise ledger used for a decomposition chart; horizontal scale in outcome units.
    q=[]
    models=('Linear','Cubic','Spline','TwoHop')
    probes=[('S48-80','Cubic'),('Stanford3','Threshold'),('Stanford3','TwoHop')]
    fig,axs=plt.subplots(1,3,figsize=(7.1,3.25),sharey=True,layout='constrained')
    for a,(ax,(graph,g)) in enumerate(zip(axs,probes)):
        for j,d in enumerate(P['designs']):
            for k,m in enumerate(models):
                stat=stats[graph,d,g,m]; yy=8.5-j*5-k
                q.append(dict(graph=graph,dgp=g,design=d,method=m,y=yy,n=stat['n'],
                              **{h:stat[h][0] for h in ('proj','indiv','grouped','ideal')}))
                plot=q[-1]
                ax.plot([0,plot['ideal']],[yy,yy],color='#aaaaaa',lw=.8,zorder=0)
                for h,color,mk in [('proj','#D55E00','s'),('indiv','#0072B2','o'),('grouped','#009E73','^'),('ideal','#181818','|')]:
                    label={'proj':'Projection','indiv':'Unit noise','grouped':'Group noise','ideal':'Total'}[h]
                    ax.plot(plot[h],yy,marker=mk,ls='',c=color,ms=4.8 if h!='ideal' else 9,
                            label=label if (j,k)==(0,0) else None)
        ax.set_title(f'{graph}\n{g} spillover'); ax.set_xlabel('Root contribution'); ax.set_xscale('symlog',linthresh=.03)
        ax.set_xticks([0,.1,1,10],['0','.1','1','10']); ax.grid(axis='x',alpha=.25)
        ax.axhline(5,color='#bbbbbb',lw=.7)
        ax.set_yticks([8.5-j*5-k for j in range(2) for k in range(4)],
                      [['I: ','C: '][j]+m for j in range(2) for m in models]); ax.tick_params(axis='y',length=0)
    fig.legend(*axs[0].get_legend_handles_labels(),loc='outside lower center',ncol=4,frameon=False)
    fig.savefig(out/'decomposition.pdf',metadata={'CreationDate':None});
    axes_decomp={g+'-'+f:list(ax.get_xlim()) for (g,f),ax in zip(probes,axs)}
    plt.close(fig)
    (out/'axis_limits.json').write_text(json.dumps(dict(cubic=axes_cubic,decomposition=axes_decomp),indent=2)+'\n')
    emit_csv(out/'decomposition_points.csv',q)
    # Outcome-noise sensitivity on an unchanged paired assignment grid (exploratory).
    sens=[]
    for graph in graph_names:
        si,sc=[stats[graph,d,'Affine','Linear'] for d in P['designs']]
        du=sc['indiv'][0]**2-si['indiv'][0]**2
        dg=(sc['grouped'][0]**2-si['grouped'][0]**2)/P['omega']**2
        sens.append(dict(graph=graph,unitI=si['indiv'][0],unitC=sc['indiv'][0],delta_unit_mse=du,
                         delta_group_coef=dg,omega_cross=np.sqrt(-du/dg) if du*dg<0 else ''))
    emit_csv(out/'noise_sensitivity.csv',sens)
    stan=sens[-1]
    primary_names={"cubic_i":"Cubic $-$ Linear, S48-80 (I)","cubic_c":"Cubic $-$ Linear, S48-80 (C)",
                   "threshold_design":"C $-$ I, Stanford3 threshold (Linear)","radius":"TwoHop $-$ Linear, Stanford3 two-hop (C)"}
    rows=['First $-$ second & First & Second & Difference & Simultaneous CI']
    for key,s in primary.items():
        e,l,h=s['interval']; rows.append(f"{primary_names[key]} & {s['a']:.3f} & {s['b']:.3f} & {e:+.3f} & $[{l:.3f}, {h:.3f}]$")
    table(out/'primary.tex','lrrrr',rows)
    tab=['Graph & $n$ & Mean $d$ & $d_{.95}$ & Groups & Within & $P_0$(I) & $P_0$(C) & Near (I/C)']
    for g in receipt['graphs']:
        name=g['graph']; i,c=[stats[name,d,'Threshold','Linear'] for d in P['designs']]; n=i['n']
        tab.append(f"{name} & {g['nodes']:,} & {g['degree']:.1f} & {g['degree_p95']:.0f} & {g['clusters']} & {g['within']:.2f} & "
                   f"{100*i['zero_upper']/n:.1f} & {100*c['zero_upper']/n:.1f} & {100*i['both80']/n:.1f} / {100*c['both80']/n:.1f}")
    table(out/'support.tex','lrrrrrrrr',tab)
    def cell(x):
        if abs(x)>=100: return f'${x:.1e}$'.replace('e+0',r'\,10^').replace('e+',r'\,10^') if x<1e10 else f'${x:.1e}$'
        return f'{x:.2f}'
    for metr in ('mae','rmse'):
        tab=['Design / DGP & DM & Linear & Cubic & Spline & TwoHop & H-80 & H-100 & HT-100']
        for d in P['designs']:
            for j,g in enumerate(P['dgps']):
                label = ('\\midrule\n' if j==0 else '')+ d[0] + ' / '+('No spillover' if g=='None' else g)
                tab.append(label+' & '+' & '.join(cell(stats['Stanford3',d,g,m][metr][0]) for m in P['methods']))
        table(out/f'stanford_{metr}.tex','lrrrrrrrr',tab)
    # Keyed tokens for numerical statements in the manuscript.
    vals={}
    for ident,v in primary.items():
        for suffix,num in zip(('Est','Lo','Hi'),v['interval']): vals[ident.replace('_','').title()+suffix]=num
    spec={
        'IndAffI':('S48-80','Individual','Affine','Linear','ideal'), 'IndAffC':('S48-80','Cluster','Affine','Linear','ideal'),
        'StanAffI':('Stanford3','Individual','Affine','Linear','ideal'), 'StanAffC':('Stanford3','Cluster','Affine','Linear','ideal'),
        'ProjLinI':('S48-80','Individual','Cubic','Linear','proj'), 'ProjLinC':('S48-80','Cluster','Cubic','Linear','proj'),
        'NoiseCubI':('S48-80','Individual','Cubic','Cubic','noise'), 'NoiseCubC':('S48-80','Cluster','Cubic','Cubic','noise'),
        'NoiseLargeI':('S48-80-L','Individual','Cubic','Cubic','noise'),
        'StanThresHI':('Stanford3','Individual','Threshold','Hajek80','mae'),
        'StanThresHC':('Stanford3','Cluster','Threshold','Hajek80','mae'),
        'StanThresSC':('Stanford3','Cluster','Threshold','Spline','mae'),
        'StanThresLC':('Stanford3','Cluster','Threshold','Linear','mae'),
        'StanThresLI':('Stanford3','Individual','Threshold','Linear','mae'),
        'FitRms':('S48-80','Individual','Cubic','Linear','fit'),
        'OmittedI':('Stanford3','Individual','TwoHop','Linear','proj'),
        'OmittedC':('Stanford3','Cluster','TwoHop','Linear','proj'),
        'StanHAC':('Stanford3','Cluster','Affine','Hajek100','mae'),
        'StanHtAff':('Stanford3','Cluster','Affine','HT100','mae'),
        'StanSgI':('Stanford3','Individual','Affine','Linear','grouped'),
        'StanSgC':('Stanford3','Cluster','Affine','Linear','grouped'),
        'GateHetero':('Stanford3','Individual','Hetero','Linear','truth'),
    }
    for ident,(*key,v) in spec.items():
        t0=stats[tuple(key)][v]; vals[ident]=t0[0] if isinstance(t0,tuple) else t0
    sm={m['graph']:m for m in receipt['graphs']}
    vf={'NoUpperS':100*stats['S48-80','Individual','Threshold','Linear']['zero_upper']/P['repeats']['main'],
        'BoundS':.75*np.sqrt(sm['S48-80']['union_lower_individual']),
        'NearStanC':100*stats['Stanford3','Cluster','Threshold','Linear']['both80']/P['repeats']['main'],
        'FullStanC':100*stats['Stanford3','Cluster','Threshold','Linear']['both100']/P['repeats']['main'],
        'StanUnitI':stan['unitI'],'StanUnitC':stan['unitC'],'StanOmegaCross':stan['omega_cross'],
        'FitFails':sum(s['fallback'] for (*_,m),s in stats.items() if m in MODELS),
        'Trials':sum(s['n'] for s in stats.values()),'Reps':P['repeats']['main'],
        'TotalSeconds':sum(m['seconds'] for m in receipt['graphs']),
        'CpuSeconds':sum(m['cpu_seconds'] for m in receipt['graphs']),
        'PeakMiB':max(m['peak_mib'] for m in receipt['graphs'])}
    vals.update(vf)
    with (out/'values.tex').open('w') as f:
        for k,v in vals.items():
            fmt=f'{v:,}' if isinstance(v,int) else f'{v:.3f}'
            f.write(r'\newcommand{\val'+k+'}{'+fmt+'}\n')
    (out/'values.json').write_text(json.dumps({**{k:float(v) for k,v in vals.items()}},indent=2)+'\n')


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--assets',action='store_true'); args=p.parse_args()
    receipt,data=validate(args.source)
    stats,primary=reductions(data)
    args.out.mkdir(parents=True,exist_ok=True)
    emit_csv(args.out/'summary.csv',summary_rows(stats))
    (args.out/'primary.json').write_text(json.dumps(primary,indent=2)+'\n')
    if args.assets: assets(args.out,receipt,stats,primary)
    print(f"Validated {len(data)} cells; {sum(a.shape[0] for a in data.values()):,} trial/arm rows")
    print(json.dumps(primary,indent=2))

if __name__=='__main__':
    main()
