"""k* on the synthetic grids with the d3 forecast (post-hoc, request idea-review #8).  python3 -I exp/analyze_kstar_synth.py
Input: results/E1d3/d3_*.parquet (fresh seed 4242; g1 E1 grid N=48, g2 other spectra, g3 N=24/96; reps per cell in cells.csv).
Unit = (grid, kind, N, h, M, rep, plug).  Rule k* = smallest k in {1,2,3,5,8,12,20} with sqrt(forecast / mean_pred) <= tau (mean_pred = MSE of the mean predictor on the
test sample, as figdata/kstar.csv); KCEN=30 if never.  Truth uses the measured test MSE of the same fit.  Forecasts: oracle (true parameters), naive, fm (first-version
finite-M), d3.  Summaries of log2(k_rule/k_true): 'all' (censored at KCEN), 'uncens' (both reached) and 'truthreached' (units where the truth reached tau; a rule that never stops counts at KCEN), pooled and per M, per h; frac_*_censored;
paired |log2| difference of d3 vs fm and vs naive.  Domain flag: qk_over_M_at_d3_stop (q_k of the fit at the d3 stop, over M) in kstar_units.csv; cells with q_k/M > 0.4 (idea-repo domain) are flagged
per cell in results/E1d3/qk_domain.csv (H5' gaps).  No k* summary is restricted to the domain: selecting units by their d3 stop would drop the units that never stop.
-> results/E1d3/{kstar_units,kstar_summary,qk_domain}.csv"""
import glob
import numpy as np, pandas as pd
KCEN, TAUS, B = 30, (0.5, 0.6, 0.7), 4000
FC = ['oracle', 'naive', 'fm', 'd3']
rng = np.random.default_rng(0)
D = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob('results/E1d3/d3_*.parquet'))], ignore_index=True)
unit = ['grid', 'kind', 'N', 'h', 'M', 'rep', 'plug']
rows = []
for key, g in D.groupby(unit):
    g = g.sort_values('k'); ks = g.k.values; mp = g.mean_pred.values
    for tau in TAUS:
        def kst(col):
            ok = np.where(np.sqrt(g[col].values / mp) <= tau)[0]
            return int(ks[ok[0]]) if len(ok) else KCEN
        r = dict(zip(unit, key)); r['tau'] = tau; r['k_true'] = kst('measured')
        for f in FC:
            r['k_' + f] = kst(f)
        j = np.where(ks == r['k_d3'])[0]; r['qk_over_M_at_d3_stop'] = float(g.qk.values[j[0]] / key[4]) if len(j) else np.nan
        rows.append(r)
U = pd.DataFrame(rows); U.to_csv('results/E1d3/kstar_units.csv', index=False)


def boot(x):
    x = np.asarray(x, float)
    if len(x) < 2: return (float(x.mean()) if len(x) else np.nan), np.nan, np.nan
    idx = rng.integers(0, len(x), (B, len(x))); b = x[idx].mean(1)
    return float(x.mean()), *np.percentile(b, [2.5, 97.5])


def summarise(g, label):
    out = []
    kt = g.k_true.values; err = {}
    for f in FC:
        kr = g['k_' + f].values; d = np.log2(kr) - np.log2(kt); err[f] = d
        both = (kr < KCEN) & (kt < KCEN)
        r = dict(label, rule=f, n_units=len(g), frac_true_censored=float((kt >= KCEN).mean()), frac_rule_censored=float((kr >= KCEN).mean()),
                 frac_both_censored=float(((kr >= KCEN) & (kt >= KCEN)).mean()), n_uncens=int(both.sum()),
                 kstar_rule_median=float(np.median(kr)), kstar_true_median=float(np.median(kt)))
        m, lo, hi = boot(d); r.update(log2_ratio_all=m, all_lo=lo, all_hi=hi, mean_abs_log2_all=float(np.abs(d).mean()))
        if both.sum() >= 2:
            m, lo, hi = boot(d[both]); r.update(log2_ratio_uncens=m, uncens_lo=lo, uncens_hi=hi, mean_abs_log2_uncens=float(np.abs(d[both]).mean()))
        tr = kt < KCEN                     # truth reached: a rule that never stops counts at KCEN (overshoot)
        if tr.sum() >= 2:
            m, lo, hi = boot(d[tr]); r.update(log2_ratio_truthreached=m, tr_lo=lo, tr_hi=hi, n_truthreached=int(tr.sum()))
        out.append(r)
    for f in ('d3', 'oracle'):
        for ref in ('fm', 'naive'):
            m, lo, hi = boot(np.abs(err[f]) - np.abs(err[ref]))
            for r in out:
                if r['rule'] == f: r.update({f'absdiff_vs_{ref}': m, f'absdiff_vs_{ref}_lo': lo, f'absdiff_vs_{ref}_hi': hi})
    return out


S = []
for (grid, plug, tau), g in U.groupby(['grid', 'plug', 'tau']):
    S += summarise(g, dict(grid=grid, plug=plug, tau=tau, by='all', level='all'))
    for M, x in g.groupby('M'): S += summarise(x, dict(grid=grid, plug=plug, tau=tau, by='M', level=M))
    for h, x in g.groupby('h'): S += summarise(x, dict(grid=grid, plug=plug, tau=tau, by='h', level=h))
for (plug, tau), g in U.groupby(['plug', 'tau']):
    S += summarise(g, dict(grid='all', plug=plug, tau=tau, by='all', level='all'))
    for M, x in g.groupby('M'): S += summarise(x, dict(grid='all', plug=plug, tau=tau, by='M', level=M))
    for h, x in g.groupby('h'): S += summarise(x, dict(grid='all', plug=plug, tau=tau, by='h', level=h))
S = pd.DataFrame(S); S.to_csv('results/E1d3/kstar_summary.csv', index=False)
# H5' gap with q_k/M per cell (domain of the law)
C = pd.read_csv('results/E1d3/cells.csv'); C['qk_over_M'] = C.qk / C.M; C['in_domain'] = C.qk_over_M <= 0.4
C.to_csv('results/E1d3/qk_domain.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30); pd.set_option('display.max_rows', 500)
c = ['grid', 'plug', 'tau', 'by', 'level', 'rule', 'n_units', 'kstar_rule_median', 'kstar_true_median', 'log2_ratio_all', 'all_lo', 'all_hi', 'frac_true_censored', 'frac_rule_censored', 'log2_ratio_uncens', 'uncens_lo', 'uncens_hi', 'n_uncens', 'log2_ratio_truthreached', 'tr_lo', 'tr_hi', 'absdiff_vs_fm', 'absdiff_vs_fm_lo', 'absdiff_vs_fm_hi']
print(S[(S.by == 'all') & (S.plug == 'cv') & (S.grid == 'all')][c].round(2).to_string())
print(S[(S.by.isin(['M', 'h'])) & (S.plug == 'cv') & (S.grid == 'all') & (S.rule.isin(['fm', 'd3'])) & (S.tau == 0.6)][c[:2] + c[3:5] + c[5:6] + c[7:14]].round(2).to_string())
print('d3 stop outside the q_k/M<=0.4 domain:', (U.qk_over_M_at_d3_stop > 0.4).mean().round(4), ' (units that stop:', U.qk_over_M_at_d3_stop.notna().mean().round(3), ')')
for plug in ('cv', 'true_r'):
    x = C[C.plug == plug]
    print(plug, 'cells', len(x), 'in domain', int(x.in_domain.sum()), '| pass10 d3 in/out:', round((x[x.in_domain].gap_d3 <= .1).mean(), 3), round((x[~x.in_domain].gap_d3 <= .1).mean(), 3),
          '| max gap in', round(x[x.in_domain].gap_d3.max(), 3), 'out', round(x[~x.in_domain].gap_d3.max(), 3))
print(C[(C.gap_d3 > 0.10)][['grid', 'plug', 'kind', 'N', 'h', 'M', 'k', 'qk', 'qk_over_M', 'sgap_naive', 'sgap_fm', 'sgap_d3']].round(3).to_string())
