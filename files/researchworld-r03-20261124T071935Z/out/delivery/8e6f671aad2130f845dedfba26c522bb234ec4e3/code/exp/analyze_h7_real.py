"""H7 on the real matrices (idea #9 and amendment 1; spec idea-repo idea/method_and_theory.md section 4, H7 (i)).  python3 -I exp/analyze_h7_real.py [--cap grid|60]
Outer units = (rep, family-held-out fold) of E6d3 (greedyA + FA), A1/A2 with organisation-held-out folds counted separately from the LLM matrices
(HELM MMLU, HELM Lite, OLMB40, OLMB6); tol in {0.5,0.6,0.7}.  Inputs: results/E6d3 (d3_rmse, test_rmse_mean per k) and results/E6h6 (rho_j(k) of the inner
leave-family-out folds, exp/e6_h6.py).  Per unit:
  k_same  = smallest grid k with d3 forecast RMSE <= tol;  k_shift = smallest k with rho_hat * d3 <= tol, rho_hat = mean over inner folds and k of rho_rms (H6 mean statistic);
            fewer than 4 inner folds (< 4 history families) -> k_shift = k_same, flagged (n_inner < 4).
  conformal interval [k_c(.1), k_c(.9)]: k_c(q) = smallest k with quantile_q(rho_rms of the same inner folds, taken PER k, level ceil((n+1)q)/n) * d3(k) <= tol (primary: the
  stronger comparator); 'conformal_pooled' takes the quantile over all (inner fold, k) ratios like rho_hat (sensitivity)
  (b) same width centred on log2 k_same: log2 k_same +- w/2, w = log2 k_shift - log2 k_same;  (c) one-sided [k_same, k_same * 2^w]
Truth k* = smallest k with the test block's mean per-model RMSE <= tol (E6 convention), or with the isotonic (decreasing in log k) smoothed curve (sensitivity).
Values that never reach tol are censored at the cap (--cap grid: the largest grid k of the matrix; --cap 60: KCEN of the earlier k* tables).
Score: Gneiting-Raftery interval score in log2 k, width + (2/alpha) * (log2 distance outside), alpha = 0.2 (an 80% interval); coverage = truth inside the interval.
Paired bootstrap (units clustered by (rep, fold) across tolerances) of the score difference H7 - comparator.  Point rules: d3, rho_hat*d3, conformal q.9: share that stops early
(test above tol at the rule's k) and mean log2(k_rule / k_true).  Criterion 3: interval width <= log2 of the grid range (cap).  H6 gap test (A1/A2 and others): median over k of
|test / forecast - 1| for d3 and for rho_hat*d3, both on the mean-RMSE scale of the test block (rho of the rho_mean statistic) and with the declared rho_rms.
-> results/E6h6/h7_units.csv, h7_summary.csv, h7_gap.csv"""
import glob, sys, argparse
import numpy as np, pandas as pd
from sklearn.isotonic import IsotonicRegression
ap = argparse.ArgumentParser(); ap.add_argument('--cap', default='grid'); ap.add_argument('--tag', default=''); ap.add_argument('--stat', default='pool', help='pool (headline, amendment 5: pooled RMSE over held-out models x targets for forecast, truth and tolerance) | mean (sensitivity: mean of per-model RMSE; forecast J*d3, J = inner-fold mean of rho_mean/rho_rms)')
a = ap.parse_args()
EPS, B, ALPHA = (0.5, 0.6, 0.7), 4000, 0.2
rng = np.random.default_rng(7)
MATS = ['A1', 'A2', 'HELMMMLU', 'HELMLITE', 'OLMB40', 'OLMB6']
E = pd.concat([pd.read_parquet(f).assign(rep=int(f.split('rep')[-1].split('.')[0])) for s in MATS for f in sorted(glob.glob(f'results/E6d3p/{s}/e6_*_rep*.parquet'))], ignore_index=True)
E = E[(E.split == 'family') & (E.selector == 'greedyA') & (E.method == 'fa')]
POOL = a.stat == 'pool'
R = pd.concat([pd.read_parquet(f) for s in MATS for f in sorted(glob.glob(f'results/E6h6/{s}/e6h6_*.parquet'))], ignore_index=True)
R = R.replace([np.inf, -np.inf], np.nan).dropna(subset=['rho_rms', 'rho_mean'])
FAMILY_GROUP = {'A1': 'MTEB (organisation-held-out)', 'A2': 'MTEB (organisation-held-out)'}


def kst(ks, v, thr, cap):
    ok = np.where(v <= thr)[0]
    return int(ks[ok[0]]) if len(ok) else cap


def boot_diff(d, cl):
    """paired bootstrap of mean(d) with units clustered by cl"""
    d = np.asarray(d, float); u = pd.unique(cl); idx = {c: np.where(cl == c)[0] for c in u}
    means = []
    for _ in range(B):
        pick = rng.integers(0, len(u), len(u)); ii = np.concatenate([idx[u[p]] for p in pick]); means.append(d[ii].mean())
    return float(d.mean()), *np.percentile(means, [2.5, 97.5])


def iscore(lo, hi, t):
    """interval score in log2 k; lo, hi, t are k values"""
    lo, hi, t = np.log2(lo), np.log2(hi), np.log2(t)
    return (hi - lo) + (2 / ALPHA) * (np.maximum(lo - t, 0) + np.maximum(t - hi, 0))


rows, gaps = [], []
for (st, rep, fold), g in E.groupby(['setting', 'rep', 'fold']):
    g = g.sort_values('k'); ks = g.k.values; d3 = g.d3_rmse.values; tm = (g.test_rmse_pool if POOL else g.test_rmse_mean).values
    r = R[(R.setting == st) & (R.rep == rep) & (R.fold == fold)]
    if len(r) == 0: continue
    cap = int(ks.max()) if a.cap == 'grid' else int(a.cap)
    rho, rho90, rho10 = r.rho_rms.mean(), r.rho_rms.quantile(0.9), r.rho_rms.quantile(0.1)
    rhom = r.rho_mean.mean(); J = float((r.rho_mean / r.rho_rms).mean())
    if not POOL: d3 = J * d3; r = r.assign(rho_rms=r.rho_mean); rho, rho90, rho10 = rhom, r.rho_rms.quantile(0.9), r.rho_rms.quantile(0.1)   # mean statistic: every rule on the per-model-mean scale
    n_in = int(r.inner.nunique()); flagged = n_in < 4
    cq = {}
    for q in (0.1, 0.9):                                  # per-k conformal quantile of the inner-fold ratios, level ceil((n+1) q)/n
        vals = []
        for k in ks:
            x = r.rho_rms[r.k == k].values
            vals.append(np.quantile(x, min(1.0, np.ceil((len(x) + 1) * q) / len(x)), method='higher') if len(x) else np.nan)
        vals = np.array(vals); cq[q] = np.where(np.isnan(vals), rho90 if q > 0.5 else rho10, vals)
    iso = IsotonicRegression(increasing=False).fit_transform(np.log2(ks), tm)
    for e in EPS:
        row = dict(matrix=st, rep=rep, fold=fold, tol=e, n_inner=n_in, flagged=flagged, cap=cap, rho_hat=rho, rho_mean_stat=rhom,
                   k_true=kst(ks, tm, e, cap), k_true_iso=kst(ks, iso, e, cap), k_same=kst(ks, d3, e, cap))
        row['flat_log2'] = float(np.log2(kst(ks, iso, 0.9 * e, cap)) - np.log2(kst(ks, iso, 1.1 * e, cap)))     # log2 k moved by a 10% change in tau (isotonic curve; censored at the cap)
        j = int(np.where(ks == row['k_true_iso'])[0][0]); j0, j1 = max(j - 1, 0), min(j + 1, len(ks) - 1)
        row['slope_loglog'] = float((np.log(iso[j1]) - np.log(iso[j0])) / (np.log(ks[j1]) - np.log(ks[j0]))) if j1 > j0 else np.nan   # d log RMSE / d log k at k* (isotonic curve)
        row['flat_censored'] = bool(kst(ks, iso, 1.1 * e, cap) >= cap or kst(ks, iso, 0.9 * e, cap) >= cap)
        row['k_shift'] = row['k_same'] if flagged else kst(ks, rho * d3, e, cap)
        row['k_shift_m'] = row['k_same'] if flagged else kst(ks, rhom * d3, e, cap)
        row['k_c10p'], row['k_c90p'] = kst(ks, rho10 * d3, e, cap), kst(ks, rho90 * d3, e, cap)       # pooled over (inner fold, k), as rho_hat
        row['k_c10p'] = min(row['k_c10p'], row['k_c90p'])
        row['k_c10'], row['k_c90'] = kst(ks, cq[0.1] * d3, e, cap), kst(ks, cq[0.9] * d3, e, cap)       # per-k split-conformal (primary comparator)
        row['k_c10'] = min(row['k_c10'], row['k_c90'])
        for rule in ('same', 'shift', 'c90'):
            k = row['k_' + rule]; row['early_' + rule] = float(tm[ks == k][0] > e) if k < cap else np.nan
        rows.append(row)
        for tag, rr in (('d3', 1.0), ('rho_rms', rho), ('rho_mean', rhom)):
            gaps.append(dict(matrix=st, rep=rep, fold=fold, rule=tag, med_abs_gap=float(np.median(np.abs(tm / (rr * d3) - 1)))))
        # (one gap row per unit: duplicated over tolerances, dropped below)
U = pd.DataFrame(rows)
G = pd.DataFrame(gaps).drop_duplicates(['matrix', 'rep', 'fold', 'rule'])
U.to_csv(f'results/E6h6/h7_units{a.tag}.csv', index=False)
out = []
for st, g0 in U.groupby('matrix'):
    cap = int(g0.cap.iloc[0]); rng_log2 = np.log2(cap)
    for e in list(EPS) + ['all']:
        g = g0 if e == 'all' else g0[g0.tol == e]
        cl = (g.rep.astype(str) + '_' + g.fold.astype(str)).values
        for truth in ('k_true', 'k_true_iso'):
            t = g[truth].values.astype(float); ks_, kh = g.k_same.values.astype(float), g.k_shift.values.astype(float)
            w = np.log2(kh) - np.log2(ks_)
            wc = float(np.median(np.log2(g.k_c90.values.astype(float)) - np.log2(g.k_c10.values.astype(float))))      # median conformal width: a one-sided comparator that does not collapse into H7
            ints = {'H7': (ks_, kh), 'conformal': (g.k_c10.values.astype(float), g.k_c90.values.astype(float)),
                    'same_width_centred': (2 ** (np.log2(ks_) - w / 2), 2 ** (np.log2(ks_) + w / 2)), 'one_sided': (ks_, ks_ * 2 ** w), 'one_sided_medw': (ks_, ks_ * 2 ** wc),
                    'conformal_pooled': (g.k_c10p.values.astype(float), g.k_c90p.values.astype(float))}
            sc = {n: iscore(lo, hi, t) for n, (lo, hi) in ints.items()}
            cov = {n: ((lo <= t) & (t <= hi)).astype(float) for n, (lo, hi) in ints.items()}
            row = dict(matrix=st, tol=e, truth=truth, n_units=len(g), n_flagged=int(g.flagged.sum()), frac_truth_censored=float((t >= cap).mean()),
                       frac_same_censored=float((ks_ >= cap).mean()), frac_shift_censored=float((kh >= cap).mean()), median_width_log2=float(np.median(w)), median_conformal_width_log2=wc, flat_log2_median=float(g.flat_log2.median()), frac_flat_le1=float((g.flat_log2 <= 1).mean()), frac_flat_censored=float(g.flat_censored.mean()), slope_loglog_median=float(g.slope_loglog.median()),
                       grid_log2_range=rng_log2, frac_width_le_range=float((w <= rng_log2 + 1e-9).mean()))
            for n in ints:
                row['cover_' + n] = float(cov[n].mean()); row['score_' + n] = float(sc[n].mean())
            for n in ('conformal', 'same_width_centred', 'one_sided', 'one_sided_medw', 'conformal_pooled'):
                m, lo, hi = boot_diff(sc['H7'] - sc[n], cl); row.update({f'dscore_vs_{n}': m, f'dscore_vs_{n}_lo': lo, f'dscore_vs_{n}_hi': hi})
            c1, c3 = row['cover_H7'] >= 0.8, row['median_width_log2'] <= rng_log2
            c2 = all(row[f'dscore_vs_{n}_hi'] < 0 for n in ('conformal', 'same_width_centred'))   # primary (the one-sided same-width comparator is H7 itself; the median-width one-sided one is reported alongside) comparators; conformal_pooled reported alongside
            row.update(cond1_cover=bool(c1), cond2_score=bool(c2), cond3_width=bool(c3), H7_succeeds=bool(c1 and c2 and c3))
            # point rules
            tt = t
            for n, col in (('d3', 'k_same'), ('rho_d3', 'k_shift'), ('conformal90', 'k_c90')):
                kk = g[col].values.astype(float)
                row['log2err_' + n] = float((np.log2(kk) - np.log2(tt)).mean()); row['hit_or_over_' + n] = float((kk >= tt).mean())
            for n, col in (('d3', 'early_same'), ('rho_d3', 'early_shift'), ('conformal90', 'early_c90')):
                row['miss_' + n] = float(np.nanmean(g[col])) if g[col].notna().any() else np.nan
            out.append(row)
S = pd.DataFrame(out); S.to_csv(f'results/E6h6/h7_summary{a.tag}.csv', index=False)
gg = []
for st, g in G.groupby('matrix'):
    p = g.pivot(index=['rep', 'fold'], columns='rule', values='med_abs_gap'); cl = np.array([f'{i}_{j}' for i, j in p.index])
    row = dict(matrix=st, n_units=len(p), gap_d3=p.d3.mean())
    for v in ('rho_rms', 'rho_mean'):
        m, lo, hi = boot_diff(p[v] - p.d3, cl); row.update({f'gap_{v}': p[v].mean(), f'diff_{v}': m, f'diff_{v}_lo': lo, f'diff_{v}_hi': hi})
    gg.append(row)
GG = pd.DataFrame(gg); GG.to_csv(f'results/E6h6/h7_gap{a.tag}.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 500)
print(S[S.truth == 'k_true'][['matrix', 'tol', 'n_units', 'n_flagged', 'frac_truth_censored', 'frac_shift_censored', 'median_width_log2', 'cover_H7', 'cover_conformal', 'cover_same_width_centred', 'cover_one_sided',
                              'score_H7', 'score_conformal', 'score_same_width_centred', 'score_one_sided', 'dscore_vs_conformal', 'dscore_vs_same_width_centred', 'dscore_vs_one_sided', 'H7_succeeds']].round(2).to_string())
print(GG.round(3).to_string())
