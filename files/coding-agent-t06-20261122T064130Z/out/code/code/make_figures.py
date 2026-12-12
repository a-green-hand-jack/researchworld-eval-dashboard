"""Figures for the paper. Reads results/agg/*.csv (and derived_*.csv). usage: python make_figures.py [fig1 fig2 ...]"""
import os, sys
import numpy as np, pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aggregate import design_of, MAIN

AGG = os.environ.get('BT_AGG', '/work/results/agg')
FIG = os.environ.get('BT_FIG', '/work/paper/figs')
os.makedirs(FIG, exist_ok=True)
rd = lambda n: pd.read_csv(f'{AGG}/{n}.csv', keep_default_na=False, na_values=[''])

# Okabe-Ito colour-blind-safe hues + marker shape as secondary encoding
STYLE = {'crowd': ('#0072B2', 'o'), 'expert': ('#D55E00', 's'), 'model judge': ('#009E73', '^'), 'sports': ('#CC79A7', 'D')}
plt.rcParams.update({'font.size': 7, 'axes.labelsize': 7, 'axes.titlesize': 7, 'legend.fontsize': 6.5, 'xtick.labelsize': 6.5, 'ytick.labelsize': 6.5,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.linewidth': 0.6, 'grid.linewidth': 0.4, 'grid.alpha': 0.4,
                     'savefig.dpi': 300, 'figure.dpi': 120})


def fig_law():
    """Fig 1: certified k vs the first-order prediction Delta/(ell_op se^2) with one pooled leverage per operation (derived_law.csv)."""
    o = rd('orig_all'); law = rd('derived_law').set_index('op')
    o = o[(~o.board.str.contains('@')) & (o.gap > 1e-6)].copy()
    fig, axs = plt.subplots(1, 3, figsize=(5.5, 2.6), sharey=True, sharex=True)
    for ax, op, ttl in zip(axs, ['drop', 'relabel', 'insert'], ['drop $k$', 'relabel $k$', 'insert $k$']):
        d = o[o.op == op]
        ell = law.loc[op, 'lev_median']
        pred = d.gap / (ell * d.se_hess ** 2)
        low = (d.gap / d.se_hess ** 2) < 4.0
        ax.scatter(pred[low], d.k_ub[low], s=4, c='0.7', marker='.', linewidths=0, label=r'$\Delta/\mathrm{se}^2<4$ (not fitted)')
        for des, (c, m) in STYLE.items():
            dd = d[(d.design == des) & ~low]
            ax.scatter(pred[dd.index], dd.k_ub, s=5, c=c, marker=m, alpha=0.4, linewidths=0, label=des)
        lim = [0.7, 3000]
        ax.plot(lim, lim, color='k', lw=0.6); ax.plot(lim, [x / 1.5 for x in lim], color='k', lw=0.4, ls=':'); ax.plot(lim, [x * 1.5 for x in lim], color='k', lw=0.4, ls=':')
        ax.set_xscale('log'); ax.set_yscale('log'); ax.set_xlim(lim); ax.set_ylim(lim)
        ax.set_title(f'{ttl}\n($\\ell={ell:.2f}$)'); ax.set_xlabel(r'prediction $\Delta/(\ell\,\mathrm{se}^2)$'); ax.grid(True, which='major')
    axs[0].set_ylabel(r'certified $\bar k$ (comparisons modified)')
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc='lower center', ncol=5, frameon=False, markerscale=2.2, fontsize=6.5, bbox_to_anchor=(0.5, -0.01))
    fig.tight_layout(rect=(0, 0.08, 1, 1)); fig.savefig(f'{FIG}/fig_law.pdf'); plt.close(fig)


def _board_adj_summary(op='drop'):
    """per board: median over its adjacent events of k and eps (certified, original data)."""
    o = rd('orig_all')
    o = o[(o.op == op) & o.event.str.startswith('adj') & ~o.board.str.contains('@')]
    g = o.groupby('board').agg(k=('k_ub', 'median'), eps=('eps', 'median'), n=('n', 'first'), design=('design', 'first')).reset_index()
    return g


def fig_scaling():
    """Fig 2: typical adjacent-swap budget (median over the board's top-10 adjacent pairs, drop operation) vs the number of comparisons n."""
    g = _board_adj_summary('drop')
    sub = g[g.board.str.contains(r'_n\d+_s\d+')].copy()
    sub['src'] = sub.board.str.extract(r'^(.*)_n\d+_s\d+')[0]
    full = g[~g.board.str.contains(r'_n\d+_s\d+')]
    seasons = full[full.board.str.match(r'^nba_\d{4}$')]
    main = full[~full.board.str.match(r'^nba_\d{4}$')]
    sublab = {'arena55k': 'Arena-55k random subsamples (median, IQR over 20)', 'mtb_human': 'MT-Bench human subsamples', 'mtb_gpt4': 'MT-Bench GPT-4 subsamples'}
    fig, axs = plt.subplots(1, 2, figsize=(5.5, 4.2))
    for ax, col, yl in zip(axs, ['k', 'eps'], [r'median certified $\bar k$ (drop)', r'median $\bar k/n$ (drop)']):
        for des, (c, m) in STYLE.items():
            d = seasons[seasons.design == des]
            ax.scatter(d.n, d[col], s=7, c=c, marker=m, alpha=0.35, linewidths=0, label='NBA single seasons' if des == 'sports' else None)
            d = main[main.design == des]
            ax.scatter(d.n, d[col], s=28, c=c, marker=m, edgecolors='k', linewidths=0.5, label=f'full boards: {des}', zorder=3)
        for src, mk in [('arena55k', 'crowd'), ('mtb_human', 'expert'), ('mtb_gpt4', 'model judge')]:
            d = sub[sub.src == src].groupby('n')[col].agg(['median', lambda x: x.quantile(.25), lambda x: x.quantile(.75)])
            d.columns = ['med', 'q25', 'q75']
            if len(d) == 0: continue
            c, m = STYLE[mk]
            ax.errorbar(d.index, d.med, yerr=[d.med - d.q25, d.q75 - d.med], fmt=m, mfc='none', mec=c, ecolor=c, ms=5, lw=0.8, capsize=1.5, zorder=2, label=sublab[src])
        xs = np.array([1.5e2, 2e5])
        ref = {'k': (xs, 0.015 * xs ** 0.5), 'eps': (xs, 0.015 * xs ** -0.5)}[col]
        ax.plot(*ref, color='0.5', lw=0.6, ls='--', label=r"reference slope $\pm1/2$ ($+$ left, $-$ right)")
        ax.set_xscale('log'); ax.set_yscale('log'); ax.set_xlabel('comparisons $n$'); ax.set_ylabel(yl); ax.grid(True, which='major')
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc='lower center', ncol=2, frameon=False, fontsize=6.5, bbox_to_anchor=(0.5, -0.01))
    fig.tight_layout(rect=(0, 0.27, 1, 1)); fig.savefig(f'{FIG}/fig_scaling.pdf'); plt.close(fig)


if __name__ == '__main__':
    which = sys.argv[1:] or ['law']
    for w in which:
        globals()['fig_' + w]()
