#!/usr/bin/env python3
"""Reduce saved assignment records to inference summaries and paper exhibits."""
import argparse
import csv
import json
from pathlib import Path
import time
import resource

import numpy as np
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
from simulate import GRAPHS, DESIGNS, DGPS, METHODS, METRICS, PROBES, FWL, SUPPORT

PRIMARY = [
 ('TailP', 'aligned', 'tail', 'pure', 'lin', 'iid', 'lin'),
 ('TailR', 'rewired', 'tail', 'pure', 'lin', 'iid', 'lin'),
 ('CubicI', 'aligned', 'cubic', 'iid', 'cub', 'iid', 'lin'),
 ('CubicP', 'aligned', 'cubic', 'pure', 'cub', 'pure', 'lin'),
 ('WalkI', 'stanford', 'diffusion', 'iid', 'walk', 'iid', 'lin'),
 ('WalkP', 'stanford', 'diffusion', 'pure', 'walk', 'pure', 'lin'),
]
GN = ['Aligned','Rewired','Stanford3']
DN = ['IID','Mixed','Pure']
BSEED = 931597


def csvout(path, rows):
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def pct(x,p):
    return np.quantile(x,p)


def bootmeans(rng, a, B):
    out = []
    for start in range(0,B,128):
        ij = rng.integers(0,len(a),size=(min(B-start,128),len(a)))
        out.append(a[ij].mean(axis=1))
    return np.concatenate(out,axis=0)


def est_line(a, rng, B):
    defined = np.isfinite(a[:,0]) & np.isfinite(a[:,1])
    n = defined.sum()
    nan = float('nan')
    d = dict(total=len(a), available=n, rmse=nan, lower=nan, upper=nan, bias=nan,
             bias_mcse=nan, randomization_sd=nan, mean_noise_sd=nan, observed_rmse=nan,
             loo_rmse=nan, loo_n=0)
    if n:
        e,v,loo,_,realized = a[defined].T
        mse = e**2+v
        lo,hi = pct(np.sqrt(bootmeans(rng,mse,B)),[.025,.975])
        ok = np.isfinite(loo)
        d.update(rmse=np.sqrt(mse.mean()),lower=lo,upper=hi,bias=e.mean(),
                 bias_mcse=e.std(ddof=1)/np.sqrt(n) if n>1 else nan,randomization_sd=e.std(),
                 mean_noise_sd=np.sqrt(v.mean()),observed_rmse=np.sqrt((realized**2).mean()),
                 loo_rmse=np.sqrt(loo[ok].mean()) if ok.any() else nan,loo_n=ok.sum())
    return d


def wilson(k,n):
    return stats.binomtest(int(k),n).proportion_ci(method='wilson')


def f(x,n=3):
    return f'{x:.{n}f}' if np.isfinite(x) else '--'


def fp(x,n=3):
    return f'{100*x:.{n}f}'


def reduce(root, fig):
    t = time.perf_counter()
    fig.mkdir(parents=True,exist_ok=True)
    with np.load(root/'draws.npz') as z:
        for key, idx in [('graphs',GRAPHS),('designs',DESIGNS),('dgps',DGPS),('methods',METHODS),
                         ('metrics',METRICS),('probe_names',PROBES),('probe_fields',FWL),('support_fields',SUPPORT)]:
            assert tuple(z[key]) == idx
        scores,probes,sup = z['scores'],z['probes'],z['support']
        reps = scores.shape[2]
        assert np.array_equal(z['draw'],np.arange(reps))
    topo = json.loads((root/'graphs.json').read_text())
    run = json.loads((root/'run.json').read_text())
    assert run['repetitions_per_graph_design']==reps
    B, Bd = (79,59) if run['smoke'] else (7999,1999)
    rng = np.random.default_rng(BSEED)
    alpha = .05/len(PRIMARY)
    paired = []
    def mse(g,d,p,m):
        ce,nv = scores[GRAPHS.index(g),DESIGNS.index(d),:,DGPS.index(p),METHODS.index(m),:2].T
        return ce**2+nv
    for key,g,p,d1,m1,d2,m2 in PRIMARY:
        a,b = mse(g,d1,p,m1),mse(g,d2,p,m2)
        m = np.stack((a,b),axis=-1)
        means = m.mean(axis=0)
        r1,r2 = np.sqrt(means)
        delta = r1-r2
        sval = bootmeans(rng,m,B)
        lo,hi = pct(np.sqrt(sval[:,0])-np.sqrt(sval[:,1]),[alpha/2,1-alpha/2])
        inf = (a-means[0])/(2*r1)-(b-means[1])/(2*r2)
        margin = stats.t.ppf(1-alpha/2,reps-1)*inf.std(ddof=1)/np.sqrt(reps)
        paired.append(dict(key=key,graph=g,dgp=p,design_a=d1,method_a=m1,design_b=d2,method_b=m2,
                           n_pairs=reps,rmse_a=r1,rmse_b=r2,delta=delta,low=lo,high=hi,
                           delta_t_low=delta-margin,delta_t_high=delta+margin,
                           practical_margin=.05,mc_family_alpha=.05,rows_in_family=len(PRIMARY),resamples=B))
    rows = []
    for gi,g in enumerate(GRAPHS):
        for di,d in enumerate(DESIGNS):
            for pi,p in enumerate(DGPS):
                for mi,m in enumerate(METHODS):
                    s = est_line(scores[gi,di,:,pi,mi],rng,Bd)
                    if s['available']>0:
                        np.testing.assert_allclose(s['rmse']**2,s['bias']**2+s['randomization_sd']**2+s['mean_noise_sd']**2, rtol=1e-12)
                    rows.append(dict(graph=g,design=d,dgp=p,method=m,
                         risk_scope='full' if s['available']==reps else 'available_only',
                         reliability='rare_event_MC_not_a_bound' if m=='ht' else 'standard_MC',**s))
    by = {(x['graph'],x['design'],x['dgp'],x['method']):x for x in rows}
    diag,fwl = [],[]
    for gi,g in enumerate(GRAPHS):
        for di,d in enumerate(DESIGNS):
            a = sup[gi,di]
            mean = dict(zip(SUPPORT,a.mean(axis=0)))
            ci = pct(bootmeans(rng,a[:,0],Bd),[.025,.975])
            none, none_hi = [wilson(j,reps) for j in a[:,5:7].sum(axis=0)]
            present = (a[:,3]>0) & (a[:,4]>0)
            hit = wilson(present.sum(),reps)
            assert present.sum() == by[g,d,'tail','hajek']['available']
            diag.append(dict(graph=g,design=d,reps=reps,**mean,tail_low=ci[0],tail_high=ci[1],
                      none_low=none.low,none_upper=none.high,none_high_low=none_hi.low,none_high_upper=none_hi.high,
                      two_arms=present.mean(),two_arms_low=hit.low,two_arms_upper=hit.high,**topo[g]['design'][d]))
            for pi,name in enumerate(PROBES):
                a = probes[gi,di,:,pi]
                coeff = .3 if name=='walk' else .6
                v = a[:,2]==1
                fwl.append(dict(graph=g,design=d,probe=name,reps=reps,available=v.sum(),
                    median_R=np.median(a[:,0]),median_D=np.median(a[:,1]),
                    median_added_noise_sd=np.median(a[v,4]) if v.any() else float('nan'),
                    fraction_add_improves_among_identifiable=(a[v,0]*coeff**2>1).mean() if v.any() else float('nan')))
    csvout(root/'risk.csv',rows)
    csvout(root/'primary.csv',paired)
    csvout(root/'support.csv',diag)
    csvout(root/'fwl.csv',fwl)
    assert len(by)==3*3*4*8 and len(fwl)==27 and len(diag)==9
    first = GRAPHS[0]
    # Printed numbers drawn from keyed full-precision outputs.
    key = {}
    key['Reps'] = f'{reps:,}'
    key['Snapshots'] = f'{9*reps:,}'
    key['PrimaryBoot'] = f'{B:,}'
    key['SecondaryBoot'] = f'{Bd:,}'
    for row in paired:
        k = row['key']
        key[k+'Delta'] = f(row['delta'])
        key[k+'CI'] = f"[{f(row['low'])}, {f(row['high'])}]"
    for code,g,d in [('AI','aligned','iid'),('AP','aligned','pure'),('AM','aligned','mixed'),
                      ('RI','rewired','iid'),('RP','rewired','pure'),('SI','stanford','iid'),('SP','stanford','pure'),('SM','stanford','mixed')]:
        for short,p,m in [('Tail','tail','lin'),('Aff','affine','lin'),('CF','cubic','cub'),('CL','cubic','lin'),
                          ('WL','diffusion','lin'),('WW','diffusion','walk'),('RD','tail','diff'),('RO','tail','own'),
                          ('TC','tail','cub'),('H','tail','hajek')]:
            row = by[g,d,p,m]
            key[code+short+'Risk'] = f(row['rmse'])
            key[code+short+'N'] = str(row['available'])
            key[code+short+'Bias'] = f(row['bias'])
            key[code+short+'CV'] = f(row['loo_rmse'])
            key[code+short+'Noise'] = f(row['mean_noise_sd'])
        s, = (x for x in diag if x['graph']==g and x['design']==d)
        key[code+'Tails'] = fp(s['tail_fraction'],2)
        key[code+'None'] = fp(s['none_tail'],1)
        key[code+'NoneCI'] = f"[{fp(s['none_low'],1)}, {fp(s['none_upper'],1)}]"
        key[code+'NoneHi'] = fp(s['none_high_tail'],1)
        key[code+'NoneHiCI'] = f"[{fp(s['none_high_low'],1)}, {fp(s['none_high_upper'],1)}]"
        key[code+'HajekPct'] = fp(s['two_arms'],1)
        key[code+'HTFloor'] = f(s['log10_ht_noise_sd'],1)
        for typ,nm in [('cubic','Cub'),('tail','Ramp'),('walk','Walk')]:
            u, = (x for x in fwl if (x['graph'],x['design'],x['probe'])==(g,d,typ))
            key[code+nm+'R'] = f(u['median_R'])
            key[code+nm+'D'] = f(u['median_D'])
            key[code+nm+'Ident'] = str(u['available'])
    for g,c in [('aligned','A'),('stanford','S')]:
        key[c+'HighMass'] = fp(topo[g]['high_mass'],1)
        key[c+'UnionAll'] = f(topo[g]['union_tail'],4)
        key[c+'UnionHi'] = f(topo[g]['union_high'],4)
        key[c+'LowerBound'] = f(1.2*topo[g]['high_mass']*np.sqrt(1-topo[g]['union_high']))
    (fig/'numbers.tex').write_text('\n'.join(r'\newcommand{\val'+k+'}{'+v+'}' for k,v in key.items())+'\n')

    def tfile(name, data):
        (fig/(name+'.tex')).write_text('\n'.join([*data, r'\bottomrule'])+'\n')
    def tex_row(a):
        return ' & '.join(a)+r' \\'
    tfile('topologies', [tex_row([gn,f"{topo[g]['n']:,}",f"{topo[g]['edges']:,}",
                            f(topo[g]['mean_degree'],1),str(topo[g]['max_degree']), str(topo[g]['groups']),
                            str(topo[g]['largest_group']),fp(topo[g]['cut'],1)]) for g,gn in zip(GRAPHS,GN)])
    tfile('risks', [tex_row([gn,dn]+[f(by[g,d,p,m]['rmse']) for p,m in [('affine','own'),('affine','lin'),
                       ('cubic','lin'),('cubic','cub'),('tail','lin'),('tail','cub'),('diffusion','lin'),('diffusion','walk')]])
                       for g,gn in zip(GRAPHS,GN) for d,dn in zip(DESIGNS,DN)])
    tfile('contrasts',[tex_row([GN[GRAPHS.index(r['graph'])],r['dgp'].capitalize(),
        ('Pure $-$ IID / Lin' if r['dgp']=='tail' else ('Cub $-$ Lin' if r['dgp']=='cubic' else 'Walk $-$ Lin')+f" / {DN[DESIGNS.index(r['design_a'])]}"),
        f(r['delta']),f"[{f(r['low'])}, {f(r['high'])}]"]) for r in paired])
    tfile('exact_exposure',[tex_row([GN[GRAPHS.index(r['graph'])],DN[DESIGNS.index(r['design'])],
        f"{r['expected_full_each_arm']:.2g}", fp(r['two_arms'],1),f"[{fp(r['two_arms_low'],1)}, {fp(r['two_arms_upper'],1)}]",
        f(r['log10_ht_noise_sd'],1),f(by[r['graph'],r['design'],'tail','hajek']['rmse']),
        str(by[r['graph'],r['design'],'tail','hajek']['available'])]) for r in diag])
    def compact(x):
        if 5e-10 < abs(x) < .001:
            y,k = f'{x:.1e}'.split('e')
            return rf'${y}\,\times\,10^{{{int(k)}}}$'
        return '0.000' if abs(x)<5e-10 else f(x)
    tfile('augmentation',[tex_row([GN[GRAPHS.index(r['graph'])],DN[DESIGNS.index(r['design'])],r['probe'].capitalize(),
                 compact(r['median_R']),compact(r['median_D']),str(r['available']),f(r['median_added_noise_sd']),
                 fp(r['fraction_add_improves_among_identifiable'],1) if r['available'] else '--']) for r in fwl])
    create_figures(fig,by,diag,probes)
    timing=dict(elapsed_seconds=time.perf_counter()-t,peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
                secondary_resamples=Bd,primary_resamples=B,bootstrap_seed=BSEED)
    (root/'reduction.json').write_text(json.dumps(timing,indent=2)+'\n')
    print(json.dumps(timing))


def create_figures(fig,by,diag,probes):
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'pdf.fonttype':42,'axes.spines.top':False,
                         'axes.spines.right':False,'savefig.transparent':False})
    colors = ['#375ca0','#b7671f','#198170']
    mark = ['o','s','^']
    fig1,axes = plt.subplots(1,2,figsize=(7.1,2.48),layout='constrained')
    def panel(ax, metric, points, label, legend=False):
        for di,(d,dn) in enumerate(zip(DESIGNS,DN)):
            val = [points(g,d) for g in GRAPHS]
            y,lo,hi = np.array(val).T
            x = np.arange(3)+.19*(di-1)
            if metric=='tail':
                ax.errorbar(x,y,yerr=[np.maximum(0,y-lo),np.maximum(0,hi-y)],fmt=mark[di],color=colors[di],
                            capsize=2,markersize=5,label=dn)
            else:
                ax.scatter(x,y,marker=mark[di],color=colors[di],s=27,label=dn)
                for a,b,c in zip(x,lo,hi):
                    ax.plot([a,a],[b,c],color=colors[di],linewidth=1.2)
        ax.set_xticks(np.arange(3),GN)
        ax.set_xlim(-.44,2.44)
        ax.set_ylabel(label)
        ax.grid(axis='y',color='#dddddd',linewidth=.6)
        if legend:
            ax.legend(ncols=3,loc='upper right',fontsize=8,frameon=False)
    bysup = {(d['graph'],d['design']):d for d in diag}
    panel(axes[0],'tail',lambda g,d: [bysup[g,d][k] for k in ['tail_fraction','tail_low','tail_high']],
          '(a) Active tail fraction')
    axes[0].yaxis.set_major_formatter(PercentFormatter(1))
    axes[0].set_ylim(-.048,1.06)
    panel(axes[1],'loss',lambda g,d: [by[g,d,'tail','lin'][k] for k in ['rmse','lower','upper']],
          '(b) Linear GATE RMSE',True)
    axes[1].set_ylim(bottom=0,top=axes[1].get_ylim()[1]*1.16)
    fig1.savefig(fig/'tails.pdf')
    plt.close(fig1)

    fig2, ax = plt.subplots(figsize=(7.1,2.51),layout='constrained')
    for di,(d,dn) in enumerate(zip(DESIGNS,DN)):
        a = probes[0,di,:,0]
        ix = np.arange(0,len(a),max(1,len(a)//160))
        ax.scatter(a[ix,0],np.abs(a[ix,1]),label=dn,s=13,alpha=.57,marker=mark[di],color=colors[di],edgecolors='none')
    ax.axvline(1/.6**2,color='.28',linestyle='--',lw=.9,label='Equal conditional MSE')
    ax.set(xscale='log',yscale='log',xlabel=r'Cubic information $R$ (log scale)',
           ylabel=r'Endpoint omission multiplier $|D|$')
    ax.legend(loc='lower right',fontsize=8,ncols=2,frameon=False)
    ax.grid(axis='x',color='#dddddd',linewidth=.6)
    fig2.savefig(fig/'cubic_information.pdf')
    plt.close(fig2)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=Path('results'))
    p.add_argument('--figures',type=Path,default=Path('figures'))
    a=p.parse_args()
    reduce(a.results,a.figures)
