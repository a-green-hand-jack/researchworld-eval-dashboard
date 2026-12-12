"""H6 scoring (post-hoc): forecast_shift = rho_hat * d3, rho_hat from leave-family-out folds INSIDE the history (exp/h6_shift.py).
usage: python3 -I exp/analyze_h6.py -> results/H6/{rho.csv, gap.csv, gap_by_k.csv, stopping.csv}
1. gap test: median over the k grid of the relative RMSE gap (pooled over outer units), H6 variants vs d3 alone; paired bootstrap over the
   outer units (rep, fold) of the difference (negative = H6 better); signed gap.  H6 'fails' on a matrix if the CI of the difference includes 0
   (or is positive).
2. stopping: tolerance eps_j = pooled measured RMS of the matrix at three reference grid points (2nd, middle, 2nd-last k); rule k = smallest grid k
   whose forecast RMS <= eps (never = no stop); miss = measured RMS (the unit's test fold) at the chosen k > eps.  Rules: naive, d3, H6 variants,
   split-conformal with random calibration (E6 style) and with the leave-family-out calibration of the same inner folds.
Variants: mean / q90 over inner folds and k (declared before scoring: mean for the gap test, q90 for stopping); w / wq90 = the same weighted by the number of inner
test models (added after seeing that unweighted ratios of 1-3-model inner folds are heavy-tailed: post-hoc, labelled); pk_* = per-k versions."""
import os
import numpy as np, pandas as pd
import sys
SET = sys.argv[1:] or ['A1', 'A2', 'HELMMMLU', 'HELMLITE', 'LIVEBENCH', 'OLMB6', 'OLMB40']
KS = [1, 2, 3, 5, 8, 12, 20]
B = 4000
rng = np.random.default_rng(0)


def wq(x, w, q):
    o = np.argsort(x); x, w = np.asarray(x)[o], np.asarray(w)[o]; c = np.cumsum(w) / w.sum()
    return float(x[min(np.searchsorted(c, q), len(x) - 1)])


def rho_variants(I, ks):
    """I: inner rows of one outer unit. returns {variant: {k: rho}} (pooled variants are constant in k)."""
    I = I.assign(rho=np.sqrt(I.measured / I.d3))
    out = {}
    out['mean'] = {k: I.rho.mean() for k in ks}; out['q90'] = {k: I.rho.quantile(.9) for k in ks}
    out['w'] = {k: np.sqrt((I.n_test * I.measured).sum() / (I.n_test * I.d3).sum()) for k in ks}
    out['wq90'] = {k: wq(I.rho.values, I.n_test.values, .9) for k in ks}
    for nm, f in (('pk_mean', lambda g: g.rho.mean()), ('pk_q90', lambda g: g.rho.quantile(.9)),
                  ('pk_w', lambda g: np.sqrt((g.n_test * g.measured).sum() / (g.n_test * g.d3).sum()))):
        v = {k: f(g) for k, g in I.groupby('k')}
        out[nm] = {k: v.get(k, out['w'][k]) for k in ks}
    return out


VAR = ['mean', 'q90', 'w', 'wq90', 'pk_mean', 'pk_q90', 'pk_w']
rho_rows, gap_rows, byk_rows, stop_rows = [], [], [], []
for s in SET:
    O = pd.read_parquet(f'results/H6/{s}/outer.parquet'); I = pd.read_parquet(f'results/H6/{s}/inner.parquet'); C = pd.read_parquet(f'results/H6/{s}/cal.parquet')
    units = sorted(set(zip(O.rep, O.fold))); ks_all = sorted(O.k.unique())
    # per-unit forecasts: columns f_<name> (MSE scale)
    O = O.set_index(['rep', 'fold', 'k']).sort_index(); I_ = {u: g for u, g in I.groupby(['rep', 'fold'])}
    for u in units:
        ks = sorted(O.loc[u].index); rv = rho_variants(I_[u], ks)
        for v in VAR:
            O.loc[[(u[0], u[1], k) for k in ks], 'f_' + v] = [rv[v][k] ** 2 * O.loc[(u[0], u[1], k), 'd3'] for k in ks]
        ora = np.sqrt(O.loc[u].measured / O.loc[u].d3)
        rho_rows.append(dict(setting=s, rep=u[0], fold=u[1], n_inner=I_[u].inner.nunique(), M=O.loc[u].M.iloc[0], **{f'rho_{v}': rv[v][ks[len(ks) // 2]] for v in VAR},
                             rho_outer_oracle=float(np.sqrt((O.loc[u].n_test * O.loc[u].measured).sum() / (O.loc[u].n_test * O.loc[u].d3).sum()))))
    O = O.reset_index(); O['f_d3'] = O.d3; O['f_naive'] = O.naive
    ks_gap = [k for k in KS if k in set(ks_all)]
    FC = ['f_naive', 'f_d3'] + ['f_' + v for v in VAR]
    # ---- gap test
    mat = {f: O.pivot_table(index=['rep', 'fold'], columns='k', values=f) for f in FC + ['measured']}
    mat = {f: m[ks_gap].values for f, m in mat.items()}   # (units, ks)

    def med_gap(idx, f):
        P = mat[f][idx].mean(0); Mm = mat['measured'][idx].mean(0)
        g = (np.sqrt(P) - np.sqrt(Mm)) / np.sqrt(Mm)
        return np.median(np.abs(g)), g.mean(), g

    n = len(mat['measured']); full = np.arange(n); bi = rng.integers(0, n, (B, n))
    for f in FC:
        mg, sg, g = med_gap(full, f)
        row = dict(setting=s, forecast=f[2:], n_units=n, med_abs_gap=mg, mean_signed_gap=sg, max_abs_gap=np.abs(g).max())
        bs = np.array([med_gap(ix, f)[0] for ix in bi]); bs_d3 = np.array([med_gap(ix, 'f_d3')[0] for ix in bi])
        d = bs - bs_d3
        row.update(diff_vs_d3=mg - med_gap(full, 'f_d3')[0], diff_lo=np.percentile(d, 2.5), diff_hi=np.percentile(d, 97.5))
        gap_rows.append(row)
        for k, gg in zip(ks_gap, g):
            byk_rows.append(dict(setting=s, forecast=f[2:], k=k, signed_gap=gg))
    # ---- stopping
    Pm = O.groupby('k').measured.mean().pipe(np.sqrt); kk = list(Pm.index)
    refs = sorted({kk[1], kk[len(kk) // 2], kk[-2]}) if len(kk) >= 3 else kk
    Cc = C.groupby(['rep', 'fold', 'k']).measured.mean(); Cd = {u: g.set_index('k').measured for u, g in C.groupby(['rep', 'fold'])}
    Ifam = {u: g.groupby('k').apply(lambda x: (x.n_test * x.measured).sum() / x.n_test.sum(), include_groups=False) for u, g in I.groupby(['rep', 'fold'])}

    def conf_q(x):                      # split-conformal quantile (level ceil((n+1)*0.9)/n) of the inner-fold RMS
        x = np.sqrt(x.values); n = len(x); return np.quantile(x, min(np.ceil((n + 1) * 0.9) / n, 1.0))
    Ifq = {u: g.groupby('k').measured.apply(conf_q) for u, g in I.groupby(['rep', 'fold'])}
    for kref in refs:
        eps = float(Pm[kref])
        for rule in ['naive', 'd3'] + VAR + ['conf_rand', 'conf_fam', 'conf_fam_q90']:
            ks_, miss, nostop, kr_l, kt_l, over = 0, [], [], [], [], []
            for u in units:
                g = O[(O.rep == u[0]) & (O.fold == u[1])].sort_values('k')
                meas = np.sqrt(g.measured.values); kg = g.k.values
                if rule == 'conf_rand': fr = np.sqrt(Cd[u].reindex(kg).values)
                elif rule == 'conf_fam': fr = np.sqrt(Ifam[u].reindex(kg).values)
                elif rule == 'conf_fam_q90': fr = Ifq[u].reindex(kg).values
                elif rule in ('naive', 'd3'): fr = np.sqrt(g['f_' + rule].values)
                else: fr = np.sqrt(g['f_' + rule].values)
                ok = np.where(fr <= eps)[0]; okt = np.where(meas <= eps)[0]
                kt = kg[okt[0]] if len(okt) else np.nan
                if len(ok) == 0: nostop.append(True); miss.append(np.nan); kr_l.append(np.nan)
                else:
                    nostop.append(False); j = ok[0]; miss.append(float(meas[j] > eps)); kr_l.append(kg[j])
                kt_l.append(kt)
            miss = np.array(miss); st = ~np.array(nostop)
            m = np.nanmean(miss) if st.any() else np.nan
            bs = [np.nanmean(miss[ix]) for ix in rng.integers(0, len(units), (B, len(units))) if (~np.isnan(miss[ix])).any()]
            kr = np.array(kr_l, float); kt = np.array(kt_l, float); both = ~np.isnan(kr) & ~np.isnan(kt)
            stop_rows.append(dict(setting=s, eps=eps, k_ref=kref, rule=rule, n_units=len(units), frac_no_stop=float(np.mean(nostop)), miss_rate=m,
                                  miss_lo=np.percentile(bs, 2.5) if bs else np.nan, miss_hi=np.percentile(bs, 97.5) if bs else np.nan,
                                  k_rule_median=np.nanmedian(kr) if st.any() else np.nan, k_true_median=np.nanmedian(kt) if (~np.isnan(kt)).any() else np.nan,
                                  frac_true_exists=float((~np.isnan(kt)).mean()), mean_log2_ratio=float(np.mean(np.log2(kr[both] / kt[both]))) if both.any() else np.nan))
R = pd.DataFrame(rho_rows); G = pd.DataFrame(gap_rows); K = pd.DataFrame(byk_rows); S = pd.DataFrame(stop_rows)
# pooled over the reference tolerances: decisions = units x tolerances
S['n_stop'] = (S.n_units * (1 - S.frac_no_stop)).round(); S['n_miss'] = S.n_stop * S.miss_rate.fillna(0)
Z = S.groupby(['setting', 'rule']).agg(n_dec=('n_units', 'sum'), n_stop=('n_stop', 'sum'), n_miss=('n_miss', 'sum')).reset_index()
Z['frac_no_stop'] = 1 - Z.n_stop / Z.n_dec; Z['miss_rate'] = Z.n_miss / Z.n_stop.where(Z.n_stop > 0)
Z['k_log2_ratio'] = S.assign(w=S.n_stop * S.mean_log2_ratio.notna()).groupby(['setting', 'rule']).apply(lambda g: np.nansum(g.mean_log2_ratio.fillna(0) * g.w) / g.w.sum() if g.w.sum() else np.nan, include_groups=False).values
Z.to_csv('results/H6/stopping_summary.csv', index=False)
R.to_csv('results/H6/rho.csv', index=False); G.to_csv('results/H6/gap.csv', index=False); K.to_csv('results/H6/gap_by_k.csv', index=False); S.to_csv('results/H6/stopping.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30); pd.set_option('display.max_rows', 500)
print(G.round(3).to_string())
print(R.groupby('setting')[[c for c in R.columns if c.startswith('rho_')]].mean().round(3).to_string())
