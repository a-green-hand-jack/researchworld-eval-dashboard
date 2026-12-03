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
plt.rcParams.update({'font.size': 8, 'axes.labelsize': 8, 'axes.titlesize': 8, 'legend.fontsize': 7, 'xtick.labelsize': 7, 'ytick.labelsize': 7,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.linewidth': 0.6, 'grid.linewidth': 0.4, 'grid.alpha': 0.4,
                     'savefig.dpi': 300, 'figure.dpi': 120})


def fig_law():
    """Fig 1: certified k vs z (standardised gap), all boards (main + seasons + subsamples), per operation."""
    o = rd('orig_all')
    o = o[(~o.board.str.contains('@')) & (o.gap > 0)].copy()
    o['sub'] = o.board.str.contains('_n\\d+_s\\d+')
    fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.5), sharey=True)
    for ax, op, ttl in zip(axs, ['drop', 'relabel', 'insert'], ['drop $k$ comparisons', 'relabel $k$ comparisons', 'insert $k$ comparisons']):
        d = o[o.op == op]
        for des, (c, m) in STYLE.items():
            dd = d[d.design == des]
            ax.scatter(dd.z_hess, dd.k_ub, s=5, c=c, marker=m, alpha=0.45, linewidths=0, label=des)
        ax.set_xscale('log'); ax.set_yscale('log'); ax.set_title(ttl); ax.set_xlabel(r'standardised gap $z_{\rm H}=\Delta/\mathrm{se}$'); ax.grid(True, which='major')
    axs[0].set_ylabel(r'certified $\bar k$ (comparisons modified)')
    axs[0].legend(frameon=False, markerscale=2, loc='upper left')
    fig.tight_layout(); fig.savefig(f'{FIG}/fig_law.pdf'); plt.close(fig)


if __name__ == '__main__':
    which = sys.argv[1:] or ['law']
    for w in which:
        globals()['fig_' + w]()
