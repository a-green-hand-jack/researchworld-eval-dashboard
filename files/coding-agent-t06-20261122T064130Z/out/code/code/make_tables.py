"""LaTeX tables from results/agg/derived_*.csv -> paper/tables/*.tex"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
AGG = os.environ.get('BT_AGG', '/work/results/agg')
OUT = os.environ.get('BT_TAB', '/work/paper/tables')
os.makedirs(OUT, exist_ok=True)
rd = lambda n: pd.read_csv(f'{AGG}/{n}.csv', keep_default_na=False, na_values=[''])

LABEL = {'arena55k': 'Arena-55k', 'arena140k': 'Arena-140k', 'webdev': 'WebDev Arena', 'arena6': 'Arena, 6 matched models', 'mtb_human': 'MT-Bench human',
         'mtb_gpt4': 'MT-Bench GPT-4', 'arena50k_human': 'Arena-50k, human', 'arena50k_Qwen2-72B-Instruct': 'Arena-50k, Qwen2-72B', 'arena50k_Meta-Llama-3-70B-Instruct': 'Arena-50k, Llama-3-70B',
         'arena50k_Athene-70B': 'Arena-50k, Athene-70B', 'arena50k_Mistral-7B-Instruct-v0.2': 'Arena-50k, Mistral-7B', 'nba_all': 'NBA 1947--2015 pooled'}


def fk(k):
    return f'{int(round(k)):,}'.replace(',', '\\,')


def fe(e):   # fraction -> percent string
    p = 100 * e
    return f'{p:.3f}' if p < 0.1 else (f'{p:.2f}' if p < 1 else f'{p:.1f}')


def write(name, s):
    open(f'{OUT}/{name}.tex', 'w').write(s)


def tab_main():
    """Table 1: top-1 event on the 12 main boards. k = certified upper bound; brackets = 2.5/97.5 percentiles over B=100 bootstrap resamples."""
    m = rd('derived_main')
    rows = []
    for _, r in m.iterrows():
        rows.append(f"{LABEL[r.board]} & {r.design} & {int(r.n):,} & {int(r.M)} & {100*r.tie:.0f} & {r.z_adj1:.1f} & {r.p_top1_change:.2f} & {int(r.n_adj_unres)}/{int(r.n_adj)} & "
                    f"{fk(r.k_drop)} [{fk(r.k_drop_lo)}, {fk(r.k_drop_hi)}] & {fe(r.eps_drop)} & {fk(r.k_relabel)} & {fk(r.k_insert)} \\\\")
    hdr = ("\\begin{tabular}{@{}llrrrrrrrrrr@{}}\\toprule\n Board & design & $n$ & $M$ & ties \\% & $z_{12}$ & $P_{\\rm lead}$ & unres. & "
           "drop $\\bar k$ [95\\% boot.] & $\\bar k/n$ \\% & relabel $\\bar k$ & insert $\\bar k$ \\\\\\midrule\n")
    write('tab_main', hdr + '\n'.join(rows).replace('{,}', ',') + '\n\\bottomrule\\end{tabular}\n')


def tab_zbucket():
    """Table 2: noise vs adversary, by standardised gap bucket (adjacent top-10 pairs of the 12 main boards)."""
    z = rd('derived_zbucket')
    rows = []
    for _, r in z.iterrows():
        rows.append(f"{r.zbucket} & {int(r.n_drop)} & {fk(r.k_med_drop)} ({fk(r.k_q25_drop)}--{fk(r.k_q75_drop)}) & {fe(r.eps_med_drop)} & {fk(r.k_med_relabel)} & {fk(r.k_med_insert)} & "
                    f"{r.swap_prob_mean:.3f} & {r.rand_drop_x1:.3f} & {r.rand_drop_x10:.3f} & {r.rand_relabel_x10:.3f} \\\\")
    hdr = ("\\begin{tabular}{@{}lrlrrrrrrr@{}}\\toprule\n $z$ bucket & cells & drop $\\bar k$ median (IQR) & $\\bar k/n$ \\% & relabel $\\bar k$ & insert $\\bar k$ & "
           "boot. swap prob. & \\multicolumn{3}{c}{random modification hits: drop $1\\times$, drop $10\\times$, relabel $10\\times$} \\\\\\midrule\n")
    write('tab_zbucket', hdr + '\n'.join(rows) + '\n\\bottomrule\\end{tabular}\n')


def tab_judge():
    """Table 3: same 49,938 Arena battles, human labels vs four LLM judges."""
    m = rd('derived_main').set_index('board'); j = rd('derived_judge').set_index('board')
    rows = []
    for b in ['arena50k_human', 'arena50k_Qwen2-72B-Instruct', 'arena50k_Meta-Llama-3-70B-Instruct', 'arena50k_Athene-70B', 'arena50k_Mistral-7B-Instruct-v0.2']:
        r = m.loc[b]
        tv = '--' if b not in j.index else f"{j.loc[b].tau_vs_human:.2f}"
        rows.append(f"{LABEL[b].replace('Arena-50k, ', '')} & {100*r.tie:.0f} & {100*r.fav:.0f} & {tv} & {r.split_tau:.2f} & {r.z_adj1:.2f} & {r.p_top1_change:.2f} & {int(r.n_adj_unres)}/{int(r.n_adj)} & {fk(r.k_drop)} & {fk(r.k_relabel)} & {fk(r.k_insert)} \\\\")
    hdr = ("\\begin{tabular}{@{}lrrrrrrrrrr@{}}\\toprule\n labels & ties \\% & fav.\\ \\% & $\\tau$ vs human & split-half $\\tau$ & $z_{12}$ & $P_{\\rm lead}$ & unres. & drop $\\bar k$ & relabel $\\bar k$ & insert $\\bar k$ \\\\\\midrule\n")
    write('tab_judge', hdr + '\n'.join(rows) + '\n\\bottomrule\\end{tabular}\n')


def tab_matched():
    """Table 4: the same six models under three designs. Full boards: bootstrap 95% interval (B=100); size-matched subsamples (n=1367, 20 random subsamples): median (IQR across subsamples)."""
    m = rd('derived_main').set_index('board'); sub = rd('derived_subsample')
    rows = []
    def full(b, name):
        r = m.loc[b]
        return (f"{name} & full board & {int(r.n):,} & {100*r.tie:.0f} & {fk(r.k_drop)} [{fk(r.k_drop_lo)}, {fk(r.k_drop_hi)}] & {fk(r.adjk_drop)} [{fk(r.adjk_drop_lo)}, {fk(r.adjk_drop_hi)}] & {100*r.adjeps_drop:.1f} & {r.z_adj1:.1f} & {int(r.n_adj_unres)}/{int(r.n_adj)} \\\\")
    rows.append(full('arena6', 'crowd (Arena)'))
    for src, name in [('mtb_human', 'expert (MT-Bench human)'), ('mtb_gpt4', 'model judge (MT-Bench GPT-4)')]:
        rows.append(full(src, name))
        s_ = sub[(sub.src == src) & (sub.nsub == 1367) & (sub.op == 'drop')].iloc[0]
        rows.append(f"{name} & subsamples & 1,367 & -- & {fk(s_.k_med)} ({fk(s_.k_q25)}--{fk(s_.k_q75)}) & {fk(s_.adjk_med)} ({fk(s_.adjk_q25)}--{fk(s_.adjk_q75)}) & {100*s_.adjeps_med:.1f} & -- & -- \\\\")
    hdr = ("\\begin{tabular}{@{}llrrrrrrr@{}}\\toprule\n design (board) & data & $n$ & ties \\% & top-1 drop $\\bar k$ & adjacent drop $\\bar k$ (median) & $\\bar k/n$ \\% & $z_{12}$ & unres. \\\\\\midrule\n")
    write('tab_matched', hdr + '\n'.join(rows) + '\n\\bottomrule\\end{tabular}\n')


def tab_variants():
    """Table 5: robustness variants, top-1 event, drop operation (k of base vs variant) and ranking agreement."""
    v = rd('derived_variants')
    rows = []
    for b in v.board.unique():
        if b.startswith('nba_') and b != 'nba_all@home' and b != 'nba_2015@home': continue
        d = v[v.board == b].set_index('op')
        bn = b.split('@')[0].replace('_', '\\_')
        rows.append(f"{bn} & {b.split('@')[1]} & {fk(d.loc['drop'].k_base)} & {fk(d.loc['drop'].k_variant)} & {fk(d.loc['relabel'].k_base)} & {fk(d.loc['relabel'].k_variant)} & {fk(d.loc['insert'].k_base)} & {fk(d.loc['insert'].k_variant)} & {d.iloc[0].tau_base_variant:.3f} \\\\")
    hdr = ("\\begin{tabular}{@{}llrrrrrrr@{}}\\toprule\n board & variant & \\multicolumn{2}{c}{drop $\\bar k$: base, variant} & \\multicolumn{2}{c}{relabel} & \\multicolumn{2}{c}{insert} & $\\tau$(base, variant) \\\\\\midrule\n")
    write('tab_variants', hdr + '\n'.join(rows) + '\n\\bottomrule\\end{tabular}\n')


def tab_cert():
    """Appendix table: where the certificate comes from."""
    o = rd('orig_all'); o = o[~o.board.str.contains('@')]
    rows = []
    for op in ['drop', 'relabel', 'insert']:
        d = o[o.op == op]
        rows.append(f"{op} & {100*(d.k_adaptive < d.k_static).mean():.1f} & {100*(~np.isfinite(d.k_static)).mean():.1f} & {100*(d.k_pair < d.k_unc).mean():.1f} & {100*(d.k_pair <= d.k_unc).mean():.1f} & {100*d.direct_frac.median():.0f} \\\\")
    hdr = ("\\begin{tabular}{@{}lrrrrr@{}}\\toprule\n operation & adaptive $<$ static (\\%) & static infinite (\\%) & pair-only $<$ unconstrained (\\%) & pair-only $\\le$ unconstrained (\\%) & median direct share (\\%) \\\\\\midrule\n")
    write('tab_cert', hdr + '\n'.join(rows) + '\n\\bottomrule\\end{tabular}\n')



def tab_advantage():
    """Appendix table: random vs optimised modifications for the top-1 event."""
    a = rd('advantage'); rows = []
    for _, r in a.iterrows():
        kmax = r.k_cert * r.max_mult_tried
        ratio = f"{fk(r.ratio)}" if np.isfinite(r.ratio) else f"$>${fk(r.max_mult_tried)}"
        rows.append(f"{LABEL[r.board]} & {r.op} & {fk(r.k_cert)} & {fk(kmax)} ({100*kmax/r.n:.1f}\\%) & {r.hit_at_max:.2f} & {ratio} \\\\")
    hdr = ("\\begin{tabular}{@{}llrrrr@{}}\\toprule\n board & op. & certified $\\bar k$ & largest random size tried (\\% of $n$) & hit fraction there & random/certified at 50\\% hits \\\\\\midrule\n")
    write('tab_advantage', hdr + '\n'.join(rows) + '\n\\bottomrule\\end{tabular}\n')


def null_tests():
    """Copy sections 2-3 of tests/out_null_synth.txt (null and synthetic checks) for the appendix."""
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'out_null_synth.txt')).read()
    body = src[src.index('== 2.'):]
    import textwrap
    lines = []
    for l in body.splitlines():
        lines += textwrap.wrap(l, 96, subsequent_indent='    ') or ['']
    open(f'{OUT}/null_tests.txt', 'w').write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    for f in sys.argv[1:] or ['main']:
        (globals().get('tab_' + f) or globals()[f])()
