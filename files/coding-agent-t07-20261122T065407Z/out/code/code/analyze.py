"""Tables, figures and in-text numbers from the aggregated metrics.
Usage: python analyze.py AGG.pkl OUTDIR   (writes figures/*.pdf, tables/*.tex, numbers.tex, summary.json)"""
import sys, os, pickle, json
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt

agg = pickle.load(open(sys.argv[1], 'rb')); OUT = sys.argv[2]
df, PT, EXTRA = agg['df'], agg['per_target'], agg['extra']
os.makedirs(f'{OUT}/figures', exist_ok=True); os.makedirs(f'{OUT}/tables', exist_ok=True)
NS = [10, 20, 50, 100, 200]
KINDS = ['random', 'family', 'top50', 'top20', 'top10', 'bottom20']
KNAME = {'random': 'random', 'family': 'family-out', 'top50': 'top 50%', 'top20': 'top 20%', 'top10': 'top 10%', 'bottom20': 'bottom 20%'}
NAME = {'srs': 'Random (SRS)', 'mean@strat': 'Stratified', 'anchor_resp': 'Anchor points', 'anchor_irt': 'Anchor-IRT',
        'pirt': 'p-IRT', 'tinyb': 'tinyBench (gp-IRT)', 'info_pirt': 'IRT-info', 'reg': 'Ridge regression',
        'cal': 'CAL', 'same': 'SAME', 'stack_diff': 'STACK', 'sac': 'SAC', 'stack_model': 'STACK (model only)', 'rms': 'RMS (matched)', 'rms_in-random': 'RMS (random-validated)', 'rms_in-top20': 'RMS (top20-validated)',
        'cal@strat': 'CAL+strat', 'same@strat': 'SAME+strat', 'stack_diff@strat': 'STACK+strat', 'sac@strat': 'SAC+strat',
        'stack_model@strat': 'STACK-model+strat', 'source_mean': 'Source mean (n=0)'}
MAIN = ['srs', 'mean@strat', 'anchor_resp', 'anchor_irt', 'pirt', 'tinyb', 'info_pirt', 'reg', 'cal', 'same', 'stack_diff', 'sac']
BENCHES = sorted(df.bench.unique())
B = 1000
rng = np.random.default_rng(12345)
NUM = {}     # macro name -> string
def num(name, val, fmt='{:.1f}'):
    NUM[name] = fmt.format(val) if not isinstance(val, str) else val

# ------------------------------------------------------------------ bootstrap machinery
# per (bench, kind): list of reps; per rep T; shared target-resample indices across methods and n (paired)
boot_idx = {}
for (b, k, r) in sorted({(a, c, d) for (a, c, d, _, _) in PT}):
    T = len(next(v for key, v in PT.items() if key[:3] == (b, k, r))['abs'])
    boot_idx[(b, k, r)] = rng.integers(0, T, size=(B, T))
reps = {}
for (b, k, r) in boot_idx: reps.setdefault((b, k), []).append(r)
def benches_of(k): return [b for b in BENCHES if (b, k) in reps]
_bp = {}
def bench_pick_of(k):
    if k not in _bp: _bp[k] = np.random.default_rng(777 + KINDS.index(k)).integers(0, len(benches_of(k)), size=(B, len(benches_of(k))))
    return _bp[k]

def boot_mae(b, k, m, n):
    """(B,) bootstrap MAE for (bench,kind,method,n): mean over reps of target-resampled MAE. Also the point value."""
    vals, pts = [], []
    for r in reps[(b, k)]:
        e = PT[(b, k, r, m, n)]['abs'].astype(np.float64)
        pts.append(e.mean()); vals.append(e[boot_idx[(b, k, r)]].mean(1))
    return np.mean(vals, 0), float(np.mean(pts))

_cache = {}
def bm(b, k, m, n):
    key = (b, k, m, n)
    if key not in _cache: _cache[key] = boot_mae(b, k, m, n)
    return _cache[key]

def summarise(k, m, n, ref='srs', kind='ratio'):
    """kind='ratio': geometric mean over benchmarks of MAE(m)/MAE(ref); 'abs': arithmetic mean MAE (pts).
    Returns point, lo, hi (95% percentile, two-level bootstrap: benchmarks x target models)."""
    BK = benches_of(k); bench_pick = bench_pick_of(k)
    boots = np.array([bm(b, k, m, n)[0] for b in BK])           # (nb,B)
    pts = np.array([bm(b, k, m, n)[1] for b in BK])
    if kind == 'abs':
        draws = np.array([boots[bench_pick[i], i].mean() for i in range(B)])
        return pts.mean() * 100, np.percentile(draws, 2.5) * 100, np.percentile(draws, 97.5) * 100
    rb = np.array([bm(b, k, ref, n)[0] for b in BK]); rp = np.array([bm(b, k, ref, n)[1] for b in BK])
    lr = np.log(boots / rb)
    draws = np.array([lr[bench_pick[i], i].mean() for i in range(B)])
    return float(np.exp(np.log(pts / rp).mean())), float(np.exp(np.percentile(draws, 2.5))), float(np.exp(np.percentile(draws, 97.5)))

def bench_ci_metric(k, m, n, col):
    """mean over benchmarks of a rank metric (mean over reps), bootstrap over benchmarks only."""
    BK = benches_of(k); bench_pick = bench_pick_of(k)
    x = df[(df.kind == k) & (df.method == m) & (df.n == n)].groupby('bench')[col].mean().reindex(BK).values
    d = np.array([x[bench_pick[i]].mean() for i in range(B)])
    return x.mean(), np.percentile(d, 2.5), np.percentile(d, 97.5)

def wins(k, m, n, ref='srs'):
    """number of benchmarks (of those present) where MAE(m) < MAE(ref)."""
    w = [bm(b, k, m, n)[1] < bm(b, k, ref, n)[1] for b in benches_of(k)]
    return int(sum(w)), len(w)

RES = {}      # (kind, method, n) -> dict
for k in KINDS:
    if k not in set(df.kind): continue
    for m in MAIN + ['rms', 'rms_in-random', 'rms_in-top20', 'stack_model', 'cal@strat', 'same@strat', 'stack_diff@strat', 'sac@strat', 'stack_model@strat']:
        for n in NS:
            if not benches_of(k): continue
            try:
                ratio = summarise(k, m, n); ab = summarise(k, m, n, kind='abs')
            except KeyError:
                continue
            sub = df[(df.kind == k) & (df.method == m) & (df.n == n)]
            RES[(k, m, n)] = dict(ratio=ratio, mae=ab, bias=sub.groupby('bench').bias.mean().mean() * 100,
                                  spearman=bench_ci_metric(k, m, n, 'spearman'), kendall=bench_ci_metric(k, m, n, 'kendall'),
                                  rmse=sub.groupby('bench').rmse.mean().mean() * 100, wins=wins(k, m, n))
# source mean (n=0) reference
SM = {}
for k in KINDS:
    x = []
    for b in benches_of(k):
        if True:
            x.append(np.mean([PT[(b, k, r, 'source_mean', 0)]['abs'].mean() for r in reps[(b, k)]]))
    if x: SM[k] = float(np.mean(x) * 100)
json.dump({f'{k}|{m}|{n}': {a: (list(map(float, v)) if isinstance(v, (tuple, list)) else float(v)) for a, v in d.items()} for (k, m, n), d in RES.items()}, open(f'{OUT}/summary.json', 'w'), indent=1)
json.dump(SM, open(f'{OUT}/source_mean_mae.json', 'w'))

# ------------------------------------------------------------------ figures
PAL = {'mean@strat': '#2a78d6', 'anchor_resp': '#eb6834', 'tinyb': '#1baf7a', 'pirt': '#eda100', 'reg': '#e87ba4',
       'cal': '#008300', 'same': '#6250d6', 'stack_diff': '#e34948'}
MK = {'mean@strat': 'o', 'anchor_resp': 's', 'tinyb': '^', 'pirt': 'v', 'reg': 'D', 'cal': 'P', 'same': 'X', 'stack_diff': '*'}
plt.rcParams.update({'font.size': 8, 'axes.titlesize': 8.5, 'axes.labelsize': 8, 'legend.fontsize': 7.5, 'xtick.labelsize': 7.5, 'ytick.labelsize': 7.5,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': '#e6e6e6', 'grid.linewidth': 0.5})
kinds_present = [k for k in KINDS if (k, 'srs', 50) in RES]

def fig_budget(fname, methods, ylabel='MAE relative to random sampling (geo. mean over benchmarks)', key='ratio', ylim=None, logy=True):
    fig, axs = plt.subplots(2, 3, figsize=(7.0, 4.3), sharex=True)
    for ax, k in zip(axs.ravel(), kinds_present):
        for m in methods:
            pts = [RES[(k, m, n)][key] for n in NS if (k, m, n) in RES]
            if len(pts) < len(NS): continue
            y = np.array([p[0] for p in pts]); lo = np.array([p[1] for p in pts]); hi = np.array([p[2] for p in pts])
            ax.plot(NS, y, color=PAL[m], marker=MK[m], ms=3.5, lw=1.2, label=NAME[m])
            ax.fill_between(NS, lo, hi, color=PAL[m], alpha=0.10, lw=0)
        ax.axhline(1.0, color='#444', ls='--', lw=0.9)
        ax.set_xscale('log'); ax.set_xticks(NS); ax.set_xticklabels(NS)
        if logy: ax.set_yscale('log'); ax.set_yticks([0.3, 0.5, 1, 2, 3]); ax.set_yticklabels(['0.3', '0.5', '1', '2', '3'])
        if ylim: ax.set_ylim(*ylim)
        ax.set_title(f'targets: {KNAME[k]}')
    for ax in axs[1]: ax.set_xlabel('budget $n$ (items)')
    for ax in axs[:, 0]: ax.set_ylabel(ylabel.split(' (')[0] if len(ylabel) > 40 else ylabel)
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc='lower center', ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.08, 1, 1)); fig.savefig(f'{OUT}/figures/{fname}.pdf'); plt.close(fig)

if kinds_present:
    fig_budget('fig_budget_ratio', ['mean@strat', 'anchor_resp', 'tinyb', 'pirt', 'reg', 'cal', 'same', 'stack_diff'], ylim=(0.25, 4.0))

    # spearman vs n
    fig, axs = plt.subplots(2, 3, figsize=(7.0, 4.3), sharex=True)
    for ax, k in zip(axs.ravel(), kinds_present):
        for m in ['srs', 'mean@strat', 'anchor_resp', 'tinyb', 'pirt', 'reg', 'cal', 'same', 'stack_diff']:
            if any((k, m, n) not in RES for n in NS): continue
            y = [RES[(k, m, n)]['spearman'][0] for n in NS]
            c = '#444' if m == 'srs' else PAL[m]
            ax.plot(NS, y, color=c, marker='.' if m == 'srs' else MK[m], ms=3.5, lw=1.2, ls='--' if m == 'srs' else '-', label=NAME[m])
        ax.set_xscale('log'); ax.set_xticks(NS); ax.set_xticklabels(NS); ax.set_title(f'targets: {KNAME[k]}')
    for ax in axs[1]: ax.set_xlabel('budget $n$ (items)')
    for ax in axs[:, 0]: ax.set_ylabel('Spearman $\\rho$ with true scores')
    h, l = axs[0, 0].get_legend_handles_labels(); fig.legend(h, l, loc='lower center', ncol=5, frameon=False, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.08, 1, 1)); fig.savefig(f'{OUT}/figures/fig_spearman.pdf'); plt.close(fig)

    # signed bias dose-response at n=50
    fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.6))
    order = [k for k in ['bottom20', 'random', 'top50', 'top20', 'top10'] if k in kinds_present]
    for m in ['srs', 'pirt', 'tinyb', 'reg', 'cal', 'same', 'stack_diff']:
        if any((k, m, 50) not in RES for k in order): continue
        c = '#444' if m == 'srs' else PAL[m]
        ax[0].plot(range(len(order)), [RES[(k, m, 50)]['bias'] for k in order], color=c, marker='.' if m == 'srs' else MK[m], ms=4, lw=1.2, ls='--' if m == 'srs' else '-', label=NAME[m])
        ax[1].plot(range(len(order)), [RES[(k, m, 50)]['ratio'][0] for k in order], color=c, marker='.' if m == 'srs' else MK[m], ms=4, lw=1.2, ls='--' if m == 'srs' else '-')
    for a in ax: a.set_xticks(range(len(order))); a.set_xticklabels([KNAME[k] for k in order], rotation=20)
    ax[0].set_ylabel('signed error (pts), mean over benchmarks'); ax[1].set_ylabel('MAE / MAE(SRS)'); ax[1].set_yscale('log')
    ax[1].set_yticks([0.5, 1, 2, 4]); ax[1].set_yticklabels(['0.5', '1', '2', '4'])
    ax[0].set_xlabel('target set (shift grows to the right of "random")'); ax[1].set_xlabel('target set')
    ax[0].legend(frameon=False, ncol=2, fontsize=6.5, loc='lower left')
    fig.tight_layout(); fig.savefig(f'{OUT}/figures/fig_shift.pdf'); plt.close(fig)

# bias vs accuracy gap scatter (continuous shift), n=50
tasks = df[(df.n == 50) & (df.method == 'srs')][['bench', 'kind', 'rep']]
gap = {}
for (b, k, r) in zip(tasks.bench, tasks.kind, tasks.rep):
    z = np.load(f'{sys.argv[3]}/{b}__{k}__{r}.npz', allow_pickle=True) if len(sys.argv) > 3 else None
    if z is not None: gap[(b, k, r)] = float(z['true'].mean() - z['src_mean_acc'])
if gap:
    fig, ax = plt.subplots(1, 3, figsize=(7.0, 2.4), sharex=True)
    for a, m in zip(ax, ['pirt', 'cal', 'stack_diff']):
        sub = df[(df.n == 50) & (df.method == m)]
        x = [gap[(b, k, r)] * 100 for b, k, r in zip(sub.bench, sub.kind, sub.rep)]; y = sub.bias.values * 100
        cols = {'random': '#999', 'family': '#999', 'top50': '#2a78d6', 'top20': '#eb6834', 'top10': '#e34948', 'bottom20': '#6250d6'}
        for k in KINDS:
            mk = (sub.kind == k).values
            if mk.any(): a.scatter(np.array(x)[mk], y[mk], s=7, color=cols[k], label=KNAME[k], lw=0)
        a.axhline(0, color='#444', lw=0.7); a.set_title(NAME[m]); a.set_xlabel('target mean acc. $-$ source mean acc. (pts)')
    ax[0].set_ylabel('signed error (pts), $n=50$'); ax[0].legend(frameon=False, fontsize=6, ncol=2, loc='lower left')
    fig.tight_layout(); fig.savefig(f'{OUT}/figures/fig_gap_scatter.pdf'); plt.close(fig)
    json.dump({f'{b}|{k}|{r}': v for (b, k, r), v in gap.items()}, open(f'{OUT}/gap.json', 'w'))

# ------------------------------------------------------------------ tables
def fmt_ci(t, d=2): return f'{t[0]:.{d}f} [{t[1]:.{d}f}, {t[2]:.{d}f}]'
def main_table(n, fname, key='mae'):
    cols = [k for k in KINDS if k in kinds_present]
    lines = [r'\begin{tabular}{l' + 'r' * len(cols) + '}', r'\toprule', 'Method & ' + ' & '.join(KNAME[k] for k in cols) + r' \\', r'\midrule']
    for m in MAIN:
        row = []
        for k in cols:
            r = RES.get((k, m, n))
            if r is None: row.append('--'); continue
            v = r['mae'][0]
            best = min(RES[(k, mm, n)]['mae'][0] for mm in MAIN if (k, mm, n) in RES)
            s = f'{v:.2f}'
            row.append(r'\textbf{' + s + '}' if abs(v - best) < 1e-9 else s)
        lines.append(NAME[m] + ' & ' + ' & '.join(row) + r' \\')
    lines += [r'\midrule', 'Source mean ($n{=}0$) & ' + ' & '.join(f'{SM[k]:.2f}' if k in SM else '--' for k in cols) + r' \\', r'\bottomrule', r'\end{tabular}']
    open(f'{OUT}/tables/{fname}.tex', 'w').write('\n'.join(lines) + '\n')
def ratio_table(n, fname):
    cols = [k for k in KINDS if k in kinds_present]
    lines = [r'\begin{tabular}{l' + 'r' * len(cols) + '}', r'\toprule', 'Method & ' + ' & '.join(KNAME[k] for k in cols) + r' \\', r'\midrule']
    for m in MAIN:
        if m == 'srs': continue
        row = []
        for k in cols:
            r = RES.get((k, m, n))
            if r is None: row.append('--'); continue
            t = r['ratio']; s = f'{t[0]:.2f} [{t[1]:.2f}, {t[2]:.2f}]'
            if t[2] < 1: s = r'\textbf{' + s + '}'
            row.append(s)
        lines.append(NAME[m] + ' & ' + ' & '.join(row) + r' \\')
    lines += [r'\bottomrule', r'\end{tabular}']
    open(f'{OUT}/tables/{fname}.tex', 'w').write('\n'.join(lines) + '\n')
if kinds_present:
    for n in NS:
        main_table(n, f'mae_n{n}'); ratio_table(n, f'ratio_n{n}')
    # rank table n=50
    cols = kinds_present
    for n in [20, 50]:
        lines = [r'\begin{tabular}{l' + 'r' * len(cols) + '}', r'\toprule', 'Method & ' + ' & '.join(KNAME[k] for k in cols) + r' \\', r'\midrule']
        for m in MAIN:
            vals = [RES.get((k, m, n)) for k in cols]
            lines.append(NAME[m] + ' & ' + ' & '.join(('--' if v is None else f'{v["spearman"][0]:.2f}') for v in vals) + r' \\')
        lines += [r'\bottomrule', r'\end{tabular}']
        open(f'{OUT}/tables/spearman_n{n}.tex', 'w').write('\n'.join(lines) + '\n')
        lines = [l.replace('spearman', 'kendall') for l in lines]
        lines = [r'\begin{tabular}{l' + 'r' * len(cols) + '}', r'\toprule', 'Method & ' + ' & '.join(KNAME[k] for k in cols) + r' \\', r'\midrule']
        for m in MAIN:
            vals = [RES.get((k, m, n)) for k in cols]
            lines.append(NAME[m] + ' & ' + ' & '.join(('--' if v is None else f'{v["kendall"][0]:.2f}') for v in vals) + r' \\')
        lines += [r'\bottomrule', r'\end{tabular}']
        open(f'{OUT}/tables/kendall_n{n}.tex', 'w').write('\n'.join(lines) + '\n')
    # ablation table: design and variants at n=50, ratio vs SRS
    abl = ['mean@strat', 'cal', 'cal@strat', 'same', 'same@strat', 'stack_model', 'stack_diff', 'stack_diff@strat', 'sac', 'sac@strat']
    cols = kinds_present
    lines = [r'\begin{tabular}{l' + 'r' * len(cols) + '}', r'\toprule', 'Variant & ' + ' & '.join(KNAME[k] for k in cols) + r' \\', r'\midrule']
    for m in abl:
        row = []
        for k in cols:
            r = RES.get((k, m, 50)); row.append('--' if r is None else f'{r["ratio"][0]:.2f}')
        lines.append(NAME[m] + ' & ' + ' & '.join(row) + r' \\')
    lines += [r'\bottomrule', r'\end{tabular}']
    open(f'{OUT}/tables/ablation_n50.tex', 'w').write('\n'.join(lines) + '\n')
    # per-benchmark table (n=50): MAE of SRS and ratios of selected methods, kinds random & top20
    for k in ['random', 'top20']:
        if k not in kinds_present: continue
        sel = ['mean@strat', 'tinyb', 'pirt', 'reg', 'cal', 'same', 'stack_diff']
        lines = [r'\begin{tabular}{l' + 'r' * (len(sel) + 1) + '}', r'\toprule', 'Benchmark & SRS MAE & ' + ' & '.join(NAME[m] for m in sel) + r' \\', r'\midrule']
        for b in benches_of(k):
            s0 = bm(b, k, 'srs', 50)[1]
            row = [f'{100 * s0:.2f}'] + [f'{bm(b, k, m, 50)[1] / s0:.2f}' for m in sel]
            lines.append(b.replace('_', r'\_') + ' & ' + ' & '.join(row) + r' \\')
        lines += [r'\bottomrule', r'\end{tabular}']
        open(f'{OUT}/tables/perbench_{k}_n50.tex', 'w').write('\n'.join(lines) + '\n')

# extras: sac choice frequencies, same kappa, tinyb lambda
ex = pd.DataFrame([e for e in EXTRA if e['what'] != 'sac_choice'])
if len(ex):
    print(ex.groupby(['what', 'kind', 'n']).val.mean().unstack('n').round(3).to_string())
sc = [e for e in EXTRA if e['what'] == 'sac_choice']
if sc:
    rows = {}
    for e in sc:
        if e['n'] == 50: rows.setdefault(e['kind'], []).append(e['val'])
    ch = {k: np.mean(v, 0) for k, v in rows.items()}
    lines = [r'\begin{tabular}{lrrrr}', r'\toprule', 'Targets & SAME & CAL & STACK & SRS \\\\', r'\midrule']
    for k in KINDS:
        if k in ch: lines.append(KNAME[k] + ' & ' + ' & '.join(f'{100 * v:.0f}\\%' for v in ch[k]) + r' \\')
    lines += [r'\bottomrule', r'\end{tabular}']
    open(f'{OUT}/tables/sac_choice_n50.tex', 'w').write('\n'.join(lines) + '\n')
    json.dump({k: list(map(float, v)) for k, v in ch.items()}, open(f'{OUT}/sac_choice.json', 'w'))
json.dump({'wins': {f'{k}|{m}|{n}': v['wins'] for (k, m, n), v in RES.items()}}, open(f'{OUT}/wins.json', 'w'))
print('analysis written;', len(RES), 'summary cells; kinds', kinds_present)
