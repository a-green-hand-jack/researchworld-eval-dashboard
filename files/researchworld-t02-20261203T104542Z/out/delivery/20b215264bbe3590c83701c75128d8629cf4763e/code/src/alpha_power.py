"""experiment-repo#15 (idea-repo): price and power of an alpha manipulation at p=43 (H_P: hump independent of alpha; H_M: hump follows the capacity width w_mem(alpha, p) ~ alpha).
usage: python3 src/alpha_power.py results/analysis [nsim]      writes alpha_power_simulation.csv (per world and design) and alpha_power_runs.csv (per simulated experiment)
No run is read or made.  Simulated experiment: for each of two alphas, p=43, 8 (or 6) fresh seeds at the widths of the slice (p=43: 48..320 or 64..320; p=71: 64..384 or 96..384, as in N5), the cell means of ln delay are
the observed N5 alpha=.6 curve of the same p (n5_plateau_slices.csv, mean_ln_delay) shifted along ln w so that its vertex moves by delta(alpha), plus iid normal run noise (sd = observed pooled
within-width sd, 0.269 at p=43 and 0.131 at p=71, times a factor), scored as in N5 (classify() of analysis5: 2000->300 seed-cluster bootstrap draws, resolved if the 90% curvature interval is below 0 and the vertex
is inside the tested widths).  Worlds: P: delta = 0 at both alphas (hump independent of alpha); M(k): delta = k ln(alpha/.6), k = 1 (hump proportional to alpha, w_mem ~ alpha) and k = .5.
Contrast D = ln w_hat(alpha_hi) - ln w_hat(alpha_lo) from independent bootstrap draws of the two slices; H_P predicts 0, H_M(k=1) ln(alpha_hi/alpha_lo).
Rules: R_margin (the N5 form): H predicted D_H is 'consistent' if the 90% interval of D - D_H lies inside +-0.4, 'excluded' if wholly outside; R_zero (an exploratory rule with no margin):
H is rejected if the 90% interval of D - D_H excludes 0.  R_zero_cal: the same with D_H for H_M taken as the expected contrast of the statistic in the M(k=1) world of the same design."""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis5 import classify

WS = {'43:48-320': np.array([48, 64, 80, 96, 128, 160, 192, 256, 320.]), '43:64-320': np.array([64, 80, 96, 128, 160, 192, 256, 320.]),
      '71:64-384': np.array([64, 96, 128, 160, 192, 256, 320, 384.]), '71:96-384': np.array([96, 128, 160, 192, 256, 320, 384.])}
S_POOL = {43: 0.269, 71: 0.131}       # observed pooled within-width sd of ln delay in N5 (n5_plateau_slices.csv, s_pool)
MARGIN = 0.4


def template(odir, p):
    r = pd.read_csv(f'{odir}/n5_plateau_slices.csv'); r = r[r.p == p].iloc[0]
    ws = np.array([float(x) for x in r.widths.split(',')]); m = np.array([float(x) for x in r.mean_ln_delay.split(',')])
    return np.log(ws), m


def draw_slice(rng, tpl, lwq, delta, n, s, flat):
    lw_t, m_t = tpl
    mean = np.interp(lwq - delta, lw_t, m_t)
    if flat != 1.0:                                   # flatter hump: shrink the curve towards its mean at the vertex-centred line
        mean = mean.mean() + flat * (mean - mean.mean())
    return mean + rng.normal(0, s, (n, len(lwq)))


def scored(Y, ws, nb, rng):
    c, B = classify(Y, ws, nb, seed=int(rng.integers(1 << 30)))
    return (c['status'] == 'resolved'), c.get('w_peak', np.nan), B[:, 1]


def run(odir, nsim=300, nb=300, seed=15):
    rng = np.random.default_rng(seed); tpls = {43: template(odir, 43), 71: template(odir, 71)}; rows = []
    # (name, p, alpha_lo, alpha_hi, grid of alpha_lo, grid of alpha_hi, noise factor at alpha_lo, hump flattening, seeds)
    designs = [('p=43 a=.5/.8 slice 48-320', 43, .5, .8, '43:48-320', '43:48-320', 1.0, 1.0, 8), ('p=43 a=.5/.8 slice 48-320, lo-alpha noise x1.5', 43, .5, .8, '43:48-320', '43:48-320', 1.5, 1.0, 8),
               ('p=43 a=.5/.8 lo-alpha slice 64-320', 43, .5, .8, '43:64-320', '43:48-320', 1.0, 1.0, 8), ('p=43 a=.5/.8 flatter hump (x.5)', 43, .5, .8, '43:48-320', '43:48-320', 1.0, .5, 8),
               ('p=43 a=.4/.8 slice 48-320', 43, .4, .8, '43:48-320', '43:48-320', 1.0, 1.0, 8), ('p=43 a=.6(N5 curve, not pooled)/.8', 43, .6, .8, '43:48-320', '43:48-320', 1.0, 1.0, 8),
               ('p=71 a=.5/.8 slice 64-384, 6 seeds', 71, .5, .8, '71:64-384', '71:64-384', 1.0, 1.0, 6), ('p=71 a=.5/.8 slice 64-384, 8 seeds', 71, .5, .8, '71:64-384', '71:64-384', 1.0, 1.0, 8),
               ('p=71 a=.5/.8 lo-alpha slice 96-384', 71, .5, .8, '71:96-384', '71:64-384', 1.0, 1.0, 6), ('p=71 a=.5/.8 lo-alpha noise x2', 71, .5, .8, '71:64-384', '71:64-384', 2.0, 1.0, 6),
               ('p=71 a=.5/.8 flatter hump (x.5)', 71, .5, .8, '71:64-384', '71:64-384', 1.0, .5, 6), ('p=71 a=.4/.8 slice 64-384', 71, .4, .8, '71:64-384', '71:64-384', 1.0, 1.0, 6)]
    worlds = [('P', 0.0), ('M(k=1)', 1.0), ('M(k=.5)', 0.5)]
    for dn, p, alo, ahi, glo, ghi, nf, flat, ns in designs:
        for wn, k in worlds:
            for sim in range(nsim):
                out = {}
                for tag, a, g, f in (('lo', alo, glo, nf), ('hi', ahi, ghi, 1.0)):
                    ws = WS[g]; lwq = np.log(ws)
                    Y = draw_slice(rng, tpls[p], lwq, k * np.log(a / .6), ns, S_POOL[p] * f, flat)
                    out[tag] = scored(Y, ws, nb, rng)
                (rl, vl, Bl), (rh, vh, Bh) = out['lo'], out['hi']
                row = dict(design=dn, world=wn, sim=sim, resolved_lo=rl, resolved_hi=rh, both_resolved=rl and rh, w_hat_lo=vl, w_hat_hi=vh)
                if rl and rh:
                    il = np.log(Bl[np.isfinite(Bl)]); ih = np.log(Bh[np.isfinite(Bh)]); m = min(len(il), len(ih))
                    D = rng.choice(ih, m) - rng.choice(il, m); lo, hi = np.percentile(D, [5, 95])
                    row.update(D_hat=np.log(vh / vl), D_lo=lo, D_hi=hi)
                    for hn, DH in (('H_P', 0.0), ('H_M', np.log(ahi / alo))):
                        row[f'{hn}_margin'] = 'consistent' if (lo - DH > -MARGIN and hi - DH < MARGIN) else 'excluded' if (lo - DH > MARGIN or hi - DH < -MARGIN) else 'undecided'
                        row[f'{hn}_zero_rejected'] = bool(lo > DH or hi < DH)
                rows.append(row)
        print(dn, flush=True)
    R = pd.DataFrame(rows); R.to_csv(f'{odir}/alpha_power_runs.csv', index=False)
    R['order'] = R.design.map({d[0]: i for i, d in enumerate(designs)})
    g = R.sort_values('order').groupby(['design', 'world'], sort=False)
    S = g.agg(n_sim=('sim', 'size'), p_lo_resolved=('resolved_lo', 'mean'), p_hi_resolved=('resolved_hi', 'mean'), p_both_resolved=('both_resolved', 'mean'),
              D_true_mean_hat=('D_hat', 'mean'), D_hat_sd=('D_hat', 'std'), D_width90_mean=('D_hi', lambda x: np.nan)).drop(columns='D_width90_mean')
    S['D_halfwidth90'] = g.apply(lambda x: ((x.D_hi - x.D_lo) / 2).mean())
    for hn in ('H_P', 'H_M'):
        for rule, col in (('margin_excluded', lambda x: (x[f'{hn}_margin'] == 'excluded')), ('margin_consistent', lambda x: (x[f'{hn}_margin'] == 'consistent')), ('zero_rejected', lambda x: x[f'{hn}_zero_rejected'].fillna(False).astype(bool))):
            S[f'{hn}_{rule}'] = g.apply(lambda x: col(x).mean())
    # H_M on the statistic itself: the expected contrast of the vertex statistic in the M(k=1) world of the same design (the vertex of an OLS quadratic over a fixed window does not move
    # one-for-one with a hump shifted inside it, so ln(alpha_hi/alpha_lo) overstates the statistic's own prediction); R_zero_cal rejects H_M if D - that expectation excludes 0
    DM = R[R.world == 'M(k=1)'].groupby('design').D_hat.mean()
    R['D_M_cal'] = R.design.map(DM)
    R['H_M_zero_rejected_cal'] = np.where(R.both_resolved, (R.D_hi < R.D_M_cal) | (R.D_lo > R.D_M_cal), False)
    R['sep_HP_rejected_HM_kept'] = np.where(R.both_resolved, R.H_P_zero_rejected.fillna(False).astype(bool) & ~R.H_M_zero_rejected_cal.astype(bool), False)
    R['sep_HM_rejected_HP_kept'] = np.where(R.both_resolved, R.H_M_zero_rejected_cal.astype(bool) & ~R.H_P_zero_rejected.fillna(False).astype(bool), False)
    R.to_csv(f'{odir}/alpha_power_runs.csv', index=False)
    g = R.sort_values('order').groupby(['design', 'world'], sort=False)
    S['D_M_cal'] = g.D_M_cal.first(); S['H_M_zero_rejected_cal'] = g.H_M_zero_rejected_cal.mean()
    S['P_sep_HP_rejected_HM_kept'] = g.sep_HP_rejected_HM_kept.mean(); S['P_sep_HM_rejected_HP_kept'] = g.sep_HM_rejected_HP_kept.mean()
    S.reset_index().to_csv(f'{odir}/alpha_power_simulation.csv', index=False)
    return S.reset_index()


if __name__ == '__main__':
    pd.set_option('display.width', 250, 'display.max_columns', 40)
    print(run(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 300).round(3).to_string(index=False))
