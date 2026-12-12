"""POST HOC sensitivity of the alpha test at p=71 (review 15, experiment-repo#20 items 1-2).  Written after the A71add cells were read: nothing here is registered, nothing changes the registered verdict (analysis9 'final', rule t95).
usage: python3 src/analysis10.py results/main_runs.csv results/analysis <part> [nsim]
parts:
  grid    (item 1) the grid range of D_hat: the registered rule (t95 interval) applied with the lowest / the highest width of each arm's slice dropped, on the data (a10_grid_data.csv) and on simulated experiments:
          E[D_hat | k], false rejection of the true law, power (a10_grid_sim.csv).  A law's value is taken (i) from the full-grid calibration (the rule as registered, applied to the dropped grid) and (ii) from the dropped grid's own calibration.
  curv    (item 2) template curvature x0.5 and x2 (the deviation of the N5 alpha=.6 p=71 curve from its maximum is scaled): E[D_hat | k] and the calibrated k_hat of the data through each curve; false rejection with the full-grid calibration of the registered template (a10_curv_sim.csv, a10_curv_data.csv)
          usage: ... curv [nsim] [scale]   (scale 0.5 or 2; both when omitted)
  loc     (review 16 item 2) location statistics beside the vertex: cell-mean argmax, rising-edge crossing of (max - thr) for thr .3/.4/.5 (linear interpolation in ln w), the least-squares common shift of the two mean curves (arm .8 against arm .5, free level); D and 90% seed-bootstrap interval of each (a10_loc.csv)
  skew    (review 16 item 1) shape sensitivity: each arm's OBSERVED mean curve is the true curve of its arm, arm .8's shifted so that a location statistic (edge .3/.4/.5, LS common shift) is the same at both alpha; E[D_hat] of the vertex, P(H_P excluded by t95), P(D_hat >= observed), calibrated k (a10_skew.csv)
No run is read by the simulations of grid/curv; the data parts use the A71add slices exactly as analysis9.final builds them."""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analysis2 as A
import analysis9 as N
from analysis5 import classify

LA, T_CRIT = N.LA, N.RULE_T
KS = [0, 0.25, 0.5, 0.75, 1.0, 1.25]


def slices(d):
    out = {}
    for a in (.5, .8):
        Y, ws, _ = N.arm_slice(N.arm_runs(d, a)); out[a] = (Y, ws)
    return out


def variant_slices(S, var):
    sl = {'full': slice(None), 'drop lowest': slice(1, None), 'drop highest': slice(None, -1)}[var]
    return {a: (S[a][0][:, sl], S[a][1][sl]) for a in S}


def d_stat(S5, S8, nb, seed):
    (Y5, w5), (Y8, w8) = S5, S8
    c5, B5 = classify(Y5, w5, nb, seed); c8, B8 = classify(Y8, w8, nb, seed + 1)
    if c5['status'] != 'resolved' or c8['status'] != 'resolved': return None
    rng = np.random.default_rng(seed + 2)
    i5 = np.log(B5[np.isfinite(B5[:, 1]), 1]); i8 = np.log(B8[np.isfinite(B8[:, 1]), 1])
    DD = rng.choice(i8, 20000) - rng.choice(i5, 20000)
    D = np.log(c8['w_peak'] / c5['w_peak'])
    return dict(w5=c5['w_peak'], w8=c8['w_peak'], D=D, sd=float(DD.std(ddof=1)), lo=D - T_CRIT * DD.std(ddof=1), hi=D + T_CRIT * DD.std(ddof=1))


def inv(C, D):
    C = C.sort_values('k'); return float(np.interp(D, C.E.values, C.k.values, left=np.nan, right=np.nan))


def worlds_for(odir, which):
    h = pd.read_csv(f'{odir}/a9_hm_range.csv'); h = h[h.frac == .5].iloc[0]
    w = {f'k={k}': (k * np.log(.5 / .6), k * np.log(.8 / .6)) for k in which}
    for nm, (a5, a8) in N.HM_CORNERS(h).items(): w[nm] = (np.log(a5 / 64.0), np.log(a8 / 64.0))
    return w


def run_world(T, dl, dh, nsim, seed, ws5, ws8):
    return N.sim_world(None, T, dl, dh, nsim, 300, seed, ws_lo=ws5, ws_hi=ws8)


def calib(R):
    b = R[R.both]; return b.D.mean(), b.D.std(ddof=1), float(R.both.mean())


def reject(R, DH):
    b = R[R.both]; return float((np.abs(b.D - DH) > T_CRIT * b.sd).sum() / len(R))      # not-both-resolved experiments count as no rejection, as in analysis9.rules_reject


def part_grid(d, odir, nsim):
    S = slices(d); rows = []
    for var in ('full', 'drop lowest', 'drop highest'):
        V = variant_slices(S, var); r = d_stat(V[.5], V[.8], 2000, 7100)
        rows.append(dict(variant=var, widths_5=','.join(str(int(w)) for w in V[.5][1]), widths_8=','.join(str(int(w)) for w in V[.8][1]), **(r or dict(w5=np.nan))))
    G = pd.DataFrame(rows)
    T = N.tpl(odir); ws = N.WS_SIM; base = {'full': (ws, ws), 'drop lowest': (ws[1:], ws[1:]), 'drop highest': (ws[:-1], ws[:-1])}
    # arm .5's real slice starts at 48, arm .8's at 64: the simulated grids follow the realised ones (arm .5 gets 48 in front)
    ws5 = np.array([48.] + list(ws)); realised = {'full': (ws5, ws), 'drop lowest': (ws5[1:], ws[1:]), 'drop highest': (ws5[:-1], ws[:-1])}
    W = worlds_for(odir, [0, .25, .5, .75, 1.0, 1.25])
    sim = []; Cal = {}
    for gi, (var, (w5, w8)) in enumerate(realised.items()):
        res = {}
        for i, (wn, (dl, dh)) in enumerate(W.items()):
            R = run_world(T, dl, dh, nsim, 5000 + 100 * gi + i, w5, w8); res[wn] = R; E, sd, pb = calib(R)
            sim.append(dict(grid=var, world=wn, E_D_hat=E, sd_D_hat=sd, p_both_resolved=pb))
        Cal[var] = (res, pd.DataFrame([dict(k=float(wn[2:]), E=calib(R)[0]) for wn, R in res.items() if wn.startswith('k=')]))
    S_ = pd.DataFrame(sim); Sg = S_.set_index(['grid', 'world'])
    out = []
    for var, (res, Ck) in Cal.items():
        for tw in ('k=0', 'k=0.5', 'M_meas', 'M_lo'):
            for law in ('k=0', 'k=0.5', 'M_meas', 'M_lo'):
                own = Sg.loc[(var, law), 'E_D_hat']; reg = Sg.loc[('full', law), 'E_D_hat']
                out.append(dict(grid=var, true_world=tw, law_tested=law, E_law_own_grid=own, E_law_full_grid=reg, rejected_with_own=reject(res[tw], own), rejected_with_full_grid_value=reject(res[tw], reg), is_true_law=tw == law,
                                p_both_resolved=Sg.loc[(var, tw), 'p_both_resolved']))
    pd.DataFrame(out).to_csv(f'{odir}/a10_grid_sim.csv', index=False); S_.to_csv(f'{odir}/a10_grid_calibration.csv', index=False)
    # data: k_hat through own-grid calibration, verdict per law with own-grid and full-grid values
    drows = []
    for _, r in G.iterrows():
        if not np.isfinite(r.w5): continue
        Ck = Cal[r.variant][1]
        row = dict(variant=r.variant, w5=r.w5, w8=r.w8, D_hat=r.D, sd_boot=r.sd, lo=r.lo, hi=r.hi, k_hat_raw=r.D / LA, k_hat_cal_own=inv(Ck, r.D), k_lo_cal_own=inv(Ck, r.lo), k_hi_cal_own=inv(Ck, r.hi))
        for law in ('k=0', 'k=0.5', 'M_meas', 'M_lo', 'M_c3', 'M_hi'):
            if (r.variant, law) in Sg.index:
                own = Sg.loc[(r.variant, law), 'E_D_hat']; reg = Sg.loc[('full', law), 'E_D_hat']
                row[f'{law}_verdict_own'] = 'consistent' if r.lo <= own <= r.hi else 'excluded'; row[f'{law}_verdict_fullcal'] = 'consistent' if r.lo <= reg <= r.hi else 'excluded'
        drows.append(row)
    pd.DataFrame(drows).to_csv(f'{odir}/a10_grid_data.csv', index=False)
    print(pd.DataFrame(drows).round(3).T.to_string())
    print(pd.DataFrame(out).round(3).to_string(index=False))


def part_curv(d, odir, nsim, scales):
    T0 = N.tpl(odir); S = slices(d); r0 = d_stat(S[.5], S[.8], 2000, 7100); sim = []; drows = []
    ws = N.WS_SIM; ws5 = np.array([48.] + list(ws)); W = worlds_for(odir, KS)
    # registered full-grid calibration for the 'rule as applied' false-rejection
    base = {}
    for i, (wn, (dl, dh)) in enumerate(W.items()):
        R = run_world(T0, dl, dh, nsim, 6000 + i, ws5, ws); base[wn] = R
    Eb = {wn: calib(R)[0] for wn, R in base.items()}
    for si, sc in enumerate(scales):
        lw, m = T0; pk = m.max(); T = (lw, pk + sc * (m - pk)); res = {}
        for i, (wn, (dl, dh)) in enumerate(W.items()):
            R = run_world(T, dl, dh, nsim, 6500 + 100 * si + i, ws5, ws); res[wn] = R; E, sd, pb = calib(R)
            sim.append(dict(curvature_scale=sc, world=wn, E_D_hat=E, sd_D_hat=sd, p_both_resolved=pb, E_D_hat_registered_template=Eb[wn]))
        for tw in ('k=0', 'k=0.5', 'M_meas', 'M_lo'):
            for law in ('k=0', 'k=0.5', 'M_meas', 'M_lo'):
                own = calib(res[law])[0]
                sim.append(dict(curvature_scale=sc, true_world=tw, law_tested=law, rejected_with_own_calibration=reject(res[tw], own), rejected_with_registered_calibration=reject(res[tw], Eb[law]), is_true_law=tw == law, p_both_resolved=float(res[tw].both.mean())))
        Ck = pd.DataFrame([dict(k=float(wn[2:]), E=calib(R)[0]) for wn, R in res.items() if wn.startswith('k=')])
        drows.append(dict(curvature_scale=sc, D_hat=r0['D'], k_hat_cal=inv(Ck, r0['D']), k_lo_cal=inv(Ck, r0['lo']), k_hi_cal=inv(Ck, r0['hi'])))
    tag = '_'.join(str(s) for s in scales)
    pd.DataFrame(sim).to_csv(f'{odir}/a10_curv_sim_{tag}.csv', index=False); pd.DataFrame(drows).to_csv(f'{odir}/a10_curv_data_{tag}.csv', index=False)
    print(pd.DataFrame(drows).round(3).to_string(index=False)); print(pd.DataFrame(sim).round(3).to_string(index=False))


# ------------------------------------------------------------------ review 16: location statistics and shape sensitivity (post hoc)
THR = (0.3, 0.4, 0.5)


def edge(m, lw, thr):
    """rising-edge crossing (ln w) of level max(m) - thr: last width left of the argmax below the level, linear interpolation to the next; nan if the first width is already at or above the level."""
    j = int(np.nanargmax(m)); lev = m[j] - thr
    for i in range(j - 1, -1, -1):
        if m[i] < lev: return lw[i] + (lev - m[i]) / (m[i + 1] - m[i]) * (lw[i + 1] - lw[i])
    return np.nan


def ls_shift(m5, lw5, m8, lw8, grid=np.linspace(-0.8, 0.8, 161)):
    """shift delta (ln w) of arm .8's mean curve against arm .5's (curve .8(x) ~ curve .5(x - delta) + b, b free) minimising the squared difference at arm .8's widths; arm .5's curve is interpolated, extrapolated linearly (analysis9.curve)."""
    best = (np.inf, np.nan)
    for dl in grid:
        f = N.curve(lw8, lw5, m5, dl); b = (m8 - f).mean(); sse = ((m8 - f - b) ** 2).sum()
        if sse < best[0]: best = (sse, dl)
    return best[1]


HS = (0.35, 0.5)                                                          # bandwidths (ln w) of the smoothed argmax


def smooth_argmax(m, lw, h, n=400):
    """argmax (ln w) of the local-linear Gaussian-kernel smooth (bandwidth h in ln w) of the cell means, searched on a fine grid over the slice's own ln-width range."""
    xs = np.linspace(lw.min(), lw.max(), n); best = (-np.inf, np.nan)
    for x in xs:
        k = np.exp(-0.5 * ((lw - x) / h) ** 2); s0, s1, s2 = k.sum(), (k * (lw - x)).sum(), (k * (lw - x) ** 2).sum()
        v = ((s2 - s1 * (lw - x)) * k * m).sum() / (s0 * s2 - s1 ** 2)
        if v > best[0]: best = (v, x)
    return best[1]


def loc_stats(Y5, w5, Y8, w8, u=None):
    """dict name -> (ln location at .5, ln location at .8, D = difference) for one set of two mean curves.  u: plateau level of analysis8 per arm (fixed at the observed pooled SE of each arm when bootstrapping)."""
    lw5, lw8 = np.log(w5), np.log(w8); m5, m8 = np.nanmean(Y5, 0), np.nanmean(Y8, 0)
    if u is None: u = (N.P8.pooled_se(Y5)[0], N.P8.pooled_se(Y8)[0])
    out = {'argmax': (lw5[np.nanargmax(m5)], lw8[np.nanargmax(m8)])}
    out['plateau_c'] = tuple(np.log(N.P8.plateau(m, lw, uu)[0]) for m, lw, uu in ((m5, lw5, u[0]), (m8, lw8, u[1])))
    for h in HS: out[f'smax{h}'] = (smooth_argmax(m5, lw5, h), smooth_argmax(m8, lw8, h))
    for t in THR: out[f'edge{t}'] = (edge(m5, lw5, t), edge(m8, lw8, t))
    r = {k: (a, b, b - a) for k, (a, b) in out.items()}
    r['ls_shift'] = (np.nan, np.nan, ls_shift(m5, lw5, m8, lw8))
    return r


def part_loc(d, odir, nb=2000, seed=1601):
    S = slices(d); (Y5, w5), (Y8, w8) = S[.5], S[.8]; rng = np.random.default_rng(seed)
    obs = loc_stats(Y5, w5, Y8, w8); draws = {k: [] for k in obs}; u = (N.P8.pooled_se(Y5)[0], N.P8.pooled_se(Y8)[0])
    for _ in range(nb):
        r = loc_stats(Y5[rng.integers(0, len(Y5), len(Y5))], w5, Y8[rng.integers(0, len(Y8), len(Y8))], w8, u)
        for k in obs: draws[k].append([*r[k]])
    c0, _ = classify(Y5, w5, 10, 1); c1, _ = classify(Y8, w8, 10, 1)
    rows = [dict(statistic='quadratic vertex (registered primary)', thr=np.nan, loc_5=c0['w_peak'], loc_8=c1['w_peak'], D=np.log(c1['w_peak'] / c0['w_peak']), D_lo90=np.nan, D_hi90=np.nan, n_boot_defined=np.nan, note='registered; t95 interval [0.123, 0.226] in a9_D.csv')]
    for k, (a, b, D) in obs.items():
        B = np.array(draws[k]); ok = np.isfinite(B[:, 2]); lo, hi = np.percentile(B[ok, 2], [5, 95]) if ok.any() else (np.nan, np.nan)
        rows.append(dict(statistic={'argmax': 'cell-mean argmax', 'plateau_c': 'plateau centre c (analysis8, level max - pooled SE)', 'smax0.35': 'smoothed argmax, local-linear Gaussian kernel h=0.35 ln w', 'smax0.5': 'smoothed argmax, local-linear Gaussian kernel h=0.5 ln w', 'ls_shift': 'least-squares common shift of the mean curves'}.get(k, f'rising-edge crossing of max - {k[4:]}'), thr=float(k[4:]) if k.startswith('edge') else np.nan,
                         loc_5=np.exp(a) if np.isfinite(a) else np.nan, loc_8=np.exp(b) if np.isfinite(b) else np.nan, D=D, D_lo90=lo, D_hi90=hi, n_boot_defined=float(ok.mean()),
                         note=f'post hoc (review 16); 90% = seed-cluster bootstrap percentile, arms independent, {nb} draws'))
    R = pd.DataFrame(rows); R['k_raw'] = R.D / LA; R.to_csv(f'{odir}/a10_loc.csv', index=False); print(R.round(3).to_string(index=False)); return R


def sim_two(T5, T8, ws5, ws8, d5, d8, n5, n8, nsim, nb, seed, noise5, noise8):
    rng = np.random.default_rng(seed); rows = []
    for s in range(nsim):
        rl, vl, Bl = N.sim_arm(rng, T5, ws5, d5, n5, noise5, nb); rh, vh, Bh = N.sim_arm(rng, T8, ws8, d8, n8, noise8, nb)
        row = dict(sim=s, both=bool(rl and rh))
        if row['both']:
            il = np.log(Bl[np.isfinite(Bl)]); ih = np.log(Bh[np.isfinite(Bh)]); m = min(len(il), len(ih))
            DD = rng.choice(ih, m) - rng.choice(il, m); row.update(D=np.log(vh / vl), sd=DD.std(ddof=1))
        rows.append(row)
    return pd.DataFrame(rows)


OLD = {'none (arm .8 curve unshifted = the data)': 0, 'edge0.3': 1, 'edge0.4': 2, 'edge0.5': 3, 'ls_shift': 4, 'argmax': 5}
NEW = {'plateau_c': 0, 'smax0.35': 1, 'smax0.5': 2}


def part_skew(d, odir, nsim):
    S = slices(d); (Y5, w5), (Y8, w8) = S[.5], S[.8]
    T5 = (np.log(w5), np.nanmean(Y5, 0)); T8 = (np.log(w8), np.nanmean(Y8, 0))
    obs = loc_stats(Y5, w5, Y8, w8)
    c5, _ = classify(Y5, w5, 10, 1); c8, _ = classify(Y8, w8, 10, 1); Dobs = np.log(c8['w_peak'] / c5['w_peak'])
    sd = lambda Y: float(np.sqrt(((Y - np.nanmean(Y, 0)) ** 2).sum() / (len(Y) - 1) / Y.shape[1]))
    Cal = pd.read_csv(f'{odir}/a9_calibration.csv'); Cal = Cal[Cal.world.str.startswith('k=')]
    rows = []
    for noise_lab, (n5, n8) in (('observed pooled SD per arm', (sd(Y5), sd(Y8))), ('registered 0.131', (N.S_POOL, N.S_POOL))):
        for k in ('none (arm .8 curve unshifted = the data)', 'edge0.3', 'edge0.4', 'edge0.5', 'ls_shift', 'argmax', 'plateau_c', 'smax0.35', 'smax0.5'):
            if k.startswith('none'): shift = 0.0
            elif k == 'ls_shift': shift = -obs[k][2]                       # move arm .8's curve left by the LS shift: the common shift is then 0
            else: shift = -obs[k][2]                                       # move arm .8's curve left by its location excess over arm .5
            # noise-free vertex D of the aligned curves on the realised grids
            Y8s = N.curve(np.log(w8), *T8, shift)   # (note: curve(lwq, ...) evaluates the shifted curve at the arm's own widths)
            Y8s = Y8s[None, :]; v8 = classify(np.repeat(Y8s, 3, 0) + 1e-9 * np.arange(3)[:, None], w8, 10, 1)[0]
            D_nf = np.log(v8['w_peak'] / c5['w_peak']) if v8['status'] == 'resolved' else np.nan
            seed = 11000 + (0 if noise_lab.startswith('obs') else 6) + OLD[k] if k in OLD else 12000 + (0 if noise_lab.startswith('obs') else 10) + NEW[k]   # the first six anchors keep the seeds of 14a90ad
            R = sim_two(T5, T8, w5, w8, 0.0, shift, len(Y5), len(Y8), nsim, 300, seed, n5, n8)
            b = R[R.both]; Dk = b.D.mean(); q = np.percentile(b.D, [2.5, 97.5]); pge, ple = float((b.D >= Dobs).mean()), float((b.D <= Dobs).mean())
            rows.append(dict(noise=noise_lab, aligned_on=k, shift_of_arm_8_curve_lnw=shift, D_noise_free=D_nf, E_D_hat=Dk, sd_D_hat=b.D.std(ddof=1), p_both_resolved=float(R.both.mean()),
                             P_H_P_excluded_t95=float((np.abs(b.D) > T_CRIT * b.sd).sum() / len(R)), P_D_hat_ge_observed=float((b.D >= Dobs).sum() / len(R)), D_hat_q025=q[0], D_hat_q975=q[1], observed_inside_central95=bool(q[0] <= Dobs <= q[1]), p_two_sided=min(1.0, 2 * min(pge, ple)),
                             E_within_pm0p05_of_zero=bool(abs(Dk) <= 0.05), bias_corrected_D=Dobs - Dk, k_cal_of_E=inv(Cal.rename(columns={'k_world': 'k', 'E_D_hat': 'E'}), Dk), n_sim=nsim))
            print(pd.DataFrame(rows[-1:]).round(3).to_string(index=False), flush=True)
    R = pd.DataFrame(rows); R.to_csv(f'{odir}/a10_skew.csv', index=False); return R


def part_lssim(d, odir, nsim=2000):
    """bias and sampling SD of the least-squares common shift (and of the cell-mean vertex-free statistics it needs nothing else) when the two arms DO share the registered template (N5 alpha=.6 p=71 curve) shifted by k ln(alpha/.6): realised grids, registered noise and the observed per-arm noise."""
    S = slices(d); (Y5, w5), (Y8, w8) = S[.5], S[.8]; T = N.tpl(odir); rng = np.random.default_rng(1602); rows = []
    sd = lambda Y: float(np.sqrt(((Y - np.nanmean(Y, 0)) ** 2).sum() / (len(Y) - 1) / Y.shape[1]))
    for lab, (n5, n8) in (('registered 0.131', (N.S_POOL, N.S_POOL)), ('observed per-arm SD', (sd(Y5), sd(Y8)))):
        for k in (0, .25, .5, .75, 1.0):
            d5, d8 = k * np.log(.5 / .6), k * np.log(.8 / .6); out = []
            for _ in range(nsim):
                y5 = N.curve(np.log(w5), *T, d5) + rng.normal(0, n5, (len(Y5), len(w5))); y8 = N.curve(np.log(w8), *T, d8) + rng.normal(0, n8, (len(Y8), len(w8)))
                out.append(ls_shift(y5.mean(0), np.log(w5), y8.mean(0), np.log(w8)))
            out = np.array(out); rows.append(dict(noise=lab, k=k, D_true=d8 - d5, E_ls_shift=out.mean(), bias=out.mean() - (d8 - d5), sd_ls_shift=out.std(ddof=1), n_sim=nsim))
    R = pd.DataFrame(rows); R.to_csv(f'{odir}/a10_lssim.csv', index=False); print(R.round(3).to_string(index=False)); return R


def part_lsskew(d, odir, nsim=2000):
    """review 17: the least-squares common shift in the aligned-shape worlds of part_skew (arm .8's observed mean curve moved along ln w until the anchor statistic equals arm .5's; equal location, different shape), registered and observed per-arm noise, realised grids: E[delta_hat], its SD, the central 95%, P(delta_hat >= observed)."""
    S = slices(d); (Y5, w5), (Y8, w8) = S[.5], S[.8]; lw5, lw8 = np.log(w5), np.log(w8)
    T5 = (lw5, np.nanmean(Y5, 0)); T8 = (lw8, np.nanmean(Y8, 0)); obs = loc_stats(Y5, w5, Y8, w8); dobs = obs['ls_shift'][2]
    sd = lambda Y: float(np.sqrt(((Y - np.nanmean(Y, 0)) ** 2).sum() / (len(Y) - 1) / Y.shape[1]))
    KS = ('none (arm .8 curve unshifted = the data)', 'edge0.3', 'edge0.4', 'edge0.5', 'plateau_c', 'smax0.35', 'smax0.5', 'argmax', 'ls_shift'); rows = []
    for noise_lab, (n5, n8) in (('observed pooled SD per arm', (sd(Y5), sd(Y8))), ('registered 0.131', (N.S_POOL, N.S_POOL))):
        for i, k in enumerate(KS):
            shift = 0.0 if k.startswith('none') else -obs[k][2]
            rng = np.random.default_rng(13000 + (0 if noise_lab.startswith('obs') else 20) + i); out = np.empty(nsim)
            for s in range(nsim):
                y5 = N.curve(lw5, *T5, 0.0) + rng.normal(0, n5, (len(Y5), len(w5))); y8 = N.curve(lw8, *T8, shift) + rng.normal(0, n8, (len(Y8), len(w8)))
                out[s] = ls_shift(y5.mean(0), lw5, y8.mean(0), lw8)
            q = np.percentile(out, [2.5, 97.5]); pge, ple = float((out >= dobs).mean()), float((out <= dobs).mean())
            rows.append(dict(noise=noise_lab, aligned_on=k, shift_of_arm_8_curve_lnw=shift, E_ls_shift=out.mean(), sd_ls_shift=out.std(ddof=1), q025=q[0], q975=q[1], observed=dobs, observed_inside_central95=bool(q[0] <= dobs <= q[1]),
                             P_ge_observed=pge, p_two_sided=min(1.0, 2 * min(pge, ple)), E_within_pm0p05_of_zero=bool(abs(out.mean()) <= 0.05), observed_minus_E=dobs - out.mean(), n_sim=nsim))
            print(pd.DataFrame(rows[-1:]).round(3).to_string(index=False), flush=True)
    R = pd.DataFrame(rows); R.to_csv(f'{odir}/a10_lsskew.csv', index=False); return R


if __name__ == '__main__':
    pd.set_option('display.width', 250, 'display.max_columns', 40)
    d = A.prep(sys.argv[1]); odir = sys.argv[2]; part = sys.argv[3]; nsim = int(sys.argv[4]) if len(sys.argv) > 4 else 500
    if part == 'grid': part_grid(d, odir, nsim)
    elif part == 'curv': part_curv(d, odir, nsim, [float(sys.argv[5])] if len(sys.argv) > 5 else [0.5, 2.0])
    elif part == 'loc': part_loc(d, odir)
    elif part == 'lssim': part_lssim(d, odir, nsim)
    elif part == 'skew': part_skew(d, odir, nsim)
    elif part == 'lsskew': part_lsskew(d, odir, nsim)
