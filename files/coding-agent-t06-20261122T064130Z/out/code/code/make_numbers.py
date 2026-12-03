"""Write paper/numbers.tex: every in-text number as a LaTeX macro computed from results/agg/*.csv (no hand-typed numbers)."""
import os, sys, re
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aggregate import MAIN, OPS

AGG = os.environ.get('BT_AGG', '/work/results/agg')
PAPER = os.environ.get('BT_PAPER', '/work/paper')
rd = lambda n: pd.read_csv(f'{AGG}/{n}.csv', keep_default_na=False, na_values=[''])
N = {}


def put(name, val, fmt='{:.0f}'):
    assert re.fullmatch(r'[A-Za-z]+', name), name
    if isinstance(val, (float, np.floating)) and not np.isfinite(val):
        raise ValueError(f'non-finite value for {name}')
    N[name] = fmt.format(val)


def pc(x, d=1):   # fraction -> percent number
    return f'{100 * x:.{d}f}'


def thousands(x):
    return f'{int(round(x)):,}'.replace(',', '{,}')


def main():
    m = rd('derived_main').set_index('board'); law = rd('derived_law').set_index('op'); dec = rd('derived_decomp').set_index('op')
    orig = rd('orig_all'); bs = rd('board_stats')
    # ---------------------------------------------------------------- scope counts
    put('nMainBoards', len(m)); put('nBoardsTotal', orig.board.nunique())
    put('nSeasons', orig.board.str.match(r'^nba_\d{4}$').sum() // (3 * 13) if False else orig[orig.board.str.match(r'^nba_\d{4}$')].board.nunique())
    put('nSubsample', orig[orig.board.str.contains(r'_n\d+_s\d+')].board.nunique())
    put('nVariants', orig[orig.board.str.contains('@')].board.nunique())
    put('nCellsOrig', len(orig))
    # ---------------------------------------------------------------- Table 1 / top-1
    for op in OPS:
        put(f'leadKmin{op}', m[f'k_{op}'].min()); put(f'leadKmax{op}', m[f'k_{op}'].max())
        put(f'leadEpsMin{op}', 100 * (m[f'k_{op}'] / m.n).min(), '{:.3f}'); put(f'leadEpsMax{op}', 100 * (m[f'k_{op}'] / m.n).max(), '{:.1f}')
    # ratios relabel/drop and insert/drop of top-1 budgets
    put('relOverDropMed', (m.k_relabel / m.k_drop).median(), '{:.2f}'); put('insOverDropMed', (m.k_insert / m.k_drop).median(), '{:.2f}')
    for b, short in [('arena55k', 'ArenaA'), ('arena140k', 'ArenaB'), ('webdev', 'Webdev'), ('arena6', 'ArenaSix'), ('mtb_human', 'MtbHuman'), ('mtb_gpt4', 'MtbGpt'), ('nba_all', 'NbaAll'),
                     ('arena50k_human', 'ArenaFifty')]:
        r = m.loc[b]
        put(f'k{short}', r.k_drop); put(f'eps{short}', 100 * r.eps_drop, '{:.3f}' if r.eps_drop < 0.001 else '{:.2f}')
        put(f'kRel{short}', r.k_relabel); put(f'kIns{short}', r.k_insert)
        put(f'z{short}', r.z_adj1, '{:.1f}'); put(f'plead{short}', r.p_top1_change, '{:.2f}')
        put(f'n{short}', thousands(r.n), '{}')
        put(f'kLo{short}', r.k_drop_lo); put(f'kHi{short}', r.k_drop_hi)
    put('nLeadResolved', int((m.z_adj1 >= 2).sum())); put('nLeadUnresolved', int((m.z_adj1 < 2).sum()))
    ur = m[m.z_adj1 >= 2]
    put('resEpsMin', 100 * ur.eps_drop.min(), '{:.3f}'); put('resEpsMax', 100 * ur.eps_drop.max(), '{:.1f}')
    put('resKmin', ur.k_drop.min()); put('resKmax', ur.k_drop.max())
    put('unresShareAdj', m.n_adj_unres.sum() / m.n_adj.sum() * 100, '{:.0f}')
    big = m[m.n >= 10000]
    put('nBigBoards', len(big)); put('bigBoardsUnres', int(big.n_adj_unres.sum())); put('bigBoardsAdj', int(big.n_adj.sum()))
    # ---------------------------------------------------------------- law
    for op in OPS:
        l = law.loc[op]
        put(f'lawSlope{op}', l.slope, '{:.2f}'); put(f'lawSlopeLo{op}', l.slope_lo, '{:.2f}'); put(f'lawSlopeHi{op}', l.slope_hi, '{:.2f}')
        put(f'lawRsq{op}', l.r2, '{:.2f}'); put(f'lev{op}', l.lev_median, '{:.2f}'); put(f'levLo{op}', l.lev_q25, '{:.2f}'); put(f'levHi{op}', l.lev_q75, '{:.2f}')
        put(f'lawN{op}', l.n_rows); put(f'lawBoards{op}', l.n_boards); put(f'lawRmse{op}', l.rmse_log, '{:.2f}')
        d = dec.loc[op]
        put(f'shareZ{op}', 100 * d.share_z, '{:.0f}'); put(f'shareLev{op}', 100 * d.share_lev, '{:.0f}'); put(f'shareInfo{op}', 100 * d.share_info, '{:.0f}')
    put('lawRsqMin', law.loc[OPS, 'r2'].min(), '{:.2f}'); put('lawSlopeMin', law.loc[OPS, 'slope'].min(), '{:.2f}'); put('lawSlopeMax', law.loc[OPS, 'slope'].max(), '{:.2f}')
    # fraction of fitted cells within a factor of the prediction (pooled leverage per op)
    o0 = orig[(orig.gap > 1e-6) & ~orig.board.str.contains('@')].copy()
    o0['x'] = o0.gap / o0.se_hess ** 2
    for op in OPS:
        d = o0[(o0.op == op) & (o0.x >= 4)]
        ratio = d.k_ub / (d.x / law.loc[op, 'lev_median'])
        put(f'withinSmall{op}', 100 * ((ratio > 1 / 1.5) & (ratio < 1.5)).mean(), '{:.0f}'); put(f'withinLarge{op}', 100 * ((ratio > 0.5) & (ratio < 2)).mean(), '{:.0f}')
        put(f'nBelow{op}', int(((o0.op == op) & (o0.x < 4)).sum())); put(f'nAbove{op}', len(d))

    lb_ = rd('derived_leverage_by_design').set_index('design')
    for des, nm in [('crowd', 'Crowd'), ('expert', 'Expert'), ('model judge', 'Judge'), ('sports', 'Sports')]:
        for op in OPS:
            put(f'levBy{nm}{op}', lb_.loc[des, op], '{:.2f}')

    # ---------------------------------------------------------------- dependence: bootstrap SD / Hessian SE
    dd = orig[(orig.op == 'drop') & orig.event.str.startswith('adj') & orig.board.isin(MAIN)]
    for b, short in [('mtb_human', 'MtbHuman'), ('mtb_gpt4', 'MtbGpt'), ('arena55k', 'ArenaA'), ('arena140k', 'ArenaB'), ('webdev', 'Webdev'), ('arena6', 'ArenaSix'), ('nba_all', 'NbaAll')]:
        put(f'deff{short}', dd[dd.board == b].deff.median(), '{:.2f}')
    mt = dd[dd.board.isin(['mtb_human'])].deff
    put('deffMtbMin', mt.min(), '{:.2f}'); put('deffMtbMax', mt.max(), '{:.2f}')
    # ---------------------------------------------------------------- z buckets
    zb = rd('derived_zbucket').set_index('zbucket')
    for lab, nm in [('<1', 'A'), ('1-2', 'B'), ('2-3', 'C'), ('3-5', 'D'), ('>=5', 'E')]:
        r = zb.loc[lab]
        put(f'zbN{nm}', r.n_drop); put(f'zbK{nm}', r.k_med_drop); put(f'zbEps{nm}', 100 * r.eps_med_drop, '{:.3f}' if r.eps_med_drop < 0.001 else '{:.2f}')
        put(f'zbSwap{nm}', 100 * r.swap_prob_mean, '{:.1f}'); put(f'zbRandDrop{nm}', 100 * r.rand_drop_x1, '{:.2f}'); put(f'zbRandDropTen{nm}', 100 * r.rand_drop_x10, '{:.2f}')
        put(f'zbRandRelTen{nm}', 100 * r.rand_relabel_x10, '{:.2f}')
    rj = rd('derived_random_cells'); rj = rj[(rj.mult == 1) & rj.hit_frac.notna() & ~rj.board.str.contains('@')]   # R=100 draws: main boards and NBA seasons
    put('randNcells', len(rj)); put('randHitCells', int((rj.hit_frac > 0).sum()))
    rj2 = rj[rj.z_boot >= 1]
    put('randNcellsZone', len(rj2)); put('randHitCellsZone', int((rj2.hit_frac > 0).sum()))

    # ---------------------------------------------------------------- judges vs human on the same battles
    jd = rd('derived_judge').set_index('board')
    jb = [b for b in m.index if b.startswith('arena50k_') and b != 'arena50k_human']
    put('judgeKmin', m.loc[jb, 'k_drop'].min()); put('judgeKmax', m.loc[jb, 'k_drop'].max())
    put('judgeTauMin', jd.tau_vs_human.min(), '{:.2f}'); put('judgeTauMax', jd.tau_vs_human.max(), '{:.2f}')
    put('judgeOverlapMin', 10 * jd.top10_overlap.min()); put('judgeOverlapMax', 10 * jd.top10_overlap.max())
    put('judgeUnresMin', m.loc[jb, 'n_adj_unres'].min()); put('judgeUnresMax', m.loc[jb, 'n_adj_unres'].max())
    put('humanUnres', m.loc['arena50k_human', 'n_adj_unres'])
    put('judgeTieMin', 100 * m.loc[jb, 'tie'].min(), '{:.1f}'); put('judgeTieMax', 100 * m.loc[jb, 'tie'].max(), '{:.0f}'); put('humanTie', 100 * m.loc['arena50k_human', 'tie'], '{:.0f}')
    put('judgeFavMin', 100 * m.loc[jb, 'fav'].min(), '{:.0f}'); put('judgeFavMax', 100 * m.loc[jb, 'fav'].max(), '{:.0f}'); put('humanFav', 100 * m.loc['arena50k_human', 'fav'], '{:.0f}')
    put('judgeSplitMin', m.loc[jb, 'split_tau'].min(), '{:.2f}'); put('judgeSplitMax', m.loc[jb, 'split_tau'].max(), '{:.2f}'); put('humanSplit', m.loc['arena50k_human', 'split_tau'], '{:.2f}')
    put('nJudgeLeadSame', int(jd.top1_same.sum())); put('nJudges', len(jd)); put('nJudgeLeadDiff', len(jd) - int(jd.top1_same.sum()))
    put('judgeMoreRobust', int((m.loc[jb, 'k_drop'] > m.loc['arena50k_human', 'k_drop']).sum()))
    # ---------------------------------------------------------------- matched six models
    for b, short in [('arena6', 'ArenaSix'), ('mtb_human', 'MtbHuman'), ('mtb_gpt4', 'MtbGpt')]:
        put(f'fav{short}', 100 * m.loc[b, 'fav'], '{:.0f}')
    sub = rd('derived_subsample'); sd = sub[sub.op == 'drop']
    for src, short in [('mtb_human', 'MtbHuman'), ('mtb_gpt4', 'MtbGpt')]:
        r = sd[(sd.src == src) & (sd.nsub == 1367)].iloc[0]
        put(f'subK{short}', r.k_med); put(f'subKQlo{short}', r.k_q25); put(f'subKQhi{short}', r.k_q75)
        put(f'subAdjK{short}', r.adjk_med); put(f'subAdjKQlo{short}', r.adjk_q25); put(f'subAdjKQhi{short}', r.adjk_q75); put(f'subAdjEps{short}', 100 * r.adjeps_med, '{:.1f}')
    for b, short in [('arena6', 'ArenaSix'), ('mtb_human', 'MtbHuman'), ('mtb_gpt4', 'MtbGpt')]:
        r = m.loc[b]; put(f'adjK{short}', r.adjk_drop); put(f'adjKlo{short}', r.adjk_drop_lo); put(f'adjKhi{short}', r.adjk_drop_hi); put(f'adjEps{short}', 100 * r.adjeps_drop, '{:.1f}')
    r_ = [m.loc['arena6', 'adjk_drop'], sd[(sd.src == 'mtb_human') & (sd.nsub == 1367)].iloc[0].adjk_med, sd[(sd.src == 'mtb_gpt4') & (sd.nsub == 1367)].iloc[0].adjk_med]
    put('ratioDesignMax', max(r_) / min(r_), '{:.1f}')
    t_ = [m.loc['arena6', 'k_drop'], sd[(sd.src == 'mtb_human') & (sd.nsub == 1367)].iloc[0].k_med, sd[(sd.src == 'mtb_gpt4') & (sd.nsub == 1367)].iloc[0].k_med]
    put('ratioTopMax', max(t_) / min(t_), '{:.1f}')
    e6 = [m.loc[b, 'eps_drop'] for b in ('arena6', 'mtb_human', 'mtb_gpt4')]
    put('epsSixMin', 100 * min(e6), '{:.1f}'); put('epsSixMax', 100 * max(e6), '{:.1f}')
    put('splitTopOneArenaA', m.loc['arena55k', 'split_top1'], '{:.2f}'); put('bootStableArenaA', 1 - m.loc['arena55k', 'p_top1_change'], '{:.2f}')
    # ---------------------------------------------------------------- scaling and NBA
    sc = rd('derived_scaling').set_index('family')
    for f, nm in [('arena', 'Arena'), ('nba', 'Nba')]:
        put(f'scaleSlope{nm}', sc.loc[f, 'slope'], '{:.2f}'); put(f'scaleLo{nm}', sc.loc[f, 'lo'], '{:.2f}'); put(f'scaleHi{nm}', sc.loc[f, 'hi'], '{:.2f}')
        put(f'scaleEpsSlope{nm}', sc.loc[f + '_eps', 'slope'], '{:.2f}'); put(f'scaleEpsLo{nm}', sc.loc[f + '_eps', 'lo'], '{:.2f}'); put(f'scaleEpsHi{nm}', sc.loc[f + '_eps', 'hi'], '{:.2f}')
        put(f'scaleN{nm}', sc.loc[f, 'npts'])
    ns = rd('derived_nba_seasons'); nd = ns[ns.op == 'drop']
    put('nbaKmed', nd.k.median()); put('nbaKQlo', nd.k.quantile(.25)); put('nbaKQhi', nd.k.quantile(.75)); put('nbaKmax', nd.k.max()); put('nbaKmin', nd.k.min())
    put('nbaEpsMed', 100 * nd.eps.median(), '{:.2f}'); put('nbaEpsMax', 100 * nd.eps.max(), '{:.1f}'); put('nbaEpsMin', 100 * nd.eps.min(), '{:.2f}')
    put('nbaLeadResolved', int((nd.z_adj1 >= 2).sum())); put('nbaSeasonsN', len(nd)); put('nbaKleOne', int((nd.k <= 1).sum())); put('nbaKleThree', int((nd.k <= 3).sum()))
    put('nbaKRelMed', ns[ns.op == 'relabel'].k.median()); put('nbaKInsMed', ns[ns.op == 'insert'].k.median())
    put('nbaCorrNM', nd[['n', 'M']].corr(method='spearman').iloc[0, 1], '{:.2f}')
    put('nbaNmin', nd.n.min()); put('nbaNmax', nd.n.max()); put('nbaMmin', nd.M.min()); put('nbaMmax', nd.M.max())
    # ---------------------------------------------------------------- variants
    v = rd('derived_variants'); vb = v[~v.board.str.match(r'^nba_\d{4}@home$') | (v.board == 'nba_2015@home')]
    for tag, mask in [('Ties', vb.board.str.contains('noties')), ('Lam', vb.board.str.contains('lam'))]:
        x = vb[mask & (vb.op == 'drop')]
        r = x.k_variant / x.k_base
        put(f'var{tag}Min', r.min(), '{:.2f}'); put(f'var{tag}Max', r.max(), '{:.2f}'); put(f'var{tag}N', len(x))
        put(f'var{tag}TauMin', x.tau_base_variant.min(), '{:.3f}')
    vh = v[v.board.str.match(r'^nba_\d{4}@home$') & (v.op == 'drop')]
    put('varHomeN', len(vh)); put('varHomeMedRatio', (vh.k_variant / vh.k_base).median(), '{:.2f}'); put('varHomeQlo', (vh.k_variant / vh.k_base).quantile(.25), '{:.2f}'); put('varHomeQhi', (vh.k_variant / vh.k_base).quantile(.75), '{:.2f}')
    put('varHomeTauMin', vh.tau_base_variant.min(), '{:.2f}'); put('varHomeTauMed', vh.tau_base_variant.median(), '{:.3f}')
    vt = vb[vb.board.str.contains('noties') & (vb.op == 'drop')].set_index('board')
    for b, short in [('mtb_gpt4@noties', 'MtbGpt'), ('arena55k@noties', 'ArenaA'), ('arena50k_human@noties', 'ArenaFifty'), ('webdev@noties', 'Webdev')]:
        put(f'noties{short}', vt.loc[b, 'k_variant']); put(f'notiesBase{short}', vt.loc[b, 'k_base'])


    # ---------------------------------------------------------------- validation tests (parsed from code/tests/out_*.txt)
    T = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests')
    cf = open(f'{T}/out_closed_form.txt').read()
    put('testClosedOk', sum(1 for l in cf.splitlines() if ' expected ' in l and l.rstrip().endswith(' OK'))); put('testClosedTotal', sum(1 for l in cf.splitlines() if ' expected ' in l))
    bf = open(f'{T}/out_bruteforce.txt').read(); bh = open(f'{T}/out_bruteforce_hard.txt').read()
    a = re.search(r'tight \(k_ub == brute-force min\): (\d+) / (\d+)', bf); b_ = re.search(r'tight (\d+) / (\d+)', bh)
    put('testBruteTight', int(a.group(1)) + int(b_.group(1))); put('testBruteTotal', int(a.group(2)) + int(b_.group(2)))
    put('testBruteViol', int(re.search(r'violations .*: (\d+)', bf).group(1)))
    ns = open(f'{T}/out_null_synth.txt').read()
    put('testIndepOk', sum(1 for l in ns.splitlines() if 'independent refit flips: True | k-1 flips: False' in l)); put('testIndepTotal', sum(1 for l in ns.splitlines() if 'independent refit flips' in l))
    oo = orig[~orig.board.str.contains('@')]
    ins = oo[oo.op == 'insert']
    iv = open(f'{T}/out_independent_verify.txt').read()
    mm_ = re.search(r'TOTAL cells (\d+): static certificate flips under independent fit in (\d+); k-1 does not flip in (\d+)', iv)
    put('indepCells', int(mm_.group(1))); put('indepFlip', int(mm_.group(2))); put('indepMinusOk', int(mm_.group(3)))
    put('pairBeatsInsN', int((ins.k_pair < ins.k_unc).sum())); put('pairBeatsInsPct', 100 * (ins.k_pair < ins.k_unc).mean(), '{:.1f}')


    # ---------------------------------------------------------------- adversarial advantage (random vs optimised, top-1 event)
    ap = f'{AGG}/advantage.csv'
    if os.path.exists(ap):
        ad = pd.read_csv(ap)
        put('nAdvCases', len(ad)); put('nAdvNever', int(ad.k_rand50.isna().sum())); put('nAdvReached', int(ad.k_rand50.notna().sum()))
        rr_ = ad[ad.k_rand50.notna()]
        put('advMinReached', rr_.ratio.min()); put('advMaxReached', rr_.ratio.max())
        nv = ad[ad.k_rand50.isna()]
        put('advNeverMinMult', nv.max_mult_tried.min()); put('advNeverMaxHit', 100 * nv.hit_at_max.max(), '{:.0f}')
        put('advDraws', ad.R.iloc[0])

    # ---------------------------------------------------------------- certificate quality
    o = orig[~orig.board.str.contains('@')]
    put('certCells', len(o[o.op == 'drop']))
    sl_p = f'{AGG}/slack_check.csv'
    if os.path.exists(sl_p):
        sl = pd.read_csv(sl_p)
        put('slackCells', len(sl)); put('slackFracImproved', 100 * sl.improved.mean(), '{:.0f}'); put('slackMaxGain', 100 * sl.rel_gain.max(), '{:.0f}'); put('slackMeanGain', 100 * sl.rel_gain.mean(), '{:.1f}')
        put('slackNBoards', sl.board.nunique())
    put('nGridBoards', len(rd('meta_all')))
    import json
    wall = pd.read_csv(f'{AGG}/meta_all.csv').wall_s.sum()
    put('gridCpuMin', wall / 60)
    open(f'{PAPER}/numbers.tex', 'w').write('% generated by code/make_numbers.py; do not edit\n' + ''.join(f'\\newcommand{{\\{k}}}{{{v}}}\n' for k, v in N.items()))
    print(len(N), 'macros written')


if __name__ == '__main__':
    main()
