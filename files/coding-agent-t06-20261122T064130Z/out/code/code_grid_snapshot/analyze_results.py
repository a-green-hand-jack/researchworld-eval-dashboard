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
        o = orig[(orig.board == b) & (orig.op == 'drop') & (orig.event.str.startswith('adj'))]
        r['n_adj'] = len(o); r['n_adj_unres'] = int((o.z_boot < 2).sum())
        rows.append(r)
    main_tab = pd.DataFrame(rows)
    main_tab.to_csv(f'{AGG}/derived_main.csv', index=False)
    # ------------------------------------------------------------------ law fit (orig rows, all non-variant, non-subsample boards + subsamples)
    o = orig[(orig.gap > 0) & ~orig.board.str.contains('@')].copy()
    o['lev'] = o.gap / (o.k_ub * o.se_hess ** 2)
    o['x'] = np.log(o.gap / o.se_hess ** 2); o['y'] = np.log(o.k_ub)
    fit_rows = []
    for op in OPS:
        d = o[o.op == op]
        A = np.c_[np.ones(len(d)), d.x]; beta = np.linalg.lstsq(A, d.y, rcond=None)[0]
        res = d.y - A @ beta; r2 = 1 - (res ** 2).sum() / ((d.y - d.y.mean()) ** 2).sum()
        # board-cluster bootstrap for slope
        boards = d.board.unique(); rng = np.random.default_rng(0); sl = []
        groups = {b: d[d.board == b] for b in boards}
        for _ in range(500):
            dd = pd.concat([groups[b] for b in rng.choice(boards, len(boards))])
            AA = np.c_[np.ones(len(dd)), dd.x]; sl.append(np.linalg.lstsq(AA, dd.y, rcond=None)[0][1])
        fit_rows.append(dict(op=op, intercept=beta[0], slope=beta[1], slope_lo=np.percentile(sl, 2.5), slope_hi=np.percentile(sl, 97.5), r2=r2, rmse_log=np.sqrt((res ** 2).mean()), n_rows=len(d), n_boards=len(boards),
                             lev_median=d.lev.median(), lev_q25=d.lev.quantile(.25), lev_q75=d.lev.quantile(.75)))
    pd.DataFrame(fit_rows).to_csv(f'{AGG}/derived_law.csv', index=False)
    lev_by = o.groupby(['design', 'op']).lev.median().unstack()
    lev_by.to_csv(f'{AGG}/derived_leverage_by_design.csv')
    return orig, ba, sw, tau, sp, rnd, bs, meta, t1, tb, main_tab


if __name__ == '__main__':
    main()
