#!/usr/bin/env python3
"""Generate every numerical LaTeX table, prose macro and figure."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


LABEL = {'trace':'Trace', 'random':'Uniform', 'coverage':'Coverage', 'entropy':'Entropy',
         'factor':'Rank one', 'mean':'Mean only', 'unguarded':'No overlap guard', 'exact':'Exact fitted trace'}
REG = {'core':'MTEB core', 'open':'Open LLM', 'wide':'MTEB wide', 'thin':'MTEB thinned',
       'rowmix':'MTEB row split'}
COLOR = dict(trace='#006B73', random='#5D6675', coverage='#AC4711', entropy='#745195',
             core='#006B73', thin='#AC4711', wide='#745195', rowmix='#5D6675')
STYLE = dict(trace='-', random='--', coverage=':', entropy='-.', core='-', thin='--', wide='-.', rowmix=':')


def fmt(x, decimals=2):
    if pd.isna(x):
        return r'\textemdash'
    x = 0. if round(x, decimals) == 0 else x
    return f'{x:.{decimals}f}'


def point(r):
    return f"{fmt(r.mae)} [{fmt(r.lo)}, {fmt(r.hi)}]"


def delta(r):
    # Floating-point reduction of mathematically identical panels can leave a tiny residual.
    p = [0. if abs(x) < 1e-12 else x for x in (r['diff'], r.lo, r.hi)]
    # Preserve nonzero signs even when the estimated effect is tiny.
    nonzero = [abs(x) for x in p if np.isfinite(x) and x != 0]
    decimals = max(2, int(np.ceil(-np.log10(min(nonzero))))) if nonzero else 2
    decimals = min(decimals, 8)
    return f"{fmt(p[0], decimals)} [{fmt(p[1], decimals)}, {fmt(p[2], decimals)}]"


def row(a):
    return ' & '.join(str(v) for v in a) + r' \\' + '\n'


def tab(out, name, cols, header, data):
    (out / (name + '.tex')).write_text(r'\begin{tabular}{' + cols + '}\n' + r'\toprule' + '\n' + row(header) + r'\midrule'+'\n' +
                                       ''.join(row(r) for r in data) + r'\bottomrule'+'\n' + r'\end{tabular}'+'\n')


def draw_curves(means, diffs, out):
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,
                         'pdf.fonttype':42,'axes.titleweight':'bold'})
    fig, axes = plt.subplots(2, 2, figsize=(7., 4.0), layout='constrained')
    for ax, (r, e, ttl) in zip(axes.flat, [('core','complement','(a) MTEB core: complement'),
            ('core','audit','(b) MTEB core: common audit'),('open','complement','(c) Open LLM: complement'),
            ('open','audit','(d) Open LLM: common audit')]):
        for m in ('trace','random','coverage','entropy'):
            p = means.query('regime == @r and endpoint == @e and method == @m').sort_values('k')
            if m == 'trace':
                ax.fill_between(p.k, p.lo, p.hi, color=COLOR[m], alpha=.15, linewidth=0)
            ax.plot(p.k, p.mae, color=COLOR[m], ls=STYLE[m], lw=1.7 if m == 'trace' else 1.25,
                    label=LABEL[m], marker='o' if m == 'trace' else None, ms=2.3, zorder=3 if m == 'trace' else 2)
        ax.axhline(5, lw=.7, color='#333333', dashes=(2, 3), zorder=0)
        ax.set_xticks(range(0, int(p.k.max())+1, 4 if r == 'core' else 1))
        ax.grid(axis='y', alpha=.18)
        ax.set_title(ttl, loc='left', fontsize=9.5)
        ax.set_ylabel('MAE (score points)')
        ax.set_xlabel('Benchmarks queried, $k$')
    axes[0, 0].legend(fontsize=7.7, ncol=2, frameon=False, loc='upper right')
    fig.savefig(out / 'curves.pdf')
    plt.close(fig)

    fig, (a, b) = plt.subplots(1, 2, figsize=(7., 2.15), layout='constrained')
    for r in ('core','thin','wide','rowmix'):
        p = diffs.query('regime == @r and endpoint == "audit" and a == "trace" and b == "random"').sort_values('k')
        a.plot(p.k, p['diff'], label=REG[r], color=COLOR[r], ls=STYLE[r], lw=1.55, zorder=3 if r=='core' else 2)
        if r == 'core':
            a.fill_between(p.k, p.lo, p.hi, color=COLOR[r], alpha=.15, linewidth=0)
    a.axhline(0, lw=.75, color='#333333')
    a.set_title('(a) Matched selection contrast', loc='left', fontsize=9.5)
    a.set_xticks([0,4,8,12,16]); a.set_xlabel('Benchmarks attempted, $k$')
    a.set_ylabel('Trace minus uniform MAE')
    a.legend(fontsize=7.5, frameon=False)
    r = 'wide'
    for m in ('trace','random','coverage','entropy'):
        p = means.query('regime == @r and endpoint == "audit" and method == @m').sort_values('k')
        b.plot(p.k, p.mean_revealed, color=COLOR[m], ls=STYLE[m], label=LABEL[m], lw=1.55, zorder=3 if m=='trace' else 2)
    b.plot(p.k, p.k, color='#111111', ls=(0,(1,3)), label='All succeed', lw=.9)
    b.set_title('(b) Wide panel: recorded anchors', loc='left', fontsize=9.5)
    b.set_ylabel('Mean scores revealed'); b.set_xlabel('Benchmarks attempted, $k$')
    b.set_xticks([0,4,8,12,16]); b.legend(fontsize=7.5, frameon=False, ncol=2)
    for ax in (a,b): ax.grid(axis='y', alpha=.18)
    fig.savefig(out / 'stress.pdf')
    plt.close(fig)


def generate(run, out):
    out.mkdir(parents=True, exist_ok=True)
    means = pd.read_csv(run / 'summary/means.csv')
    diffs = pd.read_csv(run / 'summary/contrasts.csv')
    folds = pd.DataFrame(json.loads((run / 'folds.json').read_text()))
    plans = json.loads((run / 'plans.json').read_text())
    info = json.loads((run / 'COMPLETE.json').read_text())
    assert not info['pilot']
    def mean(r,e,k,m='trace'):
        q = means.query('regime == @r and endpoint == @e and k == @k and method == @m')
        assert len(q)==1, (r,e,k,m)
        return q.iloc[0]
    def diff(r,e,k,b='random'):
        q = diffs.query('regime == @r and endpoint == @e and k == @k and a == "trace" and b == @b')
        assert len(q)==1, (r,e,k,b)
        return q.iloc[0]

    assert [fmt(v) for v in (.012, -.012, 0, np.nan)] == ['0.01', '-0.01', '0.00', r'\textemdash']
    draw_curves(means,diffs,out)
    cohorts = [('core',4),('open',2),('wide',4),('thin',4)]
    data = []
    for r, k in [*cohorts, ('rowmix',4)]:
        f = folds[folds.regime==r]
        p = mean(r,'audit',k)
        data.append([REG[r], len(f.iloc[0].task_names), int(p.models), int(p.groups),
                     f'{int(f.training_rows.min())}--{int(f.training_rows.max())}',
                     fmt(f.training_density.mean()*100,1), fmt(f.median_overlap.median(),1),
                     fmt(p.mean_target,1), int(p.total_designs)])
    tab(out, 'cohorts', 'lrrrrrrrr', ['Cohort', '$N$', 'Models', 'Groups', 'History rows', 'Density (\\%)',
                                                    'Overlap', 'Targets', 'Audits'], data)
    # Uncertainty and support shown at the locked audit budgets.
    audit_data = [['Trace MAE', *[point(mean(r,'audit',k)) for r,k in cohorts]]]
    for b in ('random','entropy','coverage','factor','mean','unguarded'):
        audit_data.append(['Trace $-$ '+LABEL[b], *[delta(diff(r,'audit',k,b)) for r,k in cohorts]])
    tab(out, 'audit', 'lrrrr', ['Score points', *[f'{REG[r]} ($k={k}$)' for r,k in cohorts]], audit_data)
    bs = []
    for r, _ in cohorts[:2]:
        for m in ('trace','random','coverage','entropy'):
            f = means.query('regime == @r and endpoint == "complement" and method == @m').sort_values('k')
            q, p = f[f.hi<=5], f[f.mae<=5]
            end = f.iloc[-1]
            bs.append([REG[r],LABEL[m], int(p.iloc[0].k) if len(p) else 'None', int(q.iloc[0].k) if len(q) else 'None',
                       fmt(q.iloc[0].p90) if len(q) else r'\textemdash', int(end.k), point(end), fmt(end.p90)])
    tab(out, 'budget', 'llrrrrrr', ['Suite','Selector','First mean','First upper','P90 there','Max $k$','MAE at max $k$','P90 at max $k$'], bs)

    rb = []
    for r, k in cohorts:
        for m in ('trace','random','entropy','coverage'):
            p = mean(r,'audit',k,m)
            rb.append([REG[r],k,LABEL[m],fmt(p.fitted_mse,1),fmt(p.raw_mse,1),fmt(p.raw_mse/p.fitted_mse),fmt(p.mean_revealed,2)])
    tab(out, 'calibration', 'llrrrrr', ['Cohort','$k$','Selector','Fitted MSE','Observed MSE','Obs./fit','Mean revealed'], rb)
    ex = []
    for e in ('complement','audit'):
        for k in range(1, (6 if e == 'complement' else 4)):
            gaps = [z['relative'] for plan in plans if plan['regime']=='open' and plan['endpoint']==e
                    for z in plan['greedy_gap'] if z['k']==k and z['relative'] is not None]
            ex.append([e.capitalize(), k, len(gaps), fmt(100*np.mean(gaps),4), fmt(100*np.max(gaps),4), delta(diff('open',e,k,'exact'))])
    tab(out, 'exhaustive', 'lrrrrr', ['Endpoint','$k$','Designs','Mean gap (\\%)','Max gap (\\%)','Trace $-$ exact MAE'], ex)
    diagnostics = []
    for kk in (2,4,8,12):
        diagnostics.append([kk, delta(diff('thin-core','audit',kk,'trace')), delta(diff('rowmix','audit',kk)),
                            delta(diff('core','audit',kk,'unguarded')),delta(diff('thin','audit',kk,'unguarded'))])
    tab(out, 'sensitivity','rrrrr',['$k$','Thinned $-$ core','Row split: trace $-$ uniform',
                                      'Core: trace $-$ no guard','Thinned: trace $-$ no guard'],diagnostics)

    def maek(r,e,k,m='trace'): return fmt(mean(r,e,k,m).mae)
    main_core = diff('core','audit',4)
    main_open = diff('open','audit',2)
    core_th = bs[0][3]; open_th = bs[4][3]
    cb = {"MainDiff":fmt(main_core['diff']), "MainLo":fmt(main_core.lo), "MainHi":fmt(main_core.hi),
          "OpenDiff":fmt(main_open['diff']), "OpenLo":fmt(main_open.lo), "OpenHi":fmt(main_open.hi),
          "CoreThreshold":str(core_th), "OpenThreshold":str(open_th),
          "CoreZero":maek('core','complement',0), "OpenZero":maek('open','complement',0),
          "CoreFour":maek('core','complement',4), "OpenTwo":maek('open','complement',2),
          "CoreAuditFour":maek('core','audit',4), "CoreAuditEnd":maek('core','audit',12),
          "OpenAuditEndHi":fmt(mean('open','audit',3).hi,3),
          "CoreFirstTail":bs[0][4], "OpenFirstTail":bs[4][4],
          "CoreEnd":maek('core','complement',16), "OpenEnd":maek('open','complement',5),
          "WideZero":maek('wide','audit',0), "WideEnd":maek('wide','audit',16),
          "WideRevealed":fmt(mean('wide','audit',16).mean_revealed),
          "CoreTail":fmt(mean('core','complement',16).p90), "OpenTail":fmt(mean('open','complement',5).p90),
          "WideEndLo":fmt(mean('wide','audit',16).lo), "WideEndHi":fmt(mean('wide','audit',16).hi),
          "ThinContrast":delta(diff('thin-core','audit',4,'trace')),
          "CoreCompDiff":delta(diff('core','complement',4)), "OpenCompDiff":delta(diff('open','complement',2)),
          "CoreN":str(int(mean('core','audit',4).models)), "OpenN":str(int(mean('open','audit',2).models)),
          "WideN":str(int(mean('wide','audit',4).models)),
          "RefitSecs":fmt(info['wall_s'],0), "RefitCpu":fmt(info['cpu_s'],0), "RefitRss":fmt(info['peak_rss_kib']/1024,0)}
    cb["WideThreshold"] = str(int(means.query('regime=="wide" and endpoint=="audit" and method=="trace" and hi<=5').k.min()))
    # No absolute value is used on signed effects.
    (out / 'numbers.tex').write_text(''.join('\\newcommand{\\' + n + '}{' + val + '}\n' for n,val in cb.items()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', type=Path, default=Path('results/main'))
    p.add_argument('--out', type=Path, default=Path('paper/generated'))
    a = p.parse_args()
    generate(a.run,a.out)
