"""N5 exploratory cross-check (story-repo -> experiment-repo#13): a location of the delay plateau that does not use the quadratic.
usage: python3 src/analysis8.py results/main_runs.csv results/analysis
writes n5_plateau_slices.csv, n5_plateau_slope.csv, n5_plateau_loo.csv

Definition (committed in design.md "N5 plateau cross-check" before this script was run on any slice):
  slice      : exactly the slices of analysis7 (restated p=59, 97, 113, 127 under the N5 slice rule; N5 fresh-seed p=43 and p=71); same Y (seeds x widths of ln delay), same
               seeds for the bootstrap as analysis7.classify, so the quadratic vertex drawn here is the one of n5_slices.csv / n5_restated_slices.csv.
  m_j        : cell mean of ln delay at width w_j.  s_pool: pooled within-width SD of the seed-level ln delay (df-weighted over widths with >= 2 seeds), taken on the observed
               data and held fixed in the bootstrap.  u = s_pool / sqrt(n_med), n_med = median seeds per width: one pooled standard error of a cell mean.
  plateau    : the contiguous run of widths around argmax_j m_j with m_j >= max m - u.  Its edges: on each side the width where the line through the last plateau width
               and the first width outside it (linear in ln w) crosses the level max m - u; if the run reaches the end of the slice the edge is that end (flag 'edge = slice end').
  location   : c = exp(mean of the ln of the two edges)  (geometric centre of the plateau).
  interval   : 90% percentile, seed-cluster bootstrap (the same resamples as the vertex; max m, the run and the edges are recomputed in every draw; u fixed).
  agreement  : ln(c / w_hat) per paired draw (the draws where the vertex exists): 'agrees' if its 90% interval lies inside +-0.4 (the registered margin), 'disagrees' if wholly
               outside, else 'undecided'.
  slope      : OLS of ln c on ln p over p = 43 (N5), 71, 97, 113, 127 (and the set + 59); 90% percentile interval over independent per-slice draws, leave-one-slice-out;
               compared with the same quantity for the vertex.
  second ranges (as for w_hat): c on the drop-lowest and drop-highest slices; sensitivity of the level: u x 0.5 and u x 2.
"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analysis2 as A
import analysis5 as B5
import analysis7 as C
from analysis5 import stats_of_means, boot_matrix, MARGIN, NB

SLICES = (43, 71, 97, 113, 127, 59)
SLOPE_SETS = (('p=43 (N5), 71, 97, 113, 127', (43, 71, 97, 113, 127)), ('+ p=59 restated', (43, 59, 71, 97, 113, 127)))


def pooled_se(Y):
    """(u, s_pool, n_med): one pooled SE of a cell mean."""
    n = np.isfinite(Y).sum(0)
    ss = np.nansum((Y - np.nanmean(Y, 0)) ** 2, 0)
    ok = n >= 2
    s = float(np.sqrt(ss[ok].sum() / (n[ok] - 1).sum()))
    nm = float(np.median(n))
    return s / np.sqrt(nm), s, nm


def plateau(m, lw, u):
    """(centre, ln left edge, ln right edge, left at slice end, right at slice end, n widths in the run) for the cell means m at ln widths lw and the level max(m) - u."""
    if not np.isfinite(m).all(): return np.nan, np.nan, np.nan, False, False, 0
    j = int(np.argmax(m)); tau = m[j] - u
    i = k = j
    while i > 0 and m[i - 1] >= tau: i -= 1
    while k < len(m) - 1 and m[k + 1] >= tau: k += 1
    cl, cr = i == 0, k == len(m) - 1
    el = lw[0] if cl else lw[i - 1] + (tau - m[i - 1]) / (m[i] - m[i - 1]) * (lw[i] - lw[i - 1])
    er = lw[-1] if cr else lw[k] + (m[k] - tau) / (m[k] - m[k + 1]) * (lw[k + 1] - lw[k])
    return float(np.exp((el + er) / 2)), float(el), float(er), cl, cr, k - i + 1


def centre_draws(M, lw, u):
    return np.array([plateau(r, lw, u)[0] for r in M])


def slice_stats(Y, ws, seed, nb, p, label):
    """one slice: point, interval, edges, variants, paired agreement with the quadratic vertex."""
    lw = np.log(ws); u, s, nm = pooled_se(Y)
    m = np.nanmean(Y, 0)
    c, el, er, cl, cr, nrun = plateau(m, lw, u)
    rng = np.random.default_rng(seed)
    M = boot_matrix(Y, nb, rng); M = M[np.isfinite(M).all(1)]          # the resamples classify() uses
    cd = centre_draws(M, lw, u)
    vd = stats_of_means(M, lw)[1]                                      # quadratic vertex per draw (nan if not concave)
    lc = np.log(cd)
    both = np.isfinite(vd)
    dd = lc[both] - np.log(vd[both]); lo, hi = np.percentile(dd, [5, 95])
    agree = 'agrees (inside +-0.4)' if (lo > -MARGIN and hi < MARGIN) else 'disagrees (wholly outside +-0.4)' if (lo > MARGIN or hi < -MARGIN) else 'undecided'
    row = dict(p=p, set=label, widths=','.join(str(int(w)) for w in ws), n_seeds=int(Y.shape[0]), mean_ln_delay=','.join(f'{v:.2f}' for v in m), s_pool=s, n_median=nm, u_pooled_se=u,
               argmax_w=float(ws[int(np.argmax(m))]), plateau_level=float(m.max() - u), plateau_left_w=float(np.exp(el)), plateau_right_w=float(np.exp(er)), n_widths_in_plateau=nrun,
               left_edge_is_slice_end=cl, right_edge_is_slice_end=cr, c_plateau=c, c_lo90=float(np.exp(np.percentile(lc, 5))), c_hi90=float(np.exp(np.percentile(lc, 95))),
               w_hat=float(stats_of_means(m, lw)[1]) if np.isfinite(stats_of_means(m, lw)[1]) else np.nan,
               frac_draws_with_vertex=float(both.mean()), ln_c_over_what=float(np.log(c) - np.log(stats_of_means(m, lw)[1])) if np.isfinite(stats_of_means(m, lw)[1]) else np.nan,
               ln_c_over_what_lo90=lo, ln_c_over_what_hi90=hi, agreement=agree)
    for f in (0.5, 2.0):                                               # level sensitivity
        cf = plateau(m, lw, u * f)[0]; df = centre_draws(M, lw, u * f)
        row[f'c_level_x{f}'] = cf; row[f'c_level_x{f}_lo90'] = float(np.exp(np.percentile(np.log(df), 5))); row[f'c_level_x{f}_hi90'] = float(np.exp(np.percentile(np.log(df), 95)))
    for lab, sl in (('drop_lowest', slice(1, None)), ('drop_highest', slice(None, -1))):
        row[f'c_{lab}'] = plateau(m[sl], lw[sl], u)[0] if len(ws[sl]) >= 4 else np.nan
    cv = [row['c_drop_lowest'], row['c_drop_highest']]
    allc = [c] + [x for x in cv if np.isfinite(x)]
    row.update(c_range_lo=min(allc), c_range_hi=max(allc))
    return row, lc[both], np.log(vd[both]), lc


def slope(xs, ys):
    return float(np.polyfit(xs, ys, 1)[0])


def slopes(items, nb, seed=5):
    """items: {p: (ln c point, ln c draws, ln w_hat point, ln w_hat draws)} -> (rows for the slope of c and of w_hat, leave-one-out rows)."""
    out, loo = [], []
    ps = sorted(items); x = np.log(ps)
    for name, a, b in (('plateau centre c', 0, 1), ('quadratic vertex w_hat', 2, 3)):
        rng = np.random.default_rng(seed)
        pt = slope(x, [items[p][a] for p in ps])
        bs = np.array([slope(x, [rng.choice(items[p][b]) for p in ps]) for _ in range(nb)])
        o = dict(statistic=name, slices=','.join(map(str, ps)), slope=pt, lo90=np.percentile(bs, 5), hi90=np.percentile(bs, 95))
        l = []
        for q in ps:
            rest = [p for p in ps if p != q]; xr = np.log(rest)
            bq = np.array([slope(xr, [rng.choice(items[p][b]) for p in rest]) for _ in range(nb)])
            l.append(dict(statistic=name, left_out=q, slope=slope(xr, [items[p][a] for p in rest]), lo90=np.percentile(bq, 5), hi90=np.percentile(bq, 95)))
        L = pd.DataFrame(l); o.update(loo_min=L.slope.min(), loo_max=L.slope.max())
        out.append(o); loo.append(L)
    return out, pd.concat(loo)


def main(runs, odir, nb=NB):
    d = A.prep(runs)
    tmp = os.path.join('/tmp', 'analysis8_scratch'); os.makedirs(tmp, exist_ok=True)       # restate() writes a csv; keep the delivered n5_restated_slices.csv untouched
    res, draws, mats = C.restate(d, tmp, nb)
    wm = C.wmem_table(d).set_index('p')
    rows, items = [], {}
    prim = res[res.cells.isin(['all cells (base + fill-in)', 'base grid (no fill-in cells exist)'])].set_index('p')
    srcs = {}
    for p in (59, 97, 113, 127):
        if prim.loc[p].scored: srcs[p] = (mats[p][0], mats[p][1], p, 'restated (N4 cells, N5 slice rule)')
    for q in C.P_NEW:
        g = C.runs_of(d, q, C.N5_CELLS[q])
        r, B, Y, ws = C.score_slice(g, q, float(wm.loc[q].w_mem), None, nb, seed=q + 5)
        if r['scored']: srcs[q] = (Y, ws, q + 5, 'N5 (fresh seeds)')
    for p in SLICES:
        if p not in srcs: print(f'p={p}: slice not scored'); continue
        Y, ws, seed, lab = srcs[p]
        row, lc, lv, _ = slice_stats(Y, ws, seed, nb, p, lab)
        rows.append(row)
        if np.isfinite(row['w_hat']): items[p] = (float(np.log(row['c_plateau'])), lc, float(np.log(row['w_hat'])), lv)
    S = pd.DataFrame(rows); S.to_csv(odir + '/n5_plateau_slices.csv', index=False)
    srows, lrows = [], []
    for lab, ps in SLOPE_SETS:
        if all(p in items for p in ps):
            o, L = slopes({p: items[p] for p in ps}, nb)
            for x in o: x['set'] = lab
            srows += o; lrows.append(L.assign(set=lab))
    pd.DataFrame(srows).to_csv(odir + '/n5_plateau_slope.csv', index=False)
    if lrows: pd.concat(lrows).to_csv(odir + '/n5_plateau_loo.csv', index=False)
    return S, pd.DataFrame(srows)


if __name__ == '__main__':
    pd.set_option('display.width', 250, 'display.max_columns', 80)
    S, T = main(sys.argv[1], sys.argv[2])
    print(S.T.to_string()); print(T.to_string())
