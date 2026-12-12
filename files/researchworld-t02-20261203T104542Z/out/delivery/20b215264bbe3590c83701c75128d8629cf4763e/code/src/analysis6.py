"""N4 item 6 (idea-repo#8, Brief rev 13), descriptive: which part of the delay carries the hump?  usage: python3 src/analysis6.py results/main_runs.csv results/analysis
For each alpha=.6 slice of analysis5 (the frozen grid of p=59/97/113/127/43; E1-style fill-ins excluded) and each width, over the outcome-C runs:
   t_fit = t_fit99, onset = t_gen50 - t_fit99 (test accuracy reaches .5 after train accuracy reached .99), rise = t_gen99 - t_gen50, delay = onset + rise  (steps).
Cell means of the four quantities (and of ln delay), the share of the delay carried by the onset, and the exact additive decomposition of the change of the cell-mean delay
between the lowest width and the cell-mean argmax (rising side) and between the argmax and the highest width (falling side) into its onset and rise parts.
No inference: the rows are descriptive.  The slice-dependent b (t_gen ~ w^-b) is read from ab_table.csv (analysis4) and copied beside them.
Outputs: n4_onset_rise.csv (per slice and width), n4_onset_rise_sides.csv (per slice: the decomposition).
"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analysis2 as A
import analysis5 as M

d = A.prep(sys.argv[1]); odir = sys.argv[2]
rows, sides = [], []
for p in (59, 97, 113, 127, 43):
    g = M.slice_frame(d, p)
    g = g[g.has_delay & (g.out == 'C')].copy()
    if not len(g):
        continue
    g['onset'] = g.t_gen50 - g.t_fit99
    g['rise'] = g.t_gen99 - g.t_gen50
    g['dly'] = g.t_gen99 - g.t_fit99
    assert np.allclose(g.onset + g.rise, g.dly)
    cm = g.groupby('w').agg(n=('rep', 'size'), t_fit=('t_fit99', 'mean'), onset=('onset', 'mean'), rise=('rise', 'mean'), delay=('dly', 'mean'),
                            mean_ln_delay=('ln_delay', 'mean'), frac_onset_le0=('onset', lambda x: float((x <= 0).mean())),
                            t_gen50=('t_gen50', 'mean'), t_gen99=('t_gen99', 'mean')).reset_index()
    cm['onset_share_of_delay'] = cm.onset / cm.delay
    cm.insert(0, 'p', p)
    rows.append(cm)
    w = cm.w.values; k = int(np.argmax(cm.delay.values))
    for side, a, b in (('rising: lowest width -> cell-mean argmax', 0, k), ('falling: cell-mean argmax -> highest width', k, len(w) - 1)):
        if a == b:
            continue
        dd = cm.delay[b] - cm.delay[a]; do = cm.onset[b] - cm.onset[a]; dr = cm.rise[b] - cm.rise[a]; dt = cm.t_fit[b] - cm.t_fit[a]
        sides.append(dict(p=p, side=side, w_from=w[a], w_to=w[b], d_delay=dd, d_onset=do, d_rise=dr, onset_part_of_change=do / dd if dd else np.nan,
                          rise_part_of_change=dr / dd if dd else np.nan, d_t_fit=dt, d_ln_onset=np.log(cm.onset[b] / cm.onset[a]) if min(cm.onset[a], cm.onset[b]) > 0 else np.nan,
                          d_ln_rise=np.log(cm.rise[b] / cm.rise[a]), d_ln_delay=np.log(cm.delay[b] / cm.delay[a]), argmax_w=w[k]))
R = pd.concat(rows); S = pd.DataFrame(sides)
ab = pd.read_csv(odir + '/ab_table.csv')
R.to_csv(odir + '/n4_onset_rise.csv', index=False); S.to_csv(odir + '/n4_onset_rise_sides.csv', index=False)
pd.set_option('display.width', 250, 'display.max_columns', 40)
print(R.round(2).to_string()); print(S.round(2).to_string())
print(ab[ab.alpha.round(2) == 0.6][['slice', 'p', 'window', 'b_status', 'a_est', 'b_est', 'b_lo90', 'b_hi90']].round(2).to_string())
