"""Derived tables and in-text numbers from results/agg/*.csv.  Writes results/agg/derived_*.csv and paper/numbers.tex.
All definitions are in the docstrings below; every number in the paper is produced here or in make_tables / make_figures."""
import os, sys, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aggregate import TOP1_EVENTS, OPS, MAIN, design_of

AGG = os.environ.get('BT_AGG', '/work/results/agg')
PAPER = os.environ.get('BT_PAPER', '/work/paper')
rd = lambda n: pd.read_csv(f'{AGG}/{n}.csv', keep_default_na=False, na_values=[''])
NUM = {}   # macro name -> string


def put(name, val, fmt=None):
    NUM[name] = fmt.format(val) if fmt else str(val)


def pct(x, d=2):
    return f'{100 * x:.{d}f}'


def top1_orig(orig):
    """Top-1 event: leader overtaken by any of the models at ranks 2..5 = min over events {adj1, top1v3..5} of the certified k."""
    t = orig[orig.event.isin(TOP1_EVENTS)].groupby(['board', 'op']).agg(k=('k_ub', 'min'), n=('n', 'first')).reset_index()
    t['eps'] = t.k / t.n
    return t


def top1_boot(ba):
    t = ba[ba.event.isin(TOP1_EVENTS)].groupby(['board', 'op', 'rep']).agg(k=('k_ub', 'min'), n=('n', 'first')).reset_index()
    t['eps'] = t.k / t.n
    return t


def main():
    orig = rd('orig_all'); ba = rd('boot_attacks_all'); sw = rd('boot_swaps_all'); tau = rd('boot_tau_all'); sp = rd('split_half_all')
    rnd = rd('random_all'); bs = rd('board_stats'); meta = rd('meta_all')
    t1 = top1_orig(orig)
    tb = top1_boot(ba)
    # ------------------------------------------------------------------ main table
    rows = []
    for b in [x for x in MAIN if x in set(orig.board)]:
        r = dict(board=b, design=bs[bs.board == b].design.iloc[0] if b in set(bs.board) else '')
        st = bs[bs.board == b].iloc[0]
        r.update(n=int(st.n), M=int(st.M), tie=st.tie_share, fav=st.fav_win_rate)
        z = orig[(orig.board == b) & (orig.event == 'adj1') & (orig.op == 'drop')].iloc[0]
        r.update(z_adj1=z.z_boot, gap_adj1=z.gap)
        for op in OPS:
            o1 = t1[(t1.board == b) & (t1.op == op)].iloc[0]
            bb = tb[(tb.board == b) & (tb.op == op)]
            r[f'k_{op}'] = o1.k; r[f'eps_{op}'] = o1.eps
            r[f'k_{op}_lo'], r[f'k_{op}_med'], r[f'k_{op}_hi'] = np.percentile(bb.k, [2.5, 50, 97.5])
            r[f'eps_{op}_lo'], r[f'eps_{op}_hi'] = np.percentile(bb.eps, [2.5, 97.5])
        r['p_top1_change'] = 1 - tau[tau.board == b].top1_same.mean()
        r['split_tau'] = sp[sp.board == b].tau.mean(); r['split_top1'] = sp[sp.board == b].top1_same.mean()
        r['tau_boot_all'] = tau[tau.board == b].tau_all.mean()
        oa = orig[(orig.board == b) & (orig.op == 'drop') & (orig.event.str.startswith('adj'))]
        r['adjk_drop'] = oa.k_ub.median(); r['adjeps_drop'] = oa.eps.median()
        bb_ = ba[(ba.board == b) & (ba.op == 'drop') & ba.event.str.startswith('adj')].groupby('rep').k_ub.median()
        r['adjk_drop_lo'], r['adjk_drop_hi'] = np.percentile(bb_, [2.5, 97.5])
        o = oa
        r['n_adj'] = len(o); r['n_adj_unres'] = int((o.z_boot < 2).sum())
        rows.append(r)
    main_tab = pd.DataFrame(rows)
    main_tab.to_csv(f'{AGG}/derived_main.csv', index=False)
    # ------------------------------------------------------------------ law fit (orig rows, all non-variant, non-subsample boards + subsamples)
    XMIN = 4.0   # law is fitted where the predictor x = gap/se^2 >= 4 (predicted k >= ~5); below that the integer floor k >= 1 dominates
    o0 = orig[(orig.gap > 1e-6) & ~orig.board.str.contains('@')].copy()
    o = o0[o0.gap / o0.se_hess ** 2 >= XMIN].copy()
    o['lev'] = o.gap / (o.k_ub * o.se_hess ** 2)
    o['x'] = np.log(o.gap / o.se_hess ** 2); o['y'] = np.log(o.k_ub)
    fit_rows = []
    for op in OPS:
        d = o[o.op == op]
        A = np.c_[np.ones(len(d)), d.x]; beta = np.linalg.lstsq(A, d.y, rcond=None)[0]
        res = d.y - A @ beta; r2 = 1 - (res ** 2).sum() / ((d.y - d.y.mean()) ** 2).sum()
        # board-cluster bootstrap for slope
        d = d.assign(cluster=d.board.str.replace(r'_n\d+_s\d+$', '', regex=True))   # subsample boards share data with their source board -> one cluster
        boards = d.cluster.unique(); rng = np.random.default_rng(0); sl = []
        groups = {b: d[d.cluster == b] for b in boards}
        for _ in range(500):
            dd = pd.concat([groups[b] for b in rng.choice(boards, len(boards))])
            AA = np.c_[np.ones(len(dd)), dd.x]; sl.append(np.linalg.lstsq(AA, dd.y, rcond=None)[0][1])
        fit_rows.append(dict(op=op, intercept=beta[0], slope=beta[1], slope_lo=np.percentile(sl, 2.5), slope_hi=np.percentile(sl, 97.5), r2=r2, rmse_log=np.sqrt((res ** 2).mean()), n_rows=len(d), n_boards=d.board.nunique(), n_clusters=len(boards),
                             lev_median=d.lev.median(), lev_q25=d.lev.quantile(.25), lev_q75=d.lev.quantile(.75)))
    for op in OPS:
        d = o[(o.op == op) & o.board.isin(MAIN)]
        A = np.c_[np.ones(len(d)), d.x]; beta = np.linalg.lstsq(A, d.y, rcond=None)[0]; res = d.y - A @ beta
        fit_rows.append(dict(op=op + '_mainonly', intercept=beta[0], slope=beta[1], r2=1 - (res ** 2).sum() / ((d.y - d.y.mean()) ** 2).sum(), rmse_log=np.sqrt((res ** 2).mean()),
                             n_rows=len(d), n_boards=d.board.nunique(), lev_median=d.lev.median(), lev_q25=d.lev.quantile(.25), lev_q75=d.lev.quantile(.75)))
    pd.DataFrame(fit_rows).to_csv(f'{AGG}/derived_law.csv', index=False)
    lev_by = o.groupby(['design', 'op']).lev.median().unstack()
    lev_by.to_csv(f'{AGG}/derived_leverage_by_design.csv')

    # ------------------------------------------------------------------ resolved pairs: per board group, eps among statistically resolved adjacent pairs (z_boot >= 2)
    adj = orig[orig.event.str.startswith('adj') & ~orig.board.str.contains('@')].copy()
    adj['resolved'] = adj.z_boot >= 2
    r = adj.groupby(['board', 'op']).apply(lambda g: pd.Series(dict(n_adj=len(g), n_res=int(g.resolved.sum()),
          eps_med_all=g.eps.median(), eps_med_res=g[g.resolved].eps.median() if g.resolved.any() else np.nan,
          k_med_all=g.k_ub.median(), k_med_res=g[g.resolved].k_ub.median() if g.resolved.any() else np.nan)), include_groups=False).reset_index()
    r.to_csv(f'{AGG}/derived_adjacent.csv', index=False)

    # ------------------------------------------------------------------ noise: per-board bootstrap swap probability per adjacent rank (original names)
    swp = sw.groupby(['board', 'r']).swapped.mean().reset_index()
    swp.to_csv(f'{AGG}/derived_swapprob.csv', index=False)

    # ------------------------------------------------------------------ random-modification baseline
    rs = rnd.groupby(['board', 'op', 'mult']).agg(hit_mean=('hit_frac', 'mean'), hit_max=('hit_frac', 'max'), n_cells=('hit_frac', 'count')).reset_index()
    rs.to_csv(f'{AGG}/derived_random.csv', index=False)
    # per-cell join to the certified k and z: random hits only matter where z is small
    rj = rnd.merge(orig[['board', 'event', 'op', 'z_boot', 'gap']], on=['board', 'event', 'op'], how='left')
    rj.to_csv(f'{AGG}/derived_random_cells.csv', index=False)

    # ------------------------------------------------------------------ judge vs human rankings on the same 49,938 battles
    from scipy.stats import kendalltau
    res = os.environ.get('BT_RESULTS', '/work/results/boards')
    def lb(b):
        d = pd.read_csv(f'{res}/{b}/leaderboard.csv'); return d.set_index('model').theta
    if os.path.exists(f'{res}/arena50k_human/leaderboard.csv'):
        h = lb('arena50k_human'); jr = []
        for b in sorted(x for x in orig.board.unique() if x.startswith('arena50k_') and x != 'arena50k_human' and '@' not in x):
            j = lb(b).reindex(h.index)
            top = list(h.sort_values(ascending=False).index[:10]); topj = list(j.sort_values(ascending=False).index[:10])
            jr.append(dict(board=b, tau_vs_human=kendalltau(h, j)[0], top10_overlap=len(set(top) & set(topj)) / 10, top1_same=int(top[0] == topj[0]),
                           top1_model=topj[0]))
        pd.DataFrame(jr).to_csv(f'{AGG}/derived_judge.csv', index=False)


    # ------------------------------------------------------------------ variance decomposition of log eps (exact identity eps = z_H / (ell * se * n))
    dec = []
    base = orig[(~orig.board.str.contains('@')) & (orig.gap > 1e-6) & ~orig.board.str.contains(r'_n\d+_s\d+')].copy()
    base = base[base.gap / base.se_hess ** 2 >= XMIN]   # same cells as the law fit (without the subsample replicates)
    base['lev'] = base.gap / (base.k_ub * base.se_hess ** 2)
    base['l_eps'] = np.log(base.eps); base['l_z'] = np.log(base.gap / base.se_hess); base['l_ilev'] = -np.log(base.lev); base['l_info'] = -np.log(base.se_hess * base.n)
    for op in OPS:
        d = base[base.op == op]
        # identity check (k_ub is an integer, ell is defined from it, so the identity is exact)
        assert np.allclose(d.l_eps, d.l_z + d.l_ilev + d.l_info, atol=1e-8), 'decomposition identity violated'
        v = d.l_eps.var(ddof=0)
        dec.append(dict(op=op, n_rows=len(d), var_log_eps=v, share_z=np.cov(d.l_eps, d.l_z, ddof=0)[0, 1] / v, share_lev=np.cov(d.l_eps, d.l_ilev, ddof=0)[0, 1] / v,
                        share_info=np.cov(d.l_eps, d.l_info, ddof=0)[0, 1] / v))
    pd.DataFrame(dec).to_csv(f'{AGG}/derived_decomp.csv', index=False)

    # ------------------------------------------------------------------ noise vs adversary, bucketed by standardised gap z_boot (main boards, adjacent + top1 pairs)
    mb = orig[orig.board.isin(MAIN)].copy()
    mb['r'] = mb.r1  # position of the upper model; for adjacent events r2 = r1 + 1
    swp_ = sw.rename(columns={'r': 'r_sw'})[['board', 'r_sw', 'rep', 'swapped']].groupby(['board', 'r_sw']).swapped.mean().reset_index()
    adjc = mb[mb.event.str.startswith('adj')].merge(swp_, left_on=['board', 'r'], right_on=['board', 'r_sw'], how='left')
    bins = [-np.inf, 1, 2, 3, 5, np.inf]; labels = ['<1', '1-2', '2-3', '3-5', '>=5']
    adjc['zb'] = pd.cut(adjc.z_boot, bins=bins, labels=labels, right=False)
    rr = rnd[rnd.event.str.startswith('adj')].merge(mb[['board', 'event', 'op', 'z_boot']].drop_duplicates(), on=['board', 'event', 'op'], how='left')
    rr['zb'] = pd.cut(rr.z_boot, bins=bins, labels=labels, right=False)
    zb = []
    for lab in labels:
        row = dict(zbucket=lab)
        for op in OPS:
            a = adjc[(adjc.zb == lab) & (adjc.op == op)]
            row[f'n_{op}'] = len(a); row[f'k_med_{op}'] = a.k_ub.median(); row[f'eps_med_{op}'] = a.eps.median()
            row[f'k_q25_{op}'] = a.k_ub.quantile(.25); row[f'k_q75_{op}'] = a.k_ub.quantile(.75)
        a = adjc[(adjc.zb == lab) & (adjc.op == 'drop')]
        row['swap_prob_mean'] = a.swapped.mean()
        for op in ('drop', 'relabel'):
            for m in (1, 10):
                x = rr[(rr.zb == lab) & (rr.op == op) & (rr.mult == m)].hit_frac
                row[f'rand_{op}_x{m}'] = x.mean(); row[f'rand_{op}_x{m}_n'] = int(x.notna().sum())
        zb.append(row)
    pd.DataFrame(zb).to_csv(f'{AGG}/derived_zbucket.csv', index=False)

    adjall = orig[(orig.op == 'drop') & orig.event.str.startswith('adj')].groupby('board').agg(adjk=('k_ub', 'median'), adjeps=('eps', 'median'), n=('n', 'first')).reset_index()
    adjall.to_csv(f'{AGG}/derived_adjmed.csv', index=False)
    # ------------------------------------------------------------------ scaling of the typical adjacent budget with n
    sc = []
    def slope_ci(x, y, B=2000, seed=0):
        x = np.log(np.asarray(x, float)); y = np.log(np.asarray(y, float)); rng = np.random.default_rng(seed)
        b0 = np.polyfit(x, y, 1)[0]; bs_ = []
        for _ in range(B):
            i = rng.integers(0, len(x), len(x))
            if np.ptp(x[i]) == 0: continue
            bs_.append(np.polyfit(x[i], y[i], 1)[0])
        return b0, np.percentile(bs_, 2.5), np.percentile(bs_, 97.5)
    full = adjall[~adjall.board.str.contains('@')]
    arena = pd.concat([full[full.board.str.match(r'^arena55k_n\d+_s\d+$')], full[full.board == 'arena55k']])
    nbas = full[full.board.str.match(r'^nba_\d{4}$')]
    for nm, d in [('arena', arena), ('nba', nbas)]:
        b0, lo, hi = slope_ci(d.n, d.adjk)
        sc.append(dict(family=nm, slope=b0, lo=lo, hi=hi, npts=len(d), n_min=d.n.min(), n_max=d.n.max()))
        b0, lo, hi = slope_ci(d.n, d.adjeps)
        sc.append(dict(family=nm + '_eps', slope=b0, lo=lo, hi=hi, npts=len(d), n_min=d.n.min(), n_max=d.n.max()))
    pd.DataFrame(sc).to_csv(f'{AGG}/derived_scaling.csv', index=False)

    # ------------------------------------------------------------------ subsample (size-matched) boards
    sub = t1[t1.board.str.contains(r'_n\d+_s\d+')].copy()
    if len(sub):
        sub['src'] = sub.board.str.extract(r'^(.*)_n\d+_s\d+')[0]; sub['nsub'] = sub.board.str.extract(r'_n(\d+)_s')[0].astype(int)
        g = sub.groupby(['src', 'nsub', 'op']).agg(k_med=('k', 'median'), k_q25=('k', lambda x: np.percentile(x, 25)), k_q75=('k', lambda x: np.percentile(x, 75)),
                                                   eps_med=('eps', 'median'), eps_q25=('eps', lambda x: np.percentile(x, 25)), eps_q75=('eps', lambda x: np.percentile(x, 75)), reps=('k', 'count')).reset_index()
        a2 = adjall[adjall.board.str.contains(r'_n\d+_s\d+')].copy()
        a2['src'] = a2.board.str.extract(r'^(.*)_n\d+_s\d+')[0]; a2['nsub'] = a2.board.str.extract(r'_n(\d+)_s')[0].astype(int)
        ga = a2.groupby(['src', 'nsub']).agg(adjk_med=('adjk', 'median'), adjk_q25=('adjk', lambda x: np.percentile(x, 25)), adjk_q75=('adjk', lambda x: np.percentile(x, 75)),
                                             adjeps_med=('adjeps', 'median')).reset_index()
        g = g.merge(ga, on=['src', 'nsub'])
        g.to_csv(f'{AGG}/derived_subsample.csv', index=False)
        sub.to_csv(f'{AGG}/derived_subsample_cells.csv', index=False)

    # ------------------------------------------------------------------ NBA seasons
    ss = t1[t1.board.str.match(r'^nba_\d{4}$')].copy()
    if len(ss):
        ss['season'] = ss.board.str[4:].astype(int)
        ss = ss.merge(bs[['board', 'M', 'fav_win_rate']], on='board')
        z1 = orig[(orig.event == 'adj1') & (orig.op == 'drop') & orig.board.str.match(r'^nba_\d{4}$')][['board', 'z_boot']].rename(columns={'z_boot': 'z_adj1'})
        ss = ss.merge(z1, on='board'); ss.to_csv(f'{AGG}/derived_nba_seasons.csv', index=False)

    # ------------------------------------------------------------------ variants
    vr = []
    for b in sorted(x for x in orig.board.unique() if '@' in x):
        base = b.split('@')[0]
        if base not in set(orig.board):
            continue
        for op in OPS:
            kb = t1[(t1.board == base) & (t1.op == op)].k.iloc[0]; kv = t1[(t1.board == b) & (t1.op == op)].k.iloc[0]
            vr.append(dict(board=b, base=base, op=op, k_base=kb, k_variant=kv))
        # ranking agreement between base and variant
        try:
            tb_ = lb(base); tv_ = lb(b).reindex(tb_.index)
            vr_tau = kendalltau(tb_, tv_)[0]
        except Exception:
            vr_tau = np.nan
        for row in vr[-3:]:
            row['tau_base_variant'] = vr_tau
    if vr:
        pd.DataFrame(vr).to_csv(f'{AGG}/derived_variants.csv', index=False)
    return dict(orig=orig, ba=ba, sw=sw, tau=tau, sp=sp, rnd=rnd, bs=bs, meta=meta, t1=t1, tb=tb, main_tab=main_tab)


if __name__ == '__main__':
    main()
