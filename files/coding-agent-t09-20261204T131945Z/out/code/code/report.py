#!/usr/bin/env python3
"""Summarize fixed-graph simulation output, render every paper figure/table."""
import csv
import json
import os

for var in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[var] = '1'

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import binom

from fetch import ROOT

O = ROOT / 'outputs'
TEX = ROOT / 'paper/generated'
TEX.mkdir(parents=True, exist_ok=True)
meta = json.loads((O/'runs.json').read_text())
DATA = np.load(O/'runs.npz')
CASES = {i['key']: i for i in meta['cases']}
R = meta['reps']
BOOT_SEED = 20261205
BOOT_REPS = 2000
B = np.random.default_rng(BOOT_SEED).multinomial(R,np.full(R,1/R),size=BOOT_REPS)/R
METHODS = meta['methods']
DGPS = meta['dgps']
DIAGS = meta['diag']
M = {name:i for i,name in enumerate(METHODS)}
F = {name:i for i,name in enumerate(DGPS)}
MAIN = [k for k in CASES if k.startswith('main_')]
SWEEP = [k for k in CASES if k.startswith('sweep_')]


def interval(a, fun=lambda x:x):
    v = fun(np.mean(a, axis=0))
    l,h = np.quantile(fun(B@a), [.025,.975],axis=0)
    return v,l,h


def case(k, f, m):
    return DATA[k][:,F[f],M[m]].T


def summarize(k, f, m):
    b,v,e,cov,se,gap,proj = case(k,f,m)
    if m == 'HT':
        risk, bias, noise = ((np.nan,)*3,)*3  # do not bootstrap empirically unresolved tails
    else:
        risk = interval(b*b+v, np.sqrt)
        bias = interval(b)
        noise = interval(v, np.sqrt)
    return dict(rmse=risk, bias=bias, noise_sd=noise, obs_rmse=np.sqrt(np.mean(e*e)),
                covered=interval(np.nan_to_num(cov,nan=0.)) if m != 'HT' else (np.nan,)*3,
                fallback=gap.mean(), avg_se=np.nanmean(se) if m != 'HT' else np.nan,
                proj_rms=np.sqrt(np.nanmean(proj**2)) if m != 'HT' else np.nan)


def write_csv(path, rows):
    with path.open('w',newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


stats, arms = {}, []
for k, config in CASES.items():
    a = DATA[k+'_diag']
    row = dict(config)
    row.update(zip(DIAGS,np.nanmean(a,axis=0)))
    row.update(missing_any_arm=np.mean((a[:,3]==0)|(a[:,4]==0)), at_least_one_hi=np.mean(a[:,2]>0))
    arms.append(row)
    for f in DGPS:
        for m in METHODS:
            stats[k,f,m] = summarize(k, f, m)
write_csv(O/'design_summary.csv',arms)
ARM = {r['key']:r for r in arms}
rows = []
for (k,f,m), s in stats.items():
    row = dict(key=k, mechanism=f, estimator=m)
    for name,value in s.items():
        if isinstance(value,tuple):
            row.update(zip([name,name+'_low',name+'_high'],value))
        else:
            row[name] = value
    rows.append(row)
write_csv(O/'estimator_summary.csv',rows)

# Deliberately small selected comparisons; no p-values or multiplicity claims.
selected = [
    ('SNAP cubic: C minus L, individual', 'main_SNAP_91_iid','cubic','C','L'),
    ('SNAP cubic: C minus L, graph', 'main_SNAP_91_graph','cubic','C','L'),
    ('Dense SBM cubic: C minus L, graph', 'main_SBM-high_91_graph','cubic','C','L'),
    ('Dense SBM threshold: T minus C, graph', 'main_SBM-high_91_graph','threshold','T','C'),
    ('SNAP threshold: T minus C, graph', 'main_SNAP_91_graph','threshold','T','C'),
    ('Dense SBM two-hop: H minus L, graph', 'main_SBM-high_91_graph','two-hop','H','L'),
    ('BA two-hop: H minus L, graph', 'main_BA_91_graph','two-hop','H','L'),
]
contrasts = []
for label,k,f,m,j in selected:
    def r(which):
        b,v,*_ = case(k,f,which)
        return b*b+v
    a = np.column_stack([r(m),r(j)])
    out = interval(a,lambda a: np.sqrt(a[...,0])-np.sqrt(a[...,1]))
    contrasts.append((label,*out))
write_csv(O/'contrasts.csv',[dict(label=l,difference=p,low=a,high=b) for l,p,a,b in contrasts])


def graph_label(k):
    return CASES[k]['graph'].replace('SBM-low', 'SBM (low)').replace('SBM-high','SBM (high)')


def texfile(name,text):
    (TEX/name).write_text(text+'\n')


def table(name, align, headings, body):
    texfile(name, '\n'.join([r'\begin{tabular}{'+align+'}',r'\toprule', headings + r' \\', r'\midrule',
                             *body,r'\bottomrule',r'\end{tabular}']))


DE = {'iid':'Individual', 'shuffle':'Shuffled', 'graph':'Graph'}
body=[]
for i,k in enumerate(MAIN):
    a=ARM[k]
    sep = r'\midrule ' if i%3==0 and i else ''
    label = (graph_label(k)+' ('+f"{a['mean_d']:.1f}"+')') if i%3==0 else ''
    body.append(sep + ' & '.join([label,DE[a['design']],str(a['groups']),f"{a['within']:.3f}",
                                  f"{100*a['near_end']:.1f}",f"{a['delta_x']:z.3f}",f"{a['sd_res_x']:.3f}"])+r' \\')
table('support.tex','llrrrrr',r'Graph (mean degree) & Assignment & Coins & Within & Near end (\%) & $\Delta_x$ & $s_{x\mid z}$',body)

table('contrasts.tex','lrr',r'Case and change & $\Delta$ RMSE & 95\% MC interval',[
    f'{label} & {value:+.3f} & $[{lo:+.3f}, {hi:+.3f}]$ \\\\' for label,value,lo,hi in contrasts])

body=[]
for i,k in enumerate(MAIN):
    a=ARM[k]
    sep = r'\midrule ' if i%3==0 and i else ''
    body.append(sep + ' & '.join([graph_label(k) if i%3==0 else '',DE[a['design']],
                                  f"{a['log10_full_per_arm']:.2f}",f"{a['log10_ht_noise_sd']:.2f}",
                                  f"{a['log10_ht_rmse_linear']:.2f}",f"{100*a['missing_any_arm']:.1f}",
                                  f"{100*stats[k,'threshold','T']['fallback']:.1f}"])+r' \\')
table('ht.tex','llrrrrr',r'Graph & Assignment & $\log_{10}$ count & $\log_{10}$ SD floor & $\log_{10}$ RMSE & Empty (\%) & T fallback (\%)',body)

body=[]
for g in ['SBM-high','SNAP']:
    for des in ['iid','graph']:
        for setting in ['main','shock']:
            k=f'{setting}_{g}_91_{des}'
            s=stats[k,'linear','L']; a,b,c=s['covered']
            body.append(' & '.join([graph_label(k),DE[des], 'Independent' if setting=='main' else 'Shared',
                                    f"{s['rmse'][0]:.3f}", f"{s['avg_se']:.3f}",f"{100*a:.1f} [{100*b:.1f}, {100*c:.1f}]"])+r' \\')
table('shocks.tex','lllrrr',r'Graph & Assignment & Shocks & RMSE & Mean reported SE & Coverage (\%, 95\% MC)',body)

body=[]
for g in ['SBM-low','SBM-high']:
    for seed in [91,92,93,94]:
        cells=[]
        for des in ['iid','graph']:
            k = f'{"main" if seed==91 else "repeat"}_{g}_{seed}_{des}'
            for f,m in [('cubic','L'),('cubic','C'),('threshold','T')]:
                mid,lo,hi=stats[k,f,m]['rmse']; cells.append(f'{mid:.3f}')
        body.append(' & '.join([g.replace('-',' '),str(seed),*cells])+r' \\')
table('seeds.tex','lrrrrrrr',r'Graph & Seed & \multicolumn{3}{c}{Individual (L / C / T)} & \multicolumn{3}{c}{Graph (L / C / T)}',body)

plt.rcParams.update({'font.size':9,'axes.spines.top':False, 'axes.spines.right':False,
                     'pdf.fonttype':42, 'ps.fonttype':42, 'legend.fontsize':8})
colors = {'L':'#b3531f','C':'#00776e','T':'#6e52a3','H':'#1c659c','DM':'#747474'}
marks = {'L':'o','C':'s','T':'^','H':'D','DM':'x'}


def errs(ax,x,series,method, label=None, **kw):
    mid,lo,hi = np.asarray(series).T
    ax.vlines(x,lo,hi,color=colors[method],lw=1.1)
    ax.plot(x,mid, marks[method]+'-', color=colors[method], lw=1.2, ms=4,
            label=label or method,**kw)


ds = np.array([int(CASES[k]['graph'][3:]) for k in SWEEP])
fig, ax = plt.subplots(2,2,figsize=(7.08,4.5),layout='constrained')
for a in ax.ravel():
    a.set_xscale('log',base=2); a.set_xticks(ds,labels=ds); a.grid(alpha=.25)
for a in ax[1]:
    a.set_xlabel('Regular degree $d$')
ax[0,0].set_title('(a) Signed bias of linear fit',loc='left')
for f,c,mt in [('cubic','#b3531f','L'),('threshold','#6e52a3','T')]:
    errs(ax[0,0],ds,[stats[k,f,'L']['bias'] for k in SWEEP],mt,label=f.capitalize())
    target=(3*ds-2)/ds**2-1 if f=='cubic' else ds*binom.pmf((4*ds+4)//5-1,ds-1,.5)-1
    ax[0,0].plot(ds,target,':',color=c,lw=2)
ax[0,0].axhline(0, color='.4',lw=.7)
ax[0,0].legend()
ax[0,1].set_title('(b) Target noise SD',loc='left')
for m,q in [('L',4+4*ds),('C',4+4*ds+2*ds*(ds-1)*(ds-2)/3)]:
    errs(ax[0,1],ds,[stats[k,'cubic',m]['noise_sd'] for k in SWEEP],m)
    ax[0,1].plot(ds,np.sqrt(q/CASES[SWEEP[0]]['n']),':',color=colors[m],lw=2)
ax[0,1].set_yscale('log'); ax[0,1].legend()
ax[1,0].set_title('(c) RMSE under cubic spillovers',loc='left')
for m in ['L','C']:
    errs(ax[1,0],ds,[stats[k,'cubic',m]['rmse'] for k in SWEEP],m)
ax[1,0].set_yscale('log'); ax[1,0].legend()
ax[1,1].set_title('(d) Linear fit under cubic spillovers',loc='left')
errs(ax[1,1],ds,[tuple(-np.array(stats[k,'cubic','L']['bias'])[[0,2,1]]) for k in SWEEP], 'L', label='Absolute GATE bias')
ax[1,1].plot(ds,[stats[k,'cubic','L']['proj_rms'] for k in SWEEP],'v-',ms=4,lw=1.2,c='#455467',label='In-design projection RMS')
ax[1,1].set_yscale('log'); ax[1,1].legend(loc='lower left')
fig.savefig(TEX/'degree.pdf',metadata={'CreationDate':None,'ModDate':None})
plt.close(fig)

fig, ax = plt.subplots(2,2,figsize=(7.1,5.45),layout='constrained',sharey=True)
ys = np.arange(len(MAIN))
for a,f,methods in zip(ax.ravel(),DGPS,[['DM','L'],['DM','L','C'],['DM','L','C','T'],['DM','L','H']]):
    a.set_title({'linear':'(a) Linear','cubic':'(b) Cubic','threshold':'(c) Threshold','two-hop':'(d) Two-hop'}[f],loc='left')
    a.set_xscale('log'); a.set_xlim(.025, 19)
    a.set_xticks([.03,.1,.3,1,3,10],labels=['.03','.1','.3','1','3','10'])
    for cut in [2.5,5.5,8.5]:
        a.axhline(cut,color='.8',lw=.7)
    for m,shift in zip(methods,np.linspace(-.27,.27,len(methods)) if len(methods) > 2 else [-.13,.13]):
        mid,lo,hi=np.asarray([stats[k,f,m]['rmse'] for k in MAIN]).T
        a.hlines(ys+shift,lo,hi,color=colors[m],lw=1.1)
        a.plot(mid,ys+shift, marks[m],color=colors[m],ms=4,label=m)
    a.legend(loc='upper center',bbox_to_anchor=(.55,-.11),ncol=len(methods),
             handlelength=1.0,borderpad=.1,frameon=False)
    a.grid(axis='x',alpha=.22)
    a.set_yticks(ys,labels=[f"{graph_label(k)} / {DE[CASES[k]['design']]}" for k in MAIN],fontsize=7.5)
    a.set_ylim(len(MAIN)-.45, -.55)
fig.savefig(TEX/'main_rmse.pdf',metadata={'CreationDate':None,'ModDate':None})
plt.close(fig)


def mac(name,value):
    return '\\newcommand{\\'+name+'}{'+str(value)+'}'


def st(k,f,m,name='rmse',n=3):
    return f'{stats[k,f,m][name][0]:.{n}f}'


def residual_norm_from_risk(k):
    """Recover ||(I-P_L)q||^2 via nested leverage identity in no-fallback cells."""
    b,v,_,_,_,fall,_ = case(k,'two-hop','L')
    _,vh,_,_,_,fallh,_ = case(k,'two-hop','H')
    good = (vh-v > 1e-12) & (abs(b) > 1e-8) & (fall == 0) & (fallh == 0)
    assert good.all()
    return np.median((b/.65)**2/(vh-v))


k_hi='sweep_reg128_91_iid'; k_lo='sweep_reg4_91_iid'; s_i='main_SNAP_91_iid'; s_g='main_SNAP_91_graph'; s_s='main_SNAP_91_shuffle'
h_i='main_SBM-high_91_iid'; h_g='main_SBM-high_91_graph'; b_g='main_BA_91_graph'
values = dict(Reps=R, BootstrapReps=BOOT_REPS, MainSeed=91, MasterSeed=meta['master'], BootstrapSeed=BOOT_SEED,
              CpuSeconds=f"{meta['wall_seconds']:.1f}", PeakMiB=f"{meta['rss_kib']/1024:.0f}",
              MinTime=f"{min(a['seconds'] for a in arms):.1f}", MaxTime=f"{max(a['seconds'] for a in arms):.1f}",
              CountSettings=len(CASES), SciSnapN=ARM[s_i]['n'], SciSnapE=f"{ARM[s_i]['edges']:,}",
              LowDegBias=st(k_lo,'cubic','L','bias'), HighDegBias=st(k_hi,'cubic','L','bias'),
              HighDegProj=f"{stats[k_hi,'cubic','L']['proj_rms']:.4f}",
              HighDegC=st(k_hi,'cubic','C','noise_sd',2), ThresholdUpperLog=f"{ARM[k_hi]['log10_threshold_union']:.2f}",
              DenseLinI=st(h_i,'linear','L'), DenseLinG=st(h_g,'linear','L'),
              DenseThreshI=st(h_i,'threshold','T'), DenseThreshG=st(h_g,'threshold','T'),
              SnapCubicI=st(s_i,'cubic','C'), SnapCubicG=st(s_g,'cubic','C'),
              SnapThreshLC=st(s_g,'threshold','C'), SnapThreshT=st(s_g,'threshold','T'),
              SnapHiI=f"{100*ARM[s_i]['high']:.1f}", SnapHiG=f"{100*ARM[s_g]['high']:.1f}",
              SnapNearG=f"{100*ARM[s_g]['near_end']:.1f}", SnapNearS=f"{100*ARM[s_s]['near_end']:.1f}",
              DenseTfallback=f"{100*stats[h_i,'threshold','T']['fallback']:.1f}",
              BALtwo=st(b_g,'two-hop','L'), BAHtwo=st(b_g,'two-hop','H'),
              DenseLtwo=st(h_g,'two-hop','L'), DenseHtwo=st(h_g,'two-hop','H'),
              DenseQNorm=f"{residual_norm_from_risk(h_g):.3f}", SnapQNorm=f"{residual_norm_from_risk(s_g):.2f}",
              DenseCoverage=f"{100*stats['shock_SBM-high_91_graph','linear','L']['covered'][0]:.1f}",
              SnapHTI=f"{ARM[s_i]['log10_ht_rmse_linear']:.2f}", SnapHTG=f"{10**ARM[s_g]['log10_ht_rmse_linear']:.3f}",
              SnapCoverage=f"{100*stats['shock_SNAP_91_graph','linear','L']['covered'][0]:.1f}")
texfile('numbers.tex','\n'.join(mac(k,v) for k,v in values.items()))
