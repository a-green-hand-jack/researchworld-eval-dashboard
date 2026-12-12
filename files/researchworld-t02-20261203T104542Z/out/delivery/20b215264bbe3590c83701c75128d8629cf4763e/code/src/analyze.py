"""Analysis of results/main_runs.csv -> results/analysis/*.csv  (python3 src/analyze.py results/main_runs.csv results/analysis)
Estimators: right-censored log-normal regression (stats.tobit_fit) for log-delay with cell-specific scale; cluster
bootstrap over seeds (stats.cluster_boot) for derived quantities.  Outcome D (fit, not generalized within budget) is a
right-censored delay with lower bound ln(budget - t_fit); outcome A (never fits) has no delay and is counted separately."""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stats

DELTA = 0.10          # equivalence margin on ln-delay across the tested width range (fixed in design.md before main runs)
TAU = int(os.environ.get('GROK_TAU', 99))   # accuracy threshold (percent) for t_fit/t_gen; core 99, robustness 90/95


def load(path):
    d = pd.read_csv(path)
    d['out'] = d[f'outcome{TAU}']
    d['clock_rate'] = d.lr * d.wd
    d['delay'] = d[f'delay{TAU}']
    d['tfit'], d['tgen'] = d[f't_fit{TAU}'], d[f't_gen{TAU}']
    if TAU != 99:  # norms at the crossings of this threshold (summarize.py), under the names the analyses use
        for nm in ('n_tot', 'n_E', 'n_W1', 'n_W2'):
            d[nm + '_fit'], d[nm + '_gen'] = d[f'{nm}_fit{TAU}'], d[f'{nm}_gen{TAU}']
    # survival-style response for delay: observed (C) or right-censored (D)
    ok = d.out.isin(['C', 'D']) & (d.labels == 'true')
    d['has_delay'] = ok
    d['cens'] = (d.out == 'D') & ok
    lb = np.where(d.out == 'D', d.budget - d.tfit, d.delay)
    d['ln_delay'] = np.where(ok & (lb > 0), np.log(np.where(lb > 0, lb, 1)), np.nan)
    # outcome B: generalizes no later than fit -> delay<=0 ("no grokking"); kept out of delay regressions, counted
    d['grid'] = d.cell.str.replace(r'_w\d+$', '', regex=True)
    return d


def cell_table(d):
    rows = []
    for c, g in d.groupby('cell'):
        r = dict(cell=c, n=len(g), p=g.p.iloc[0], alpha=g.alpha.iloc[0], d=g.d.iloc[0], w=g.w.iloc[0], n_params=g.n_params.iloc[0],
                 scheme=g.param_scheme.iloc[0], s=g.init_scale_s.iloc[0], wd=g.wd.iloc[0], lr=g.lr.iloc[0], budget=g.budget.iloc[0],
                 nA=(g.out == 'A').sum(), nB=(g.out == 'B').sum(), nC=(g.out == 'C').sum(), nD=(g.out == 'D').sum(),
                 med_tfit=g.tfit[g.tfit >= 0].median(), med_tgen=g.tgen[g.tgen >= 0].median(), med_delay=g.delay.median(),
                 n0=g.n_tot_0.mean(), n_fit=g.n_tot_fit.mean(), n_gen=g.n_tot_gen.mean(), nE_gen=g.n_E_gen.mean())
        h = g[g.has_delay & g.ln_delay.notna()]
        r['n_uncensored'] = int((~h.cens).sum())
        if len(h) >= 3 and r['n_uncensored'] >= 3:  # Tobit mean is unidentified with < 3 uncensored runs: left NaN (median is then a lower bound)
            if h.cens.any():
                t = stats.tobit_fit(np.ones((len(h), 1)), h.ln_delay.values, h.cens.values)
                r['mean_ln_delay'], r['se_ln_delay'], r['sd_ln_delay'] = t['b'][0], np.sqrt(t['cov_b'][0, 0]), float(np.exp(t['g'][0]))
            else:
                r['mean_ln_delay'], r['sd_ln_delay'] = h.ln_delay.mean(), h.ln_delay.std(ddof=1)
                r['se_ln_delay'] = r['sd_ln_delay'] / np.sqrt(len(h))
        rows.append(r)
    return pd.DataFrame(rows)


def width_trend(d, grid_prefix, schemes, wmin=0, response='ln_delay'):
    """Tobit of response on ln w with cell-specific sigma.  Returns slope (per ln w) and the implied total change over the range."""
    out = []
    for sc in schemes:
        g = d[(d.cell.str.startswith(grid_prefix)) & (d.param_scheme == sc) & (d.w >= wmin) & d[response].notna()]
        if g.w.nunique() < 3 or len(g) < 8:
            continue
        X = np.c_[np.ones(len(g)), np.log(g.w.values)]
        Z = pd.get_dummies(g.cell).values.astype(float)
        t = stats.tobit_fit(X, g[response].values, g.cens.values if response == 'ln_delay' else np.zeros(len(g), bool), Z)
        sl, se = t['b'][1], np.sqrt(t['cov_b'][1, 1])
        rng = np.log(g.w.max() / g.w.min())
        res = stats.tost_slope(sl * rng, se * rng, DELTA)
        out.append(dict(prefix=grid_prefix, scheme=sc, response=response, wmin=g.w.min(), wmax=g.w.max(), n=len(g), n_cens=int(g.cens.sum()),
                        slope_per_lnw=sl, se=se, change_over_range=res['est'], ci90_lo=res['lo'], ci90_hi=res['hi'],
                        equivalent_within_delta=res['equivalent'], outside_delta=res['refuted'], delta=DELTA))
    return pd.DataFrame(out)


def s_shift(d):
    """P4b: per (w, wd, lr) group of the s-sweep, paired by seed: measured shift in delay vs prediction (steps)."""
    rows = []
    g0 = d[d.cell.str.match(r'E2(w)?_')].copy()
    for (w, wd, lr), g in g0.groupby(['w', 'wd', 'lr']):
        base = g[g.init_scale_s == 1.0].set_index('seed_init')
        # E2w cells use distinct seed block per exp; pairs are within the same exp (same seeds across s)
        for s, gs in g[g.init_scale_s != 1.0].groupby('init_scale_s'):
            gs = gs.set_index('seed_init')
            ix = gs.index.intersection(base.index)
            for i in ix:
                a, b = gs.loc[i], base.loc[i]
                if a.out == 'C' and b.out == 'C':
                    rows.append(dict(w=w, wd=wd, lr=lr, s=s, seed=i, meas=(a.delay - b.delay), pred=np.log(a.n_tot_fit / b.n_tot_fit) / (lr * wd),
                                     pred_lns=np.log(s) / (lr * wd), meas_tgen=a.tgen - b.tgen))
    return pd.DataFrame(rows)


def clock_check(d):
    """P4a per run: delay*lr*wd vs ln(norm_fit/norm_gen), total and embedding-only and per-layer."""
    g = d[d.out == 'C'].copy()
    g['clock'] = g.delay * g.lr * g.wd
    out = []
    for nm in ('n_tot', 'n_E', 'n_W1', 'n_W2'):
        x = np.log(g[nm + '_fit'] / g[nm + '_gen']); y = g.clock
        m = x.notna() & y.notna()
        A = np.c_[np.ones(m.sum()), x[m]]
        beta = np.linalg.lstsq(A, y[m], rcond=None)[0]
        res = y[m] - A @ beta
        out.append(dict(norm=nm, n=int(m.sum()), intercept=beta[0], slope=beta[1], resid_sd=res.std(ddof=2),
                        mean_clock=float(y[m].mean()), mean_lnratio=float(x[m].mean())))
    return pd.DataFrame(out)


if __name__ == '__main__':
    d = load(sys.argv[1]); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    ct = cell_table(d); ct.to_csv(f'{out}/cell_table.csv', index=False)
    wt = pd.concat([width_trend(d, 'E1_', ['standard', 'norm-matched', 'mup'], 0, r) for r in ('ln_delay',)] +
                   [width_trend(d, 'E1_', ['standard', 'norm-matched', 'mup'], 128, r) for r in ('ln_delay',)])
    wt.to_csv(f'{out}/width_trend.csv', index=False)
    sh = s_shift(d); sh.to_csv(f'{out}/s_shift_pairs.csv', index=False)
    cc = clock_check(d); cc.to_csv(f'{out}/clock_check.csv', index=False)
    print(ct[['cell', 'n', 'nA', 'nB', 'nC', 'nD', 'med_tfit', 'med_tgen', 'med_delay', 'mean_ln_delay', 'se_ln_delay']].round(2).to_string())
    print(wt.round(3).to_string()); print(cc.round(3).to_string())
