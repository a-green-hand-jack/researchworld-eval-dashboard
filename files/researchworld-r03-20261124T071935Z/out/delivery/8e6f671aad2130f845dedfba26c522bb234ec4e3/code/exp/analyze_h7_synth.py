"""H7 on the synthetic family-shift world (E10; request idea #9).  python3 -I exp/analyze_h7_synth.py [DIR ...]  (default results/E10)
-> results/E10/{h7_synth_units,h7_synth_summary,h7_synth_rho}.csv
Input: results/E10/e10_*.parquet (exp/e10_h7_synth.py): per (cell, rep, held-out family g, k): oracle MSE (2000 fresh models of the held-out family), the unit's own measured MSE, d3 forecast,
rho_hat (H6 mean statistic, pooled over inner folds and k), pooled quantiles, per-k conformal quantiles.  Tolerances: abs tau in {0.7,0.8,0.9} on sqrt(MSE / mean-predictor MSE) and floor-relative
delta in {0.2,0.4,0.8} (MSE <= (1+delta)^2 x floor: truth with the held-out family's true floor, rules with the fit's floor_hat).  Truth k* = smallest grid k whose ORACLE curve meets the tolerance
(censored at the grid maximum 40); 'own' = the unit's own measured MSE (sensitivity).  Rules (forecast MSE vs threshold, rho is an RMS multiplier so MSE x rho^2):
  same = d3;  shift = rho_hat^2 d3 (fewer than 4 inner folds, F < 4 families: = same, flagged; 'shift_always' ignores the flag);  c10 / c90 = per-k split-conformal quantiles (level ceil((n+1)q)/n) of the
  inner-fold ratios; q90p = pooled 0.9-quantile of the inner ratios (the H6 stopping statistic).
H7 interval [k_same, k_shift], judged as 80%: comparators conformal [k_c10, k_c90], same-width centred on k_same, one-sided same-width (identical to H7 by construction, reported), interval score
width + (2/0.2) x distance outside (log2 k).  Per cell: coverage, score, paired bootstrap (clustered by rep) of H7 - comparator, median width vs log2 40.  Point rules: miss rate (oracle above the tolerance at the
rule's k, among units where the rule stops), mean log2(k_rule / k_true) (all, censored at 40; and where both reach), share never stopping.  rho_hat vs the true outer ratio sqrt(oracle / d3) pooled over k.
"""
import glob, sys
import numpy as np, pandas as pd
from sklearn.isotonic import IsotonicRegression
dirs = sys.argv[1:] or ['results/E10']
B, KCEN, ALPHA = 2000, 40, 0.2
TAUS, DELTAS = (0.7, 0.8, 0.9), (0.2, 0.4, 0.8)
rng = np.random.default_rng(3)
D = pd.concat([pd.read_parquet(f) for d in dirs for f in sorted(glob.glob(f'{d}/e10_*.parquet'))], ignore_index=True)
cellcols = ['kind', 'h', 'M', 'F', 's', 'bal', 'literal']
unit = cellcols + ['rep', 'unit']
rows, rhos = [], []
for key, g in D.groupby(unit):
    g = g.sort_values('k'); ks = g.k.values
    def kst(ok):
        w = np.where(ok)[0]; return int(ks[w[0]]) if len(w) else KCEN
    n_in = int(g.n_inner.iloc[0]); flagged = n_in < 4
    rho, rq90 = g.rho_mean.values, g.rho_q90.values; c10, c90 = g.rho_k_c10.values, g.rho_k_c90.values
    true_ratio = float(np.sqrt(g.oracle.values / g.d3.values).mean())
    rhos.append(dict(zip(unit, key), rho_hat=float(rho[0]), true_outer_ratio=true_ratio, n_inner=n_in))
    mp = g.mean_pred.values
    specs = [('abs', t, t ** 2 * mp, t ** 2 * mp) for t in TAUS] + [('rel', d, (1 + d) ** 2 * g.floor_mse.values, (1 + d) ** 2 * g.floor_hat.values) for d in DELTAS]
    for tt, tol, thr_true, thr_rule in specs:
        r = dict(zip(unit, key)); r.update(tol_type=tt, tol=tol, n_inner=n_in, flagged=flagged)
        r['k_true'] = kst(g.oracle.values <= thr_true); r['k_own'] = kst(g.measured.values <= thr_true)
        fc = {'same': g.d3.values, 'shift_always': rho ** 2 * g.d3.values, 'c10': c10 ** 2 * g.d3.values, 'c90': c90 ** 2 * g.d3.values, 'q90p': rq90 ** 2 * g.d3.values}
        for f, v in fc.items():
            k = kst(v <= thr_rule); r['k_' + f] = k
            r['miss_' + f] = float(g.oracle.values[ks == k][0] > thr_true[ks == k][0]) if k < KCEN else np.nan
        if tt == 'abs':          # flatness (amendment 5): log2 k moved by a 10% change in tau on the isotonic (decreasing in log k) oracle curve; censored at the grid maximum
            iso = IsotonicRegression(increasing=False).fit_transform(np.log2(ks), g.oracle.values)
            r['flat_log2'] = float(np.log2(kst(iso <= (0.9 * tol) ** 2 * mp)) - np.log2(kst(iso <= (1.1 * tol) ** 2 * mp)))
            r['flat_censored'] = bool(kst(iso <= (0.9 * tol) ** 2 * mp) >= KCEN or kst(iso <= (1.1 * tol) ** 2 * mp) >= KCEN)
        r['k_shift'] = r['k_same'] if flagged else r['k_shift_always']; r['miss_shift'] = r['miss_same'] if flagged else r['miss_shift_always']
        r['k_c10'] = min(r['k_c10'], r['k_c90'])
        rows.append(r)
U = pd.DataFrame(rows); U.to_csv('results/E10/h7_synth_units.csv', index=False); pd.DataFrame(rhos).to_csv('results/E10/h7_synth_rho.csv', index=False)


def iscore(lo, hi, t):
    lo, hi, t = np.log2(lo), np.log2(hi), np.log2(t)
    return (hi - lo) + (2 / ALPHA) * (np.maximum(lo - t, 0) + np.maximum(t - hi, 0))


def boot_diff(d, rep):
    d = pd.Series(d).groupby(np.asarray(rep)).mean().values; idx = rng.integers(0, len(d), (B, len(d))); m = d[idx].mean(1)
    return float(d.mean()), *np.percentile(m, [2.5, 97.5])


out = []
for key, g in U.groupby(cellcols + ['tol_type', 'tol']):
    row = dict(zip(cellcols + ['tol_type', 'tol'], key)); row['n_units'] = len(g); row['n_reps'] = int(g.rep.nunique()); row['flagged'] = bool(g.flagged.iloc[0])
    for truth in ('k_true', 'k_own'):
        t = g[truth].values.astype(float); ks_, kh, kha = g.k_same.values.astype(float), g.k_shift.values.astype(float), g.k_shift_always.values.astype(float)
        w = np.log2(kh) - np.log2(ks_)
        wc = float(np.median(np.log2(g.k_c90.values.astype(float)) - np.log2(g.k_c10.values.astype(float))))   # median conformal width (cell): one-sided comparator that does not collapse into H7
        ints = {'H7': (ks_, kh), 'conformal': (g.k_c10.values.astype(float), g.k_c90.values.astype(float)), 'centred': (2 ** (np.log2(ks_) - w / 2), 2 ** (np.log2(ks_) + w / 2)),
                'onesided': (ks_, ks_ * 2 ** w), 'onesided_medw': (ks_, ks_ * 2 ** wc), 'H7_always': (ks_, kha)}
        sc = {n: iscore(lo, hi, t) for n, (lo, hi) in ints.items()}
        sfx = '' if truth == 'k_true' else '_own'
        row['frac_truth_censored' + sfx] = float((t >= KCEN).mean())
        for n, (lo, hi) in ints.items():
            row[f'cover_{n}{sfx}'] = float(((lo <= t) & (t <= hi)).mean()); row[f'score_{n}{sfx}'] = float(sc[n].mean())
        for n in ('conformal', 'centred', 'onesided', 'onesided_medw', 'H7_always'):
            m, lo, hi = boot_diff(sc['H7'] - sc[n], g.rep.values); row.update({f'dscore_vs_{n}{sfx}': m, f'dscore_vs_{n}{sfx}_lo': lo, f'dscore_vs_{n}{sfx}_hi': hi})
        if truth == 'k_true':
            row['median_width_log2'] = float(np.median(w)); row['median_conformal_width_log2'] = wc
            if 'flat_log2' in g: row['flat_log2_median'] = float(g.flat_log2.median()); row['frac_flat_le1'] = float((g.flat_log2 <= 1).mean()); row['frac_flat_censored'] = float(g.flat_censored.mean())
            row['frac_width_le_range'] = float((w <= np.log2(KCEN) + 1e-9).mean())
            row['bracket_same_shiftalways'] = float(((ks_ <= t) & (t <= kha)).mean())
    kt = g.k_true.values.astype(float)
    for f in ('same', 'shift', 'shift_always', 'c90', 'c10', 'q90p'):
        kr = g['k_' + f].values.astype(float); dd = np.log2(kr) - np.log2(kt); both = (kr < KCEN) & (kt < KCEN)
        row[f'miss_{f}'] = float(np.nanmean(g['miss_' + f])) if (kr < KCEN).any() else np.nan; row[f'never_{f}'] = float((kr >= KCEN).mean())
        row[f'log2ratio_{f}'] = float(dd.mean()); row[f'log2ratio_uncens_{f}'] = float(dd[both].mean()) if both.sum() else np.nan; row[f'n_uncens_{f}'] = int(both.sum())
    out.append(row)
S = pd.DataFrame(out); S.to_csv('results/E10/h7_synth_summary.csv', index=False)
R = pd.DataFrame(rhos); rs = R.groupby(cellcols).apply(lambda g: pd.Series(dict(rho_hat=g.rho_hat.mean(), true_ratio=g.true_outer_ratio.mean(), sd_rho_hat=g.rho_hat.std(), corr=g.rho_hat.corr(g.true_outer_ratio)))).reset_index()
rs.to_csv('results/E10/h7_synth_rho_cells.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 800)
print(rs.round(3).to_string())
print(S[S.tol_type == 'abs'][cellcols + ['tol', 'frac_truth_censored', 'cover_H7', 'cover_conformal', 'cover_centred', 'score_H7', 'score_conformal', 'score_centred', 'dscore_vs_conformal', 'miss_same', 'miss_shift', 'miss_c90', 'miss_q90p']].round(2).to_string())
