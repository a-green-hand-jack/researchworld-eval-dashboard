"""Fourth-stage analyses: the two-time-scale reading of the size effect (idea-repo#7, Brief rev 9; design.md "New runs N1-N2 and reporting N3").
usage: python3 src/analysis4.py results/main_runs.csv results/analysis     -> n3_slices.csv, n3_peaks.csv, n1_prediction.csv, n2_exponents.csv, n2_contrast.csv

Model under test: t_fit = A w^-a, t_gen = B w^-b (laws in ln w, fitted as Tobit regressions of ln t on ln w with a cell-specific scale; right-censored
runs enter as censored); delay = t_gen - t_fit, so  d ln delay / d ln w = (a t_fit - b t_gen) / (t_gen - t_fit): the delay grows with w iff t_fit/t_gen > b/a.
Intervals: 95% percentile, cluster bootstrap over the replicate index `rep` (= seed - 100*exp_id), which is the unit shared across widths
(analysis2.py); the N1/N2 verdicts use 90% intervals (the margin convention of analysis3.py).
"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stats, analyze
import analysis2 as A
from analysis3 import verdict, Z90

NB = 200


def tobit_poly(g, ycol, ccol, quad=False, boot_cov=False, scale='cell'):
    """coefficients of ycol on x = ln w - mean(ln w) (and x^2 if quad), cell-specific scale; returns (x0, beta)."""
    g = g[g[ycol].notna()]
    x0 = np.log(g.w).mean()
    x = np.log(g.w.values) - x0
    X = np.c_[np.ones(len(g)), x] if not quad else np.c_[np.ones(len(g)), x, x ** 2]
    y = g[ycol].values; c = g[ccol].values.astype(bool)
    if scale == 'common':       # one scale for all cells: ordinary least squares when nothing is censored (robustness check of the cell-scale weighting)
        if not c.any():
            return x0, np.linalg.lstsq(X, y, rcond=None)[0]
        return x0, stats.tobit_fit(X, y, c, None, cov=False)['b']
    if not c.any():   # no censoring: the Tobit MLE is the fixed point of weighted least squares with per-cell residual variances
        cells = g.cell.values
        w = np.ones(len(y))
        for _ in range(50):
            beta = np.linalg.lstsq(X * np.sqrt(w)[:, None], y * np.sqrt(w), rcond=None)[0]
            r2 = pd.Series((y - X @ beta) ** 2).groupby(cells).transform('mean').values
            w_new = 1 / (np.sqrt(r2) + stats.SIGMA_FLOOR) ** 2        # same floor on the cell scale as stats.tobit_fit
            if np.allclose(w_new, w, rtol=1e-8):
                break
            w = w_new
        return x0, beta
    Z = pd.get_dummies(g.cell).values.astype(float)
    t = stats.tobit_fit(X, y, c, Z, cov=False)
    return x0, t['b']


def laws(g, gf=None):
    """fit ln t_fit and ln t_gen linear in ln w: dict(a, b, f0, g0, x0f, x0g) with t = exp(f0 + slope*(ln w - x0)).
    gf: optional separate frame for t_fit (the 5-step N1fit/N2fit cells of the same runs); t_gen always comes from g."""
    xf, bf = tobit_poly(g if gf is None else gf, 'ln_tfit', 'cens_tfit')
    xg, bg = tobit_poly(g, 'ln_tgen', 'cens_tgen')
    return dict(a=-bf[1], b=-bg[1], f0=bf[0], g0=bg[0], xf=xf, xg=xg)


def law_t(L, w):
    lw = np.log(np.asarray(w, float))
    return np.exp(L['f0'] - L['a'] * (lw - L['xf'])), np.exp(L['g0'] - L['b'] * (lw - L['xg']))


def predicted_delay(L, w):
    tf, tg = law_t(L, w)
    dl = tg - tf
    return np.where(dl > 0, dl, np.nan)


def pred_slope(L, ws):
    dl = predicted_delay(L, ws)
    ok = np.isfinite(dl)
    if ok.sum() < 2:
        return np.nan
    return float(np.polyfit(np.log(np.asarray(ws, float))[ok], np.log(dl[ok]), 1)[0])


def resample_reps(g, rng, reps=None):
    reps = np.array(sorted(g.rep.unique())) if reps is None else reps
    draw = rng.choice(reps, size=len(reps), replace=True)
    return pd.concat([g[g.rep == r] for r in draw], ignore_index=True)


def pct(x, lvl=95):
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    if len(x) < 20:
        return np.nan, np.nan
    return float(np.percentile(x, (100 - lvl) / 2)), float(np.percentile(x, 100 - (100 - lvl) / 2))


# ------------------------------------------------------------------ N3: per task slice
SLICES = [('p59 add (E1 std)', r'E1_std_w\d+$', 'E1'),
          ('p97 add (E6, w 64-256)', r'E6add97_std_w\d+$', 'E6'),
          ('p97 add (E6+N1, w 64-512)', r'(E6add97_std|N1add97_std)_w\d+$', 'E6N1'),
          ('p59 sub (E7)', r'E7sub_std_w\d+$', 'E7s'),
          ('p59 x^2+y^2 (E7)', r'E7sq_std_w\d+$', 'E7q')]


def slice_row(g, label, wmin, source, nb=NB, seed=0):
    rng = np.random.default_rng(seed)
    g = g[g.w >= wmin]
    ws = sorted(g.w.unique())
    if len(ws) < 3:
        return None
    L = laws(g)
    _, bfq = tobit_poly(g, 'ln_tfit', 'cens_tfit', quad=True)
    _, bgq = tobit_poly(g, 'ln_tgen', 'cens_tgen', quad=True)
    tobs = A.trend(g[g.has_delay & g.ln_delay.notna()], 'ln_w', 'ln_delay', 'cens')
    tf, tg = law_t(L, ws)
    loc = (L['a'] * tf - L['b'] * tg) / (tg - tf)            # predicted d ln delay / d ln w at each width
    r = dict(slice=label, source=source, wmin=wmin, widths=','.join(str(int(w)) for w in ws), n_runs=len(g), n_cens_tfit=int(g.cens_tfit.sum()), n_cens_tgen=int(g.cens_tgen.sum()),
             a_tfit=L['a'], b_tgen=L['b'], b_over_a=L['b'] / L['a'] if L['a'] > 0 else np.nan,
             curv_ln_tfit=2 * bfq[2], curv_ln_tgen=2 * bgq[2],   # d^2 ln t / d(ln w)^2
             tfit_over_tgen_wmin=float(tf[0] / tg[0]), tfit_over_tgen_wmax=float(tf[-1] / tg[-1]),
             pred_local_slope_wmin=float(loc[0]), pred_local_slope_wmax=float(loc[-1]), pred_slope_range=pred_slope(L, ws),
             obs_slope_ln_delay=tobs['slope'] if tobs else np.nan, obs_slope_se=tobs['se'] if tobs else np.nan)
    B = dict(a=[], b=[], cf=[], cg=[], ps=[], os=[])
    for _ in range(nb):
        gb = resample_reps(g, rng)
        try:
            Lb = laws(gb)
            _, q1 = tobit_poly(gb, 'ln_tfit', 'cens_tfit', quad=True); _, q2 = tobit_poly(gb, 'ln_tgen', 'cens_tgen', quad=True)
            to = dict(slope=tobit_poly(gb[gb.has_delay & gb.ln_delay.notna()], 'ln_delay', 'cens')[1][1])
        except Exception:
            continue
        B['a'].append(Lb['a']); B['b'].append(Lb['b']); B['cf'].append(2 * q1[2]); B['cg'].append(2 * q2[2]); B['ps'].append(pred_slope(Lb, ws)); B['os'].append(to['slope'] if to else np.nan)
    for k, nm in (('a', 'a_tfit'), ('b', 'b_tgen'), ('cf', 'curv_ln_tfit'), ('cg', 'curv_ln_tgen'), ('ps', 'pred_slope_range'), ('os', 'obs_slope_ln_delay')):
        r[nm + '_lo'], r[nm + '_hi'] = pct(B[k])
    r['pred_sign'] = int(np.sign(r['pred_slope_range'])) if np.isfinite(r['pred_slope_range']) else 0
    r['obs_sign'] = int(np.sign(r['obs_slope_ln_delay'])) if np.isfinite(r['obs_slope_ln_delay']) else 0
    r['sign_agrees'] = bool(r['pred_sign'] == r['obs_sign'] and r['pred_sign'] != 0)
    r['pred_sign_from_ratio'] = int(np.sign(r['tfit_over_tgen_wmax'] - r['b_over_a'])) if np.isfinite(r['b_over_a']) else 0
    r['n_boot'] = len(B['a'])
    return r


def n3_slices(d, nb=NB):
    rows = []
    d = d[(d.labels == 'true') & (d.arch == 'mlp')]
    for lab, pat, src in SLICES:
        g = d[d.cell.str.match(pat)]
        if not len(g):
            continue
        for wmin in (0, 128):
            r = slice_row(g, lab, wmin, src, nb)
            if r:
                rows.append(r)
    # t_fit exponent of the p59 slice on the 5-step grid (E1fit), next to the 20-step ones
    g = d[d.cell.str.match(r'E1fit_std_w\d+$')]
    if len(g):
        for wmin in (0, 128):
            gg = g[g.w >= wmin]
            rng = np.random.default_rng(1)
            xf, bf = tobit_poly(gg, 'ln_tfit', 'cens_tfit')
            bs = [-tobit_poly(resample_reps(gg, rng), 'ln_tfit', 'cens_tfit')[1][1] for _ in range(nb)]
            _, bq = tobit_poly(gg, 'ln_tfit', 'cens_tfit', quad=True)
            lo, hi = pct(bs)
            rows.append(dict(slice='p59 add (E1fit, 5-step t_fit only)', source='E1fit', wmin=wmin, widths=','.join(str(int(w)) for w in sorted(gg.w.unique())), n_runs=len(gg),
                             a_tfit=-bf[1], a_tfit_lo=lo, a_tfit_hi=hi, curv_ln_tfit=2 * bq[2], n_boot=len(bs)))
    out = pd.DataFrame(rows)
    out.to_csv(A.OUT + '/n3_slices.csv', index=False)
    return out


def n3_peaks(d):
    """Delay peak (cell-mean ln delay maximum over width) per (p, alpha) family next to the capacity width w_mem (50% random-label fit)."""
    try:
        wm = pd.read_csv(A.OUT + '/capacity_wmem.csv')
    except Exception:
        wm = pd.DataFrame()
    fams = [('p59 a=.6', r'E1_std_w\d+$', 59, 0.6)]
    fams += [(f'p59 a={a:g}', rf'E5_a{a}_w\d+$', 59, a) for a in (0.3, 0.4, 0.5, 0.7, 0.8)]
    fams += [('p97 a=.6', r'(E6add97_std|N1add97_std)_w\d+$', 97, 0.6)] + [(f'p97 a={a:g}', rf'N2add97_a{a}_w\d+$', 97, a) for a in (0.4, 0.8)]
    rows = []
    for lab, pat, p, al in fams:
        g = d[d.cell.str.match(pat) & (d.labels == 'true') & (d.arch == 'mlp') & d.has_delay & d.ln_delay.notna()]
        if g.w.nunique() < 3:
            continue
        cm = pd.DataFrame([dict(w=w, n=len(x), **dict(zip(('m', 'se', 'sd'), A.cell_mean(x.ln_delay, x.cens)))) for w, x in g.groupby('w')]).sort_values('w')
        cm = cm[cm.m.notna()]
        if len(cm) < 3:
            continue
        ip = int(cm.m.values.argmax()); wp = float(cm.w.iloc[ip])
        sub = wm[(wm.p == p) & np.isclose(wm.alpha, al)] if len(wm) else wm
        wmem = float(sub.w_mem_50.iloc[0]) if len(sub) else np.nan
        res = bool(sub.w_mem_resolved.iloc[0]) if len(sub) else False
        rows.append(dict(family=lab, p=p, alpha=al, widths=','.join(str(int(w)) for w in cm.w), mean_ln_delay=','.join(f'{m:.2f}' for m in cm.m), w_peak=wp,
                         peak_at_edge=bool(ip in (0, len(cm) - 1)), peak_edge_side=('low' if ip == 0 else 'high' if ip == len(cm) - 1 else ''), w_mem=wmem, w_mem_resolved=res,
                         ratio_peak_over_wmem=wp / wmem if np.isfinite(wmem) else np.nan))
    out = pd.DataFrame(rows)
    out.to_csv(A.OUT + '/n3_peaks.csv', index=False)
    return out


# ------------------------------------------------------------------ N1
def n1(d, nb=400, margin=0.2, hump=-0.3):
    """Pre-stated N1 test.  Two-law prediction of ln delay(w_new) - ln delay(256) from laws fitted on E6add97 w=64/128/256; t_fit either from the
    20-step grid of those runs ('20-step') or from the 5-step N1fit cells of the same runs ('5-step')."""
    base = d[d.cell.str.match(r'E6add97_std_w(64|128|256)$') & (d.labels == 'true')]
    fine = d[d.cell.str.match(r'N1fit97_std_w(64|128|256)$') & (d.labels == 'true')]
    rows = []
    for tsrc in ('20-step', '5-step'):
        if tsrc == '5-step' and fine.w.nunique() < 3:
            continue
        for w_new in (512, 384):
            new = d[d.cell == f'N1add97_std_w{w_new}']
            if not len(new) or not len(base):
                continue
            ref = base[base.w == 256]
            fit = lambda b, f: laws(b, f if tsrc == '5-step' else None)
            L = fit(base, fine)
            pr = lambda L_: float(np.log(predicted_delay(L_, [w_new])[0]) - np.log(predicted_delay(L_, [256])[0]))
            pred = pr(L)
            both = sorted(set(new[new.has_delay & ~new.cens].rep) & set(ref[ref.has_delay & ~ref.cens].rep))
            x = (new.set_index('rep').ln_delay.loc[both] - ref.set_index('rep').ln_delay.loc[both]).values
            m, lo, hi, n = A.mean_ci(x, 0.90)
            nn, rr = [g[g.has_delay & g.ln_delay.notna()] for g in (new, ref)]   # Tobit unpaired cell means (D runs censored) as the check
            m1, s1, _ = A.cell_mean(nn.ln_delay, nn.cens); m0, s0, _ = A.cell_mean(rr.ln_delay, rr.cens)
            rng = np.random.default_rng(11)             # cluster bootstrap over rep: refit the laws on the resampled cells, observed paired difference on the same reps
            reps = np.array(both)
            dif = []
            for _ in range(nb):
                draw = rng.choice(reps, size=len(reps), replace=True)
                xb = np.array([x[list(reps).index(r)] for r in draw])
                gb = pd.concat([base[base.rep == r] for r in draw], ignore_index=True)
                fb = pd.concat([fine[fine.rep == r] for r in draw], ignore_index=True) if tsrc == '5-step' else None
                try:
                    dif.append(xb.mean() - pr(fit(gb, fb)))
                except Exception:
                    continue
            dlo, dhi = np.percentile(dif, [5, 95]) if len(dif) > 20 else (np.nan, np.nan)
            rows.append(dict(tfit_source=tsrc, w_new=w_new, w_ref=256, a_fit=L['a'], b_fit=L['b'], pred_ln_delay_diff=pred, obs_paired_diff=m, obs_ci90_lo=lo, obs_ci90_hi=hi, n_pairs=n,
                             n_D_new=int(new.cens.sum()), n_B_new=int((new.out == 'B').sum()), obs_tobit_diff=m1 - m0, obs_tobit_se=float(np.hypot(s1, s0)),
                             obs_minus_pred=m - pred, omp_boot_ci90_lo=dlo, omp_boot_ci90_hi=dhi, margin=margin,
                             verdict_two_law=verdict(dlo, dhi, margin), hump_threshold=hump,
                             verdict_hump=('refuted' if lo > hump else 'supported' if hi < hump else 'undecided'),
                             med_tfit_new=float(new.tfit[new.tfit >= 0].median()), med_tgen_new=float(new.tgen[new.tgen >= 0].median()),
                             med_tfit_ref=float(ref.tfit[ref.tfit >= 0].median()), med_tgen_ref=float(ref.tgen[ref.tgen >= 0].median())))
    out = pd.DataFrame(rows)
    out.to_csv(A.OUT + '/n1_prediction.csv', index=False)
    return out


def tfit_fine(d, nb=NB):
    """t_fit exponent a on the 5-step grid (N1fit/N2fit cells = the same runs as the N1/N2/E6 cells), next to the 20-step value; per-run agreement of the two grids."""
    rows = []
    for lab, pat, coarse_pat in (('p97 a=.6 (w 64-512)', r'N1fit97_std_w\d+$', r'(E6add97_std|N1add97_std)_w\d+$'),
                                 ('p97 a=.6 (w 64-256)', r'N1fit97_std_w(64|128|256)$', r'E6add97_std_w\d+$'),
                                 ('p97 a=.4', r'N2fit97_a0.4_w\d+$', r'N2add97_a0.4_w\d+$'), ('p97 a=.8', r'N2fit97_a0.8_w\d+$', r'N2add97_a0.8_w\d+$')):
        g = d[d.cell.str.match(pat) & (d.labels == 'true')]
        c = d[d.cell.str.match(coarse_pat) & (d.labels == 'true')]
        if g.w.nunique() < 3 or not len(c):
            continue
        rng = np.random.default_rng(5)
        a1 = -tobit_poly(g, 'ln_tfit', 'cens_tfit')[1][1]
        a0 = -tobit_poly(c[c.w.isin(g.w.unique())], 'ln_tfit', 'cens_tfit')[1][1]
        bs = [-tobit_poly(resample_reps(g, rng), 'ln_tfit', 'cens_tfit')[1][1] for _ in range(nb)]
        _, q = tobit_poly(g, 'ln_tfit', 'cens_tfit', quad=True)
        bq = [2 * tobit_poly(resample_reps(g, rng), 'ln_tfit', 'cens_tfit', quad=True)[1][2] for _ in range(nb)]
        m = g.merge(c[['w', 'seed_init', 'tfit']], on=['w', 'seed_init'], suffixes=('', '_coarse'))
        lo, hi = pct(bs); qlo, qhi = pct(bq)
        rows.append(dict(family=lab, widths=','.join(str(int(w)) for w in sorted(g.w.unique())), n_runs=len(g), a_tfit_5step=a1, a_lo=lo, a_hi=hi, a_tfit_20step_same_runs=a0,
                         curv_ln_tfit=2 * q[2], curv_lo=qlo, curv_hi=qhi, n_matched_runs=len(m), max_abs_diff_steps=float((m.tfit - m.tfit_coarse).abs().max()) if len(m) else np.nan,
                         frac_within_20_steps=float(((m.tfit - m.tfit_coarse).abs() <= 20).mean()) if len(m) else np.nan,
                         med_tfit_by_w=';'.join(f'{int(w)}:{x.tfit.median():.0f}' for w, x in g.groupby('w'))))
    out = pd.DataFrame(rows)
    out.to_csv(A.OUT + '/n3_tfit_fine.csv', index=False)
    return out


# ------------------------------------------------------------------ N2
def n2(d, nb=2000):
    fams = {('p97', 0.4): r'N2add97_a0.4_w(64|128|256)$', ('p97', 0.8): r'N2add97_a0.8_w(64|128|256)$', ('p97', 0.6): r'E6add97_std_w(64|128|256)$',
            ('p59', 0.4): r'E5_a0.4_w(64|128|256)$', ('p59', 0.6): r'E1_std_w(64|128|256)$', ('p59', 0.8): r'E5_a0.8_w(64|128|256)$'}
    G = {k: d[d.cell.str.match(v) & (d.labels == 'true') & (d.arch == 'mlp')] for k, v in fams.items()}
    rng = np.random.default_rng(21)

    def bslope(g, resp='ln_tgen'):
        cc = 'cens_tgen' if resp == 'ln_tgen' else 'cens_tfit'
        return -tobit_poly(g, resp, cc)[1][1]

    rows = []
    for (pp, al), g in G.items():
        if g.w.nunique() < 3:
            continue
        bs = [bslope(resample_reps(g, rng)) for _ in range(300)]
        lo, hi = pct(bs)
        fs = [bslope(resample_reps(g, rng), 'ln_tfit') for _ in range(300)]
        flo, fhi = pct(fs)
        rows.append(dict(p=pp, alpha=al, widths='64,128,256', n_runs=len(g), n_D=int(g.cens_tgen.sum()), n_A=int((g.out == 'A').sum()), b_tgen=bslope(g), b_lo=lo, b_hi=hi,
                         a_tfit=bslope(g, 'ln_tfit'), a_lo=flo, a_hi=fhi, med_tgen_by_w=';'.join(f'{int(w)}:{x.tgen[x.tgen >= 0].median():.0f}' for w, x in g.groupby('w'))))
    pd.DataFrame(rows).to_csv(A.OUT + '/n2_exponents.csv', index=False)
    # paired contrast p97 alpha .4 vs .8 (same seeds: shared init, nested train sets)
    g4, g8 = G[('p97', 0.4)], G[('p97', 0.8)]
    out = []
    if g4.w.nunique() == 3 and g8.w.nunique() == 3:
        reps = np.array(sorted(set(g4.rep) & set(g8.rep)))
        b4, b8 = bslope(g4), bslope(g8)
        dd = []
        for _ in range(nb // 4):
            draw = rng.choice(reps, size=len(reps), replace=True)
            try:
                dd.append(abs(bslope(pd.concat([g4[g4.rep == r] for r in draw]))) - abs(bslope(pd.concat([g8[g8.rep == r] for r in draw]))))
            except Exception:
                pass
        lo, hi = np.percentile(dd, [5, 95]) if len(dd) > 20 else (np.nan, np.nan)
        lo95, hi95 = np.percentile(dd, [2.5, 97.5]) if len(dd) > 20 else (np.nan, np.nan)
        out.append(dict(contrast='|b(p97,a=.4)| - |b(p97,a=.8)|', est=abs(b4) - abs(b8), ci90_lo=lo, ci90_hi=hi, ci95_lo=lo95, ci95_hi=hi95, n_reps=len(reps), n_boot=len(dd),
                        excludes_0_90=bool(lo > 0 or hi < 0), excludes_0_95=bool(lo95 > 0 or hi95 < 0), pre_stated_direction_holds=bool(lo > 0)))
        for ref_key in (('p59', 0.4), ('p59', 0.6)):
            if ref_key in G and G[ref_key].w.nunique() == 3:
                out.append(dict(contrast=f'b(p97,a=.4) - b{ref_key}', est=b4 - bslope(G[ref_key]), note='unpaired point difference (different seeds / p); see n2_exponents.csv for the intervals'))
    pd.DataFrame(out).to_csv(A.OUT + '/n2_contrast.csv', index=False)
    return pd.DataFrame(rows), pd.DataFrame(out)


# ------------------------------------------------------------------ table of exponents per (p, op, alpha) slice on the common window w = 64-256 (idea-repo#7 item 4)
# (label, p, op, alpha, 20-step cell pattern, 5-step t_fit pattern or None)
AB_FAMS = [('p59 add a=.3', 59, 'add', 0.3, r'E5_a0.3_w(64|128|256)$', None), ('p59 add a=.4', 59, 'add', 0.4, r'E5_a0.4_w(64|128|256)$', None),
           ('p59 add a=.5', 59, 'add', 0.5, r'E5_a0.5_w(64|128|256)$', None), ('p59 add a=.6', 59, 'add', 0.6, r'E1_std_w(64|128|256)$', r'E1fit_std_w(64|128|256)$'),
           ('p59 add a=.7', 59, 'add', 0.7, r'E5_a0.7_w(64|128|256)$', None), ('p59 add a=.8', 59, 'add', 0.8, r'E5_a0.8_w(64|128|256)$', None),
           ('p59 sub a=.6', 59, 'sub', 0.6, r'E7sub_std_w(64|128|256)$', None), ('p59 x^2+y^2 a=.6', 59, 'sq', 0.6, r'E7sq_std_w(64|128|256)$', None),
           ('p97 add a=.3', 97, 'add', 0.3, r'N2add97_a0.3_w(64|128|256)$', None), ('p97 add a=.4', 97, 'add', 0.4, r'N2add97_a0.4_w(64|128|256)$', r'N2fit97_a0.4_w(64|128|256)$'),
           ('p97 add a=.6', 97, 'add', 0.6, r'E6add97_std_w(64|128|256)$', r'N1fit97_std_w(64|128|256)$'), ('p97 add a=.8', 97, 'add', 0.8, r'N2add97_a0.8_w(64|128|256)$', r'N2fit97_a0.8_w(64|128|256)$'),
           ('p113 add a=.6', 113, 'add', 0.6, r'N1add113_std_w(64|128|256)$', None)]


def _slope_ci(g, resp, ccol, nb, rng, scale='cell'):
    """-slope of ln t on ln w (Tobit, cell-specific scale): estimate, 90% and 95% Wald CI (observed information), 90% cluster-bootstrap CI over the replicate index."""
    if scale == 'common':
        x = np.log(g.w.values); X = np.c_[np.ones(len(g)), x]; ok = g[resp].notna().values
        t = stats.tobit_fit(X[ok], g[resp].values[ok], g[ccol].values[ok].astype(bool), None)
        est, se = -t['b'][1], float(np.sqrt(t['cov_b'][1, 1]))
    else:
        t = A.trend(g, 'ln_w', resp, ccol)
        if not t:
            return {}
        est, se = -t['slope'], t['se']
    bs = []
    for _ in range(nb):
        try:
            bs.append(-tobit_poly(resample_reps(g, rng), resp, ccol, scale=scale)[1][1])
        except Exception:
            pass
    blo, bhi = pct(bs, 90)
    return dict(est=est, se=se, lo90=est - Z90 * se, hi90=est + Z90 * se, lo95=est - 1.96 * se, hi95=est + 1.96 * se, boot90_lo=blo, boot90_hi=bhi)


def ab_table(d, nb=300):
    rng = np.random.default_rng(31)
    rows = []
    d = d[(d.labels == 'true') & (d.arch == 'mlp')]
    for lab, p, op, al, pat, fpat in AB_FAMS:
        g = d[d.cell.str.match(pat)]
        if g.w.nunique() < 3:
            continue
        b = _slope_ci(g, 'ln_tgen', 'cens_tgen', nb, rng)
        a = _slope_ci(g, 'ln_tfit', 'cens_tfit', nb, rng)
        r = dict(slice=lab, p=p, op=op, alpha=al, window='w=64-256', n_runs=len(g), n_A=int((g.out == 'A').sum()), n_B=int((g.out == 'B').sum()), n_C=int((g.out == 'C').sum()),
                 n_D_censored_tgen=int(g.cens_tgen.sum()), max_frac_censored_at_a_width=float(g.groupby('w').cens_tgen.mean().max()),
                 b_status=('bound only (>= half of the runs at some width censored)' if g.groupby('w').cens_tgen.mean().max() >= 0.5 else 'estimated'),
                 med_tgen_by_w=';'.join(f'{int(w)}:{x.tgen[x.tgen >= 0].median():.0f}' for w, x in g.groupby('w')),
                 med_tfit_by_w=';'.join(f'{int(w)}:{x.tfit[x.tfit >= 0].median():.0f}' for w, x in g.groupby('w')))
        if g.groupby('w').cens_tgen.mean().max() >= 0.5:      # >= half of the runs at a width censored: the Tobit slope is not identified; report the censored-at-budget slope as a bound instead
            gb_ = g[g.ln_tgen.notna()]
            r['b_naive_censored_at_budget'] = -np.polyfit(gb_.ln_w, gb_.ln_tgen, 1)[0]
            b = {}
        for k, v in _slope_ci(g, 'ln_tgen', 'cens_tgen', nb, rng, 'common').items() if not b == {} else []:
            r['bc_' + k] = v        # robustness: common scale across the three widths (= OLS when nothing is censored)
        for k, v in _slope_ci(g, 'ln_tfit', 'cens_tfit', nb, rng, 'common').items():
            r['ac_' + k] = v
        for k, v in b.items():
            r['b_' + k] = v
        for k, v in a.items():
            r['a_' + k] = v
        if fpat:
            gf = d[d.cell.str.match(fpat)]
            if gf.w.nunique() >= 3:
                for k, v in _slope_ci(gf, 'ln_tfit', 'cens_tfit', nb, rng).items():
                    r['a5_' + k] = v
        rows.append(r)
    out = pd.DataFrame(rows)
    out.to_csv(A.OUT + '/ab_table.csv', index=False)
    return out


def alpha_c(d):
    """alpha_c(p) = smallest grid alpha with >= 50% of true-label runs at w=64 in outcome C (t_fit < t_gen <= budget); also at the other widths."""
    pats = [(59, r'E5_a(0\.\d+)_w(\d+)$'), (59, r'(E1)_std_w(\d+)$'), (97, r'N2add97_a(0\.\d+)_w(\d+)$'), (97, r'(E6add97)_std_w(\d+)$')]
    rows = []
    g = d[(d.labels == 'true') & (d.arch == 'mlp')]
    for p, pat in pats:
        m = g.cell.str.extract(pat)
        for al, gg in g[m[0].notna()].groupby(m[0].map(lambda x: 0.6 if x in ('E1', 'E6add97') else float(x))):
            for w, x in gg.groupby('w'):
                if w > 256:
                    continue
                rows.append(dict(p=p, alpha=al, w=int(w), n=len(x), n_A=int((x.out == 'A').sum()), n_B=int((x.out == 'B').sum()), n_C=int((x.out == 'C').sum()), n_D=int((x.out == 'D').sum()),
                                 frac_C=float((x.out == 'C').mean()), meets_50pct_C=bool((x.out == 'C').mean() >= 0.5), budget=int(x.budget.iloc[0])))
    out = pd.DataFrame(rows).sort_values(['p', 'alpha', 'w'])
    out['alpha_c_p_w64'] = np.nan
    for p, x in out.groupby('p'):
        ok = x[(x.w == 64) & x.meets_50pct_C]
        out.loc[x.index, 'alpha_c_p_w64'] = ok.alpha.min() if len(ok) else np.nan
    out.to_csv(A.OUT + '/alpha_c.csv', index=False)
    return out


# ------------------------------------------------------------------ N1 with the statistic of notes/n1_prediction.py (idea role), so the check is mechanical
def n1_idea(d, nb=2000, margin=0.2):
    """D(w) = G_gen(w) - G_fit(w), G = geometric mean over runs of t_gen / t_fit (outcome C or B runs with both times; censored runs would need the Tobit
    estimator and are counted); power laws fitted to G_fit, G_gen on w=64/128/256 (E6add97_std cells), extrapolated to w_new; the observed change is
    ln D(w_new) - ln D(256) from the new cell and the 256 cell.  Intervals: percentile bootstrap over runs within a width (as the idea-role script), 90%;
    observed - predicted: the joint bootstrap difference of the two statistics."""
    base = d[d.cell.str.match(r'E6add97_std_w(64|128|256)$') & (d.labels == 'true')]
    rows = []
    for lab, bpat, newfmt, wnews in (('p97 add a=.6', r'E6add97_std_w(64|128|256)$', 'N1add97_std_w{w}', (384, 512)), ('p113 add a=.6', r'N1add113_std_w(64|128|256)$', 'N1add113_std_w{w}', (512,))):
        base = d[d.cell.str.match(bpat) & (d.labels == 'true')]
        if base.w.nunique() < 3:
            continue
        ws = np.array([64, 128, 256]); lw = np.log(ws)
        F0 = [np.log(base[base.w == w].tfit.values.astype(float)) for w in ws]
        G0 = [np.log(base[base.w == w].tgen.values.astype(float)) for w in ws]
        if not (np.isfinite(np.concatenate(F0)).all() and np.isfinite(np.concatenate(G0)).all()):
            rows.append(dict(slice=lab, note='base runs without t_fit/t_gen (censored): geometric-mean statistic undefined; see n1_prediction.csv (Tobit)'))
            continue
        for wn in wnews:
            new = d[d.cell == newfmt.format(w=wn)]
            if not len(new):
                continue
            ok = (new.tfit > 0) & (new.tgen > 0)
            Fn, Gn = np.log(new.tfit[ok].values.astype(float)), np.log(new.tgen[ok].values.astype(float))

            def stat(F, G, Fnew, Gnew):
                mf = np.array([f.mean() for f in F]); mg = np.array([x.mean() for x in G])
                cf = np.polyfit(lw, mf, 1); cg = np.polyfit(lw, mg, 1)
                Dp = np.exp(np.polyval(cg, np.log(wn))) - np.exp(np.polyval(cf, np.log(wn)))
                D256 = np.exp(mg[2]) - np.exp(mf[2])
                Dn = np.exp(Gnew.mean()) - np.exp(Fnew.mean())
                return np.log(Dp) - np.log(D256), np.log(Dn) - np.log(D256), -cf[0], -cg[0]
            est = stat(F0, G0, Fn, Gn)
            rng = np.random.default_rng(1)
            bs = []
            for _ in range(nb):
                k = rng.integers(0, len(Fn), len(Fn)) if len(Fn) else None
                try:
                    bs.append(stat([f[rng.integers(0, len(f), len(f))] for f in F0], [x[rng.integers(0, len(x), len(x))] for x in G0], Fn[k], Gn[k]))
                except Exception:
                    pass
            bs = np.array(bs)
            # F, G of one run must be resampled together within the base cells: redo with paired resampling (run index) for the base
            bs2 = []
            runs = [base[base.w == w] for w in ws]
            for _ in range(nb):
                idx = [rng.integers(0, len(r), len(r)) for r in runs]
                F = [np.log(r.tfit.values.astype(float))[i] for r, i in zip(runs, idx)]
                G = [np.log(r.tgen.values.astype(float))[i] for r, i in zip(runs, idx)]
                k = rng.integers(0, len(Fn), len(Fn))
                try:
                    bs2.append(stat(F, G, Fn[k], Gn[k]))
                except Exception:
                    pass
            bs2 = np.array(bs2)
            plo, phi = np.percentile(bs2[:, 0], [5, 95]); olo, ohi = np.percentile(bs2[:, 1], [5, 95]); dlo, dhi = np.percentile(bs2[:, 1] - bs2[:, 0], [5, 95])
            rows.append(dict(slice=lab, w_new=wn, w_ref=256, n_new_runs_used=int(ok.sum()), n_new_runs=len(new), a=est[2], b=est[3], pred_dlnD=est[0], pred_lo90=plo, pred_hi90=phi,
                             obs_dlnD=est[1], obs_lo90=olo, obs_hi90=ohi, obs_minus_pred=est[1] - est[0], omp_lo90=dlo, omp_hi90=dhi, margin=margin,
                             verdict_two_law=verdict(dlo, dhi, margin), n_boot=len(bs2),
                             note='geometric-mean law fits, bootstrap over runs within width (notes/n1_prediction.py statistic); base runs resampled as (t_fit, t_gen) pairs'))
    out = pd.DataFrame(rows)
    out.to_csv(A.OUT + '/n1_idea_statistic.csv', index=False)
    return out


# ------------------------------------------------------------------ N2: which model of b survives (Brief rev 10); predictions fixed before the runs from the p=59 table
P59_AP = ([23.6, 29.5, 35.4, 41.3, 47.2], [0.80, 0.29, 0.26, 0.25, 0.36])     # alpha * p -> b at p=59 (Brief rev 10)
P59_DIST = ([0.0, 0.1, 0.2, 0.3, 0.4], [0.80, 0.29, 0.26, 0.25, 0.36])         # alpha - alpha_c -> b at p=59 (alpha_c(59)=.4)
PRESTATED = {('M0', .4): 0.80, ('M_N/p', .4): 0.25, ('M_N/p', .3): 0.29}            # numbers written in the Brief itself; everything else is the stated rule applied
M0_REF = {.3: None, .4: 0.80, .6: 0.26, .8: 0.36}                                   # p=59 b by alpha (alpha=.6, .8 are extensions, not pre-stated)


def n2_models(tab, ac, margin=0.15):
    """Per (alpha) cell of p=97 add on w=64-256: observed b (Tobit; 90% cluster-bootstrap interval from ab_table) against the predictions of M0, M_N/p, M_dist.
    consistent: 90% interval of b_obs - b_pred inside +-margin; excluded: wholly outside; else undecided.  When >= half of the runs at some width are
    censored, b is a bound only (ab_table gives the naive censored-at-budget slope): undecided unless the bound alone excludes the prediction."""
    ac97 = ac[ac.p == 97]
    a_c = ac97.alpha_c_p_w64.dropna().min() if len(ac97) and ac97.alpha_c_p_w64.notna().any() else np.nan
    rows = []
    for _, r in tab[tab.p == 97].iterrows():
        al = r.alpha
        preds = {'M0': PRESTATED.get(('M0', al), M0_REF.get(al)),
                 'M_N/p': PRESTATED.get(('M_N/p', al), float(np.interp(al * 97, *P59_AP)) if P59_AP[0][0] <= al * 97 <= P59_AP[0][-1] else None),
                 'M_dist': (float(np.interp(al - a_c, *P59_DIST)) if np.isfinite(a_c) and 0 <= al - a_c <= 0.4 else None)}
        bound = pd.isna(r.get('b_est', np.nan)) and pd.notna(r.get('b_naive_censored_at_budget', np.nan))
        for m, bp in preds.items():
            row = dict(p=97, alpha=al, model=m, b_pred=bp, alpha_c_97=a_c, prestated=bool((m, al) in PRESTATED), b_status=r.b_status, margin=margin)
            if bp is None:
                row.update(verdict='no prediction')
            elif not bound:
                lo, hi = r.b_boot90_lo - bp, r.b_boot90_hi - bp
                row.update(b_obs=r.b_est, b_obs_lo90=r.b_boot90_lo, b_obs_hi90=r.b_boot90_hi, diff_lo90=lo, diff_hi90=hi,
                           verdict='consistent' if (lo > -margin and hi < margin) else 'excluded' if (lo > margin or hi < -margin) else 'undecided')
                if pd.notna(r.get('bc_est', np.nan)):       # robustness: same rule with the common-scale fit (OLS here)
                    lo, hi = r.bc_boot90_lo - bp, r.bc_boot90_hi - bp
                    row.update(bc_obs=r.bc_est, bc_lo90=r.bc_boot90_lo, bc_hi90=r.bc_boot90_hi,
                               verdict_common_scale='consistent' if (lo > -margin and hi < margin) else 'excluded' if (lo > margin or hi < -margin) else 'undecided')
            else:   # bound only: censoring sits at the wider widths when t_gen grows with w, then the naive slope bounds b from above
                bnd = r.b_naive_censored_at_budget
                row.update(b_bound_naive=bnd, verdict='excluded by the bound' if bp - margin > bnd else 'undecided (bound only)')
            rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(A.OUT + '/n2_models.csv', index=False)
    return out


if __name__ == '__main__':
    d = A.prep(sys.argv[1])
    A.OUT = sys.argv[2]
    os.makedirs(A.OUT, exist_ok=True)
    pd.set_option('display.width', 250, 'display.max_columns', 60)
    s = n3_slices(d); print(s.T.to_string())
    print(n3_peaks(d).to_string())
    print(tfit_fine(d).T.to_string())
    print(n1(d).T.to_string())
    e, c = n2(d); print(e.to_string()); print(c.to_string())
    tab = ab_table(d); print(tab.T.to_string())
    ac = alpha_c(d); print(ac.to_string())
    print(n2_models(tab, ac).to_string())
    print(n1_idea(d).T.to_string())
