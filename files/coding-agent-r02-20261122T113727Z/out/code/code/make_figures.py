"""Figures for the paper. Usage: python make_figures.py <results_dir> <figdir>"""
import sys, os, json
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy import stats
rd, fd = sys.argv[1], sys.argv[2]; os.makedirs(fd, exist_ok=True)
INK, INK2, GRID, SURF = '#0b0b0b', '#52514e', '#e4e3df', '#fcfcfb'
COL = dict(euc='#2a78d6', l1='#eb6834', hel='#1baf7a', kl='#e87ba4', ait='#6250d6')
MK = dict(euc='o', l1='s', hel='^', kl='D', ait='v')
FAM = dict(ln='logistic-normal', dir='Dirichlet', eucp='proj. Euclidean')
KINDS = ['euc', 'l1', 'hel', 'kl', 'ait']
plt.rcParams.update({'font.size': 8, 'axes.edgecolor': INK2, 'axes.labelcolor': INK, 'xtick.color': INK2, 'ytick.color': INK2, 'text.color': INK,
                     'axes.facecolor': SURF, 'figure.facecolor': 'white', 'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.5,
                     'axes.spines.top': False, 'axes.spines.right': False, 'legend.frameon': False, 'lines.linewidth': 1.2, 'lines.markersize': 4.5})
def tci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]; n = len(x)
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(n); h = stats.t.ppf(0.975, n - 1) * se
    return m, h
def save(fig, name):
    fig.savefig(f'{fd}/{name}.pdf', bbox_inches='tight'); fig.savefig(f'{fd}/{name}.png', dpi=200, bbox_inches='tight'); plt.close(fig)

# ---------------------------------------------------------------- Fig 1: validity law and evaluation artefacts
def fig1():
    fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.3))
    p2 = f'{rd}/e2_beta.csv'; p1 = f'{rd}/e2_beta_run1_test20k.csv'
    n, a = 100, 0.1; k = int(np.ceil((n + 1) * (1 - a))); l = n + 1 - k
    if os.path.exists(p2):
        d = pd.read_csv(p2); g = d[(d.n == n) & (d.alpha == a) & (d.noise == 'ln')]
        xs = np.linspace(0.75, 1, 400)
        for m, gg in g.groupby('method'):
            v = np.sort(gg['cov'].values); ax[0].step(v, np.arange(1, len(v) + 1) / len(v), color='#2a78d6', alpha=0.35, lw=0.8)
        ax[0].plot(xs, stats.beta.cdf(xs, k, l), color=INK, lw=1.4, label=f'Beta({k},{l})')
        ax[0].plot([], [], color='#2a78d6', alpha=0.6, label='12 conformal variants')
        ax[0].set_xlabel('realised coverage given calibration set'); ax[0].set_ylabel('CDF over 1000 draws'); ax[0].set_title(f'$n={n},\\alpha={a}$, logistic-normal', fontsize=8); ax[0].legend(loc='lower right')
    # (b) z-scores run1 vs run2
    zs = {}
    for lab, pth in (('20k test pts', p1), ('3M test pts', p2)):
        if not os.path.exists(pth): continue
        d = pd.read_csv(pth); z = []
        for (noise, n_, a_, m), gg in d.groupby(['noise', 'n', 'alpha', 'method']):
            k_ = int(np.ceil((n_ + 1) * (1 - a_))); l_ = n_ + 1 - k_
            if l_ <= 0: continue
            sd = np.sqrt(k_ * l_ / ((n_ + 1) ** 2 * (n_ + 2)) / len(gg)); z.append((gg['cov'].mean() - k_ / (n_ + 1)) / sd)
        zs[lab] = np.array(z)
    for i, (lab, z) in enumerate(zs.items()):
        ax[1].scatter(np.full(len(z), i) + np.random.default_rng(0).uniform(-.25, .25, len(z)), z, s=5, color=['#eb6834', '#2a78d6'][i], alpha=0.6)
    ax[1].axhline(3, color=INK2, lw=0.7, ls=':'); ax[1].axhline(-3, color=INK2, lw=0.7, ls=':')
    ax[1].set_xticks(range(len(zs))); ax[1].set_xticklabels(list(zs.keys())); ax[1].set_ylabel('$z$: mean realised cov. vs theory'); ax[1].set_title('fixed test set size', fontsize=8)
    p3 = f'{rd}/e3_wsc.csv'
    if os.path.exists(p3):
        d = pd.read_csv(p3)
        for p_, c, mk in ((1, '#2a78d6', 'o'), (5, '#eb6834', 's')):
            t = d[d.p == p_].groupby('n_test')['wsc'].mean()
            ax[2].plot(t.index, 0.9 - t.values, marker=mk, color=c, label=f'$p={p_}$')
        ax[2].set_xscale('log'); ax[2].set_xlabel('test-set size'); ax[2].set_ylabel('WSC deficit vs 0.9'); ax[2].set_title('WSC of perfectly calibrated indicators', fontsize=8); ax[2].legend()
    fig.tight_layout(); save(fig, 'fig1_validity')

# ---------------------------------------------------------------- Fig 2: conditional coverage raw vs normalised (het=1)
def fig2(df):
    fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.3), sharey=True)
    d = df[df.het == 1]
    for j, fam in enumerate(['ln', 'dir', 'eucp']):
        for kind in ('euc', 'ait'):
            for suf, ls, mfc in (('', '-', None), ('-n', '--', 'white')):
                g = d[(d.noise == fam) & (d.method == kind + suf)]
                m = [g[f'cov_x1_{i}'].mean() for i in range(3)]
                ax[j].plot([0, 1, 2], m, ls=ls, color=COL[kind], marker=MK[kind], mfc=mfc or COL[kind], label=f'{kind}{suf}')
        ax[j].axhline(0.9, color=INK2, lw=0.7, ls=':'); ax[j].set_xticks([0, 1, 2]); ax[j].set_xticklabels(['low $x_1$', 'mid', 'high $x_1$'])
        ax[j].set_title(FAM[fam], fontsize=8)
    ax[0].set_ylabel('coverage (mean over cells, reps)'); ax[0].legend(ncol=1, fontsize=7, loc='lower left')
    fig.tight_layout(); save(fig, 'fig2_conditional')

# ---------------------------------------------------------------- Fig 3: efficiency of raw geometries relative to best in cell (het=0)
def fig3(df):
    fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.4), sharey=True)
    d = df[(df.het == 0) & df.method.isin(KINDS)]
    for j, (fam, pr) in enumerate([('ln', 'ilr'), ('dir', 'ce'), ('eucp', 'ce')]):
        g = d[(d.noise == fam) & (d.pred == pr)]
        cm = g.groupby(['D', 'world', 'method'])['log10mass'].mean().unstack()
        rel = cm.sub(cm.min(1), axis=0)
        for i, k in enumerate(KINDS):
            ax[j].scatter(np.full(len(rel), i) + np.linspace(-.15, .15, len(rel)), rel[k], color=COL[k], marker=MK[k], s=14, zorder=3)
            ax[j].plot([i - .25, i + .25], [rel[k].mean()] * 2, color=INK, lw=1.2, zorder=4)
        ax[j].set_xticks(range(5)); ax[j].set_xticklabels(KINDS); ax[j].set_title(f'{FAM[fam]}, {pr} predictor', fontsize=8)
    ax[0].set_ylabel('$\\log_{10}$ mass minus best in cell'); fig.tight_layout(); save(fig, 'fig3_efficiency')

# ---------------------------------------------------------------- Fig 4: mass vs Lebesgue size (D=3)
def fig4(df):
    d = df[(df.D == 3) & df.log10leb.notna() & (df.het == 0) & df.method.isin(KINDS + [k + '-n' for k in KINDS])]
    fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.4))
    for j, fam in enumerate(['ln', 'dir', 'eucp']):
        g = d[d.noise == fam].groupby('method')[['log10mass', 'log10leb']].mean()
        for m, r in g.iterrows():
            kind = m.replace('-n', '')
            ax[j].scatter(r.log10mass, r.log10leb, color=COL[kind], marker=MK[kind], s=22, facecolor='white' if m.endswith('-n') else COL[kind], zorder=3)
        lo, hi = min(g.min()), max(g.max()); ax[j].plot([lo, hi], [lo, hi], color=INK2, lw=0.6, ls=':')
        ax[j].set_xlabel('$\\log_{10}$ mass of marginal law'); ax[j].set_title(FAM[fam], fontsize=8)
    ax[0].set_ylabel('$\\log_{10}$ Lebesgue fraction')
    h = [plt.Line2D([], [], color=COL[k], marker=MK[k], ls='', label=k) for k in KINDS] + [plt.Line2D([], [], color=INK2, marker='o', mfc='white', ls='', label='normalised')]
    ax[2].legend(handles=h, fontsize=6.5, ncol=2, loc='lower right'); fig.tight_layout(); save(fig, 'fig4_measures')

# ---------------------------------------------------------------- Fig 5: covariate shift
def fig5():
    p = f'{rd}/analysis/e4_table.csv'
    if not os.path.exists(p): return
    t = pd.read_csv(p); fig, ax = plt.subplots(2, 3, figsize=(7.2, 3.8), sharey=True)
    for i, het in enumerate((1, 0)):
        for j, fam in enumerate(['ln', 'dir', 'eucp']):
            for (m, sch), st in (( ('euc', 'unweighted'), ('-', 'o')), (('euc', 'weighted'), ('-', 'o')), (('ait', 'unweighted'), ('-', 'v')), (('euc-n', 'unweighted'), ('--', 'o'))):
                g = t[(t.noise == fam) & (t.het == het) & (t.method == m) & (t.scheme == sch)].sort_values('tau')
                col = COL[m.replace('-n', '')]
                ax[i, j].errorbar(g.tau, g['cov'], yerr=1.96 * g.se, color=col, ls='--' if m.endswith('-n') else '-', marker=st[1], mfc='white' if (sch == 'weighted' or m.endswith('-n')) else col, capsize=1.5, label=f'{m} {sch}')
            ax[i, j].axhline(0.9, color=INK2, lw=0.7, ls=':'); ax[i, j].set_title(f'{FAM[fam]}, {"het." if het else "homosc."}', fontsize=8)
            if i == 1: ax[i, j].set_xlabel('shift $\\tau$')
        ax[i, 0].set_ylabel('coverage on shifted test')
    ax[0, 0].legend(fontsize=6, loc='lower left'); fig.tight_layout(); save(fig, 'fig5_shift')

# ---------------------------------------------------------------- Fig 6: real data
def fig6():
    p = f'{rd}/analysis/e7_table.csv'
    if not os.path.exists(p): return
    t = pd.read_csv(p); t = t[t.alpha == 0.1].set_index('method')
    fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.5))
    meths = KINDS + [k + '-n' for k in KINDS] + ['euc-m', 'ait-m', 'ait4', 'ait2']
    for i, m in enumerate(meths):
        kind = m.split('-')[0].rstrip('42') if m.startswith('ait') else m.split('-')[0]
        kind = 'ait' if m.startswith('ait') else kind
        hollow = m.endswith('-n') or m.endswith('-m')
        ax[0].errorbar(i, t.loc[m, 'cov'], yerr=1.96 * t.loc[m, 'cov_sd'], color=COL[kind], marker=MK[kind], mfc='white' if hollow else COL[kind], capsize=1.5)
        ax[1].plot([i, i], [t.loc[m, 'cov_cf_0'], t.loc[m, 'cov_cf_2']], color=COL[kind], lw=1)
        ax[1].scatter([i], [t.loc[m, 'cov_cf_0']], color=COL[kind], marker=MK[kind], s=14, facecolor=COL[kind]); ax[1].scatter([i], [t.loc[m, 'cov_cf_2']], color=COL[kind], marker=MK[kind], s=14, facecolor='white')
        ax[2].scatter([i], [t.loc[m, 'log10mass']], color=COL[kind], marker=MK[kind], s=18, facecolor='white' if hollow else COL[kind])
    for a_ in ax: a_.set_xticks(range(len(meths))); a_.set_xticklabels(meths, rotation=90, fontsize=6)
    ax[0].axhline(0.9, color=INK2, lw=0.7, ls=':'); ax[0].set_title('marginal coverage ($\\pm$ 1.96 sd over splits)', fontsize=7.5)
    ax[1].axhline(0.9, color=INK2, lw=0.7, ls=':'); ax[1].set_title('coverage, lowest (filled) / highest (open)\nconfidence tercile', fontsize=7.5)
    ax[2].set_title('$\\log_{10}$ mass of reference outcomes', fontsize=7.5)
    fig.tight_layout(); save(fig, 'fig6_real')

if __name__ == '__main__':
    fig1()
    p = f'{rd}/e1_synth.csv'
    if os.path.exists(p):
        from e1io import load_e1; df = load_e1(p); fig2(df); fig3(df); fig4(df)
    fig5(); fig6()
