#!/usr/bin/env python3
"""Summarize the fixed-run archive; generate every paper table, figure and empirical macro."""
import csv
import json
from collections import defaultdict

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from study import ROOT, NAMES, MODELS, METHODS, PATHS, rng

RDIR = ROOT / 'results'
GDIR = ROOT / 'paper' / 'generated'
DSET = ('Pima', 'ACS', 'German')
MODEL = ('LR', 'MLP', 'GBT')
EST = ('Perm.', 'Kernel')
NBOOT = 5000
TARGET = .9
TOP = 3
FLOOR = .05
TOL = .20


def reason(a):
    d = a.shape[-1]
    order = np.argsort(-np.abs(a), axis=-1, kind='stable')[..., :TOP]
    sign = np.sign(np.take_along_axis(a, order, axis=-1)).astype('int64')
    ids = np.sort(3*order + sign+1, axis=-1)
    return ids @ ((3*d)**np.arange(TOP))


def outcomes(a, ref):
    r = ref[:, :, None, None, None, :]
    scale = np.maximum(np.abs(r).sum(axis=-1), FLOOR)
    error = np.abs(a-r).sum(axis=-1) / scale
    hit = reason(a) == reason(r)
    return hit, error, hit & (error <= TOL)


def summarize(vals, weights=None):
    # vals and weights are (dataset, case). A case is the paired bootstrap unit.
    vals = np.asarray(vals, dtype=float)
    w = np.ones_like(vals) if weights is None else np.broadcast_to(weights, vals.shape).astype(float)
    b = BWEIGHTS if len(vals) == len(BWEIGHTS) else SINGLEWEIGHTS
    num = np.einsum('dbc,dc->b', b, vals*w)
    den = np.einsum('dbc,dc->b', b, w)
    valid = den > 0
    mean = np.sum(vals*w)/np.sum(w) if w.sum() else np.nan
    return (mean, *np.quantile(num[valid]/den[valid], [.025, .975])) if valid.any() else (mean, np.nan, np.nan)


def cell(a):
    return summarize(a[None, :])


def pooled(a, weights=None):
    # Mean over model strata within dataset and case; preserve model pairing.
    if weights is None:
        return summarize(a.mean(axis=1))
    n = (a*weights).mean(axis=1)
    w = weights.mean(axis=1)
    return summarize(np.divide(n, w, where=w > 0, out=np.zeros_like(n)), w)


def fmt(a, digits=1):
    return f'{100*a:.{digits}f}'


def ci(a, digits=1):
    p, lo, hi = a
    return f'{fmt(p, digits)} [{fmt(lo, digits)}, {fmt(hi, digits)}]' if np.isfinite(p) else '--'


def tex_table(name, align, head, rows):
    lines = [r'\begin{tabular}{' + align + '}', r'\toprule', head+r' \\', r'\midrule']
    for r in rows:
        lines.append(r'\midrule' if r is None else ' & '.join(map(str, r))+r' \\')
    (GDIR / f'{name}.tex').write_text('\n'.join(lines + [r'\bottomrule', r'\end{tabular}'])+'\n')


def table_csv(name, header, rows):
    with (RDIR / f'{name}.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def errorbar(ax, x, val, **kwargs):
    p, l, h = val
    return ax.errorbar(x, p, yerr=np.array([[max(p-l, 0)], [max(h-p, 0)]]), **kwargs)


def main():
    global BWEIGHTS, SINGLEWEIGHTS
    GDIR.mkdir(exist_ok=True, parents=True)
    meta = [json.loads((RDIR/'raw'/f'{n}.json').read_text()) for n in NAMES]
    raw = [np.load(RDIR/'raw'/f'{n}.npz') for n in NAMES]
    nc, nr = raw[0]['est'].shape[1], raw[0]['est'].shape[-2]
    random = rng(7)
    BWEIGHTS = np.stack([random.multinomial(nc, np.ones(nc)/nc, size=NBOOT) for _ in NAMES])
    SINGLEWEIGHTS = BWEIGHTS[:1]
    rr = [z['refs'].mean(axis=-2) for z in raw]
    he = [outcomes(z['est'], r) for z, r in zip(raw, rr)]
    hit, error, joint = (np.stack(items) for items in zip(*he))  # [data, model, case, explainer, budget, seed]
    magnitude = error <= TOL
    primary = joint.mean(axis=-1)
    estim = [(di, mi, ei, bi) for di in range(len(NAMES)) for mi in range(len(MODELS))
             for ei in range(len(METHODS)) for bi in range(len(PATHS))]
    labels = lambda di, mi, ei, bi: [NAMES[di], MODELS[mi], METHODS[ei], PATHS[bi]]

    rows, fits, fitcsv = [], [], []
    for di, m in enumerate(meta):
        s = [m['scores'][mn] for mn in MODELS]
        fits.append([DSET[di], f"{m['n']:,}", m['n_train'], m['n_test'],
                     f"{m['d']} / {m['encoded_d']}", fmt(m['positive']),
                     *[f"{x['auc']:.3f} / {fmt(x['accuracy'])}" for x in s]])
        for mi, sc in enumerate(s):
            fitcsv.append([NAMES[di], MODELS[mi], *[m[k] for k in ('n','n_train','n_test','d','encoded_d','positive')],
                           *[sc[k] for k in ('auc','accuracy','fit_seconds','iterations')]])
        for mi in range(len(MODELS)):
            for ei in range(len(METHODS)):
                rows.append([DSET[di] if mi == 0 and ei == 0 else '', MODEL[mi] if ei == 0 else '', EST[ei]] +
                            [ci(cell(primary[di,mi,:,ei,bi])) for bi in range(len(PATHS))])
        if di < len(meta)-1:
            rows.append(None)
    tex_table('primary', 'lllrrr', r'Data & Model & Estimator & Low & Medium & High', rows)
    tex_table('predictive', 'lrrrrrrrr', r'Data & Rows & Train & Test & Raw/enc. & Pos. (\%) & LR & MLP & GBT', fits)
    table_csv('fit', ['dataset','model','n','n_train','n_test','d','encoded_d','positive','auc','accuracy','fit_s','iterations'], fitcsv)
    budget = []
    for di, m in enumerate(meta):
        d, b = m['d'], m['B']
        budget.append([DSET[di], d, *[f'{b*(p*(d-1)+2):,}' for p in PATHS], f'{b*2**d:,}'])
    tex_table('budget', 'lrrrrr', r'Data & $d$ & Low & Medium & High & Exact', budget)

    timing, comp, csv_rows, sensitivity, status = [], [], [], [], defaultdict(int)
    pairdata = np.zeros((*primary.shape, 2))  # agreeing, agreeing and wrong
    gates = np.zeros((*joint.shape[:4], nr), dtype=bool)
    for di, z in enumerate(raw):
        codes = reason(z['est'])
        # Each distinct run pair estimates independent agreement. Count in a
        # vectorized triangular sum, not as independent observations in CIs.
        i, j = np.triu_indices(nr, k=1)
        eq = codes[..., i] == codes[..., j]
        wrong = np.logical_not(hit[di][..., i])
        pairdata[di] = np.stack((eq.mean(-1), (eq & wrong).mean(-1)), axis=-1)
        hcode = reason(z['halves'])
        gates[di] = hcode[..., 0, :] == hcode[..., 1, :]
    for di, mi, ei, bi in estim:
        key = (di, mi, slice(None), ei, bi)
        hs, ms, js = [cell(a[key].mean(-1)) for a in (hit, magnitude, joint)]
        merror = np.median(error[key])
        p_eq, p_wrong_eq = pairdata[key].T
        eq = cell(p_eq)
        ww = summarize(np.divide(p_wrong_eq, p_eq, where=p_eq > 0, out=np.zeros_like(p_eq))[None, :], p_eq[None, :])
        t = raw[di]['timing'][mi,:,ei,bi,:]
        tm, tp = np.nanquantile(t, [.5, .95])
        row = labels(di, mi, ei, bi)
        d, b = meta[di]['d'], meta[di]['B']
        for target in (.8, .9, .95):
            status[bi, target, 'pass' if js[1] >= target else 'below' if js[2] < target else 'unclear'] += 1
        comp.append([DSET[di], MODEL[mi], EST[ei], PATHS[bi], ci(hs), ci(ms), fmt(merror), ci(eq), ci(ww)])
        timing.append([*row, tm, tp, t.size-np.isnan(t).sum()])
        csv_rows.append([*row, b*(PATHS[bi]*(d-1)+2), *js, *hs, *ms, merror, *eq, *ww])
        sensitivity.append([*row, *[cell((hit[key] & (error[key] <= v)).mean(-1))[0] for v in (.1,.2,.3)]])
    table_csv('cells', ['dataset','model','method','paths','rows',
                          *[f'{s}_{k}' for s in ('joint','signed_top3','magnitude') for k in ('mean','low','high')],
                          'median_error',*[f'{s}_{k}' for s in ('agree','false_confirm') for k in ('mean','low','high')]],csv_rows)
    table_csv('timing', ['dataset','model','method','paths','wall_ms_p50','wall_ms_p95','n'], timing)
    table_csv('sensitivity', ['dataset','model','method','paths','joint_tol10','joint_tol20','joint_tol30'], sensitivity)
    for bi, name in enumerate(('low', 'med', 'high')):
        tex_table(f'components_{name}', 'lllr*{5}{r}', r'Data & Model & Est. & $P$ & Signed top 3 & Vector & Med. err. & Agree & Wrong given agree',
                  [r for r in comp if r[3] == PATHS[bi]])
    tt = []
    for di, m in enumerate(meta):
        for mi, model in enumerate(MODELS):
            for ei, est in enumerate(METHODS):
                t = raw[di]['timing'][mi,:,ei,:,:]
                times = [np.nanquantile(t[:,bi,:], [.5,.95]) for bi in range(3)]
                tt.append([DSET[di], MODEL[mi], EST[ei], *[f'{a:.2f} / {b:.2f}' for a,b in times]])
    tex_table('timing', 'lllrrr', r'Data & Model & Estimator & Low & Medium & High', tt)
    tex_table('targets', 'lrrr', r'Target & Low & Medium & High',
              [[fmt(t,0)]+[' / '.join(str(status[b,t,k]) for k in ('pass','unclear','below')) for b in range(3)]
               for t in (.8,.9,.95)])
    pooled_sensitivity = []
    for ei in range(2):
        for bi in range(3):
            p = [pooled((hit[:,:,:,ei,bi] & (error[:,:,:,ei,bi]<=tol)).mean(-1)) for tol in (.1,.2,.3)]
            pooled_sensitivity.append([EST[ei],PATHS[bi],*[ci(x) for x in p]])
    tex_table('pooled_sensitivity', 'lrrrr', r'Est. & $P$ & $E\le .10$ & $E\le .20$ & $E\le .30$', pooled_sensitivity)

    ref_rows = []
    refs = raw[-1]['refs']
    ref_match = reason(refs[..., 0, :]) == reason(refs[..., 1, :])
    norm = np.maximum(np.abs(rr[-1]).sum(axis=-1), FLOOR)
    discr = np.abs(refs[...,0,:]-refs[...,1,:]).sum(axis=-1)/norm
    anchor = raw[-1]['anchor']
    ank = np.isfinite(anchor).all(-1)
    rel_anchor = np.abs(anchor-rr[-1]).sum(-1)/norm
    ank_ok = reason(np.nan_to_num(anchor)) == reason(rr[-1])
    w = [outcomes(raw[-1]['est'], refs[...,j,:])[2].mean(-1) for j in range(2)]
    shift = (np.stack(w) - primary[-1]).mean(axis=2)
    for mi in range(3):
        ref_rows.append([MODEL[mi], fmt(ref_match[mi].mean()), *map(fmt,np.quantile(discr[mi],[.5,.95])),
                         fmt(abs(shift[:,mi]).max()), f'{np.sum(ank_ok[mi]&ank[mi])}/{np.sum(ank[mi])}',
                         fmt(np.nanmax(rel_anchor[mi]))])
    tex_table('reference', 'lrrrrrr', r'Model & Half match & Med. $D$ & 95th $D$ & Max shift & Anchor match & Max anchor $D$', ref_rows)

    # Within-stratum normalized rank margins; balanced quartiles by stable rank.
    gapquart = []
    gapvalues = []
    exact_ties = 0
    for r in rr:
        ab = np.sort(np.abs(r), axis=-1)[..., ::-1]
        gap = (ab[...,2]-ab[...,3])/np.maximum(ab.sum(-1), FLOOR)
        exact_ties += int((gap <= 1e-12).sum())
        order = np.argsort(gap, axis=1, kind='stable')
        ranks = np.argsort(order, axis=1, kind='stable')
        gapquart.append(np.minimum(3, 4*ranks//nc))
        gapvalues.append(gap)
    gapquart, gapvalues = np.array(gapquart), np.array(gapvalues)
    metrics = {}
    gaprows, gaterows, gatecell = [], [], []
    for ei, name in enumerate(METHODS):
        js = primary[:,:,:,ei,-1]
        margin = [pooled(js, gapquart==q) for q in range(4)]
        gaprows.extend([[EST[ei], q+1, fmt(np.median(gapvalues[gapquart==q]),2),ci(margin[q])] for q in range(4)])
        ga = gates[:,:,:,ei,:]
        jo = joint[:,:,:,ei,-1,:]
        def screen(g, j):
            a = g.mean(-1)
            m = (g & j).mean(-1)
            bad = (~g & j).mean(-1)
            return a, m, bad
        a, m, bad = screen(ga, jo)
        safe_div = lambda n,d: np.divide(n,d,out=np.zeros_like(n),where=d>0)
        cover, sel, rej, allj = (pooled(a), pooled(safe_div(m,a), a),
                                pooled(safe_div(bad,1-a),1-a), pooled(js))
        eq, eq_wrong = np.moveaxis(pairdata[:,:,:,ei,-1,:],-1,0)
        eq_p, eq_w = pooled(eq), pooled(safe_div(eq_wrong,eq),eq)
        h = pooled(hit[:,:,:,ei,-1,:].mean(-1))
        gaterows.append([EST[ei], ci(h), ci(eq_p), ci(eq_w), ci(cover), ci(sel), ci(rej)])
        metrics[name] = dict(margin=margin, cover=cover, selected=sel, rejected=rej,
                             overall=allj, agree=eq_p, agree_wrong=eq_w, signed=h)
        for di, dset in enumerate(NAMES):
            for mi, mod in enumerate(MODELS):
                k = (di,mi)
                gatecell.append([dset,mod,name,*cell(a[k]),
                                 *summarize(safe_div(m,a)[k][None,:],a[k][None,:]),
                                 *summarize(safe_div(bad,1-a)[k][None,:],(1-a[k])[None,:])])
    tex_table('gate', 'lrrrrrr', r'Est. & Signed top 3 & Agree & Wrong given agree & Coverage & Kept joint & Rejected joint', gaterows)
    tex_table('gap', 'lrrr', r'Est. & Quartile & Median gap (\%) & Joint success', gaprows)
    table_csv('screen_cells', ['dataset','model','method',*[f'{s}_{k}' for s in ('coverage','kept_joint','rejected_joint') for k in ('mean','low','high')]],gatecell)

    colors = ('#0072B2', '#D55E00')
    plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.25,2.65), sharey=True, layout='constrained')
    for i, name in enumerate(METHODS):
        style = dict(color=colors[i], marker=('o' if i==0 else 's'), capsize=3, lw=1.2)
        mar = metrics[name]['margin']
        offs = (i-.5)*.12
        ax.plot(np.arange(1,5)+offs, [x[0] for x in mar], color=colors[i], lw=1)
        for j, v in enumerate(mar):
            errorbar(ax, j+1+offs, v, **style, label=EST[i] if j==0 else None)
        for j, k in enumerate(('overall','selected','rejected')):
            errorbar(bx, j+offs, metrics[name][k], **style)
    for a in (ax,bx):
        a.axhline(TARGET, ls='--', color='.45', lw=.8)
        a.set_ylim(0,1.02)
        a.set_yticks(np.arange(0,1.01,.2))
        a.yaxis.set_major_formatter(lambda v,_: f'{v:.0%}')
    ax.set_xticks([1,2,3,4]); ax.set_xlabel('Reference rank-gap quartile (small to large)')
    ax.set_ylabel('Joint single-run success'); ax.set_title('(a) Separation of ranks 3 and 4', loc='left')
    bx.set_xticks([0,1,2],['All', 'Halves agree', 'Halves disagree']); bx.set_xlabel('Same-budget agreement screen')
    bx.set_title('(b) Full-budget output, by screen',loc='left'); ax.legend(loc='lower right',frameon=False)
    fig.savefig(GDIR/'diagnostics.pdf'); plt.close(fig)

    delta = [pooled(primary[:,:,:,ei,-1]-primary[:,:,:,ei,0]) for ei in range(2)]
    diff = [pooled(primary[:,:,:,1,bi]-primary[:,:,:,0,bi]) for bi in range(3)]
    over = [[pooled(primary[:,:,:,ei,bi]) for bi in range(3)] for ei in range(2)]
    poolrows = [[EST[ei],ci(over[ei][0]),ci(over[ei][1]),ci(over[ei][2]),ci(delta[ei])] for ei in range(2)]
    poolrows.append(['Kernel $-$ Perm.', *[ci(a) for a in diff], '--'])
    tex_table('pooled','lrrrr',r'Est. & Low & Medium & High & High $-$ Low',poolrows)
    m = dict(PimaLogPermLow=ci(cell(primary[0,0,:,0,0])),
             GermanTreeKernelLow=ci(cell(primary[2,2,:,1,0])),
             GermanTreeKernelLowSigned=fmt(hit[2,2,:,1,0].mean()),
             GermanTreeKernelLowVector=fmt(magnitude[2,2,:,1,0].mean()),
             GermanTreePermHigh=ci(cell(primary[2,2,:,0,-1])),
             GermanTreeKernelHigh=ci(cell(primary[2,2,:,1,-1])),
             StrictHighPass=status[2,.95,'pass'],
             HighVectorFailures=int((~magnitude[..., -1, :]).sum()))
    for ei, name in enumerate(METHODS):
        pre = ('Perm','Kernel')[ei]
        for bi, budget_name in enumerate(('Low','Medium','High')):
            m[pre+budget_name] = fmt(over[ei][bi][0])
        m.update({pre+'Gain':ci(delta[ei]), pre+'GapLow':fmt(metrics[name]['margin'][0][0]),
                  pre+'GapHigh':fmt(metrics[name]['margin'][-1][0]),
                  pre+'SignedHigh':fmt(metrics[name]['signed'][0]),
                  pre+'VectorHigh':fmt(pooled(magnitude[:,:,:,ei,-1,:].mean(-1))[0]),
                  pre+'Coverage':fmt(metrics[name]['cover'][0]), pre+'Kept':fmt(metrics[name]['selected'][0]),
                  pre+'Rejected':fmt(metrics[name]['rejected'][0]), pre+'False':fmt(metrics[name]['agree_wrong'][0])})
    for bi, budget_name in enumerate(('Low','Medium','High')):
        for k,l in [('Pass','pass'),('Below','below'),('Unclear','unclear')]:
            m[budget_name+k] = status[bi,TARGET,l]
        m['Difference'+budget_name] = ci(diff[bi])
    flat_time = np.array([t[4:6] for t in timing])
    low_times = flat_time[::3,0]
    high_times = flat_time[2::3,0]
    m.update(Cases=nc, Seeds=nr, Boot=f'{NBOOT:,}', Donors=meta[0]['B'], CasesTotal=nc*len(DSET)*len(MODEL),
             EstTotal=f'{joint.size:,}', CellTotal=len(DSET)*len(MODEL)*len(METHODS),
             LowTimeMin=f'{low_times.min():.2f}', LowTimeMax=f'{low_times.max():.2f}',
             HighTimeMin=f'{high_times.min():.2f}', HighTimeMax=f'{high_times.max():.2f}',
             SlowTail=f'{flat_time[:,1].max():.2f}',
             MaxEff=f'{max(z["efficiency"].max() for z in raw):.1e}',
             RankFail=sum(int((z['ranks'] < mm['d']-1).sum()) for mm,z in zip(meta,raw)),
             FitCount=sum(z['ranks'].size for z in raw), NearTies=exact_ties,
             FloorCount=sum(int((np.abs(r).sum(-1)<FLOOR).sum()) for r in rr),
             MinRefAgree=fmt(ref_match.mean(axis=1).min()),
             MaxRefShift=fmt(abs(shift).max()), AnchorCount=int(ank.sum()), AnchorMatch=int((ank&ank_ok).sum()),
             AnchorError=fmt(np.nanmax(rel_anchor)),
             WallMinutes=f'{sum(x["wall_seconds"] for x in meta)/60:.1f}',
             CPUHours=f'{sum(z["cpu"][...,1].sum() for z in raw)/3600:.2f}',
             RefCPUHours=f'{sum(z["cpu"][...,0].sum() for z in raw)/3600:.2f}')
    (GDIR/'numbers.tex').write_text('\n'.join('\\newcommand{\\'+k+'}{'+str(v)+'}' for k,v in m.items())+'\n')
    (RDIR/'summary.json').write_text(json.dumps(dict(numbers=m, high=metrics, pooled=over, delta=delta, method_diff=diff),indent=2)+'\n')
    print(json.dumps(m, indent=2))


if __name__=='__main__':
    main()
