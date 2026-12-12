"""k* stopping rules on the pooled estimand (amendment 5; request paper-repo #10).  python3 -I exp/analyze_kstar_pooled.py
Per matrix and tolerance eps (absolute standardised RMSE; forecast, truth and tolerance all pooled RMSE over held-out models x targets, E6d3p, family-held-out folds, 5 reps x 5 folds):
rules naive (first-version plug-in, pred_rmse), d3, rho_hat x d3 (k_shift), per-k split-conformal q90 (k_c90); units = (rep, fold).  Truth = smallest grid k with the pooled test RMSE <= eps, censored at the matrix' largest grid k.
log2_ratio_truthreached = mean log2(k_rule / k_true) over units whose truth reached eps (a rule that never stops is set to the largest grid k); log2_ratio_both = over units where truth and rule both reached.
CI = percentile bootstrap clustered by (rep, fold).  -> results/E6h6/kstar_pooled.csv"""
import glob
import numpy as np, pandas as pd
MATS = ['A1', 'A2', 'HELMMMLU', 'HELMLITE', 'OLMB40', 'OLMB6']
U = pd.read_csv('results/E6h6/h7_units.csv')
E = pd.concat([pd.read_parquet(f).assign(rep=int(f.split('rep')[-1].split('.')[0])) for s in MATS for f in sorted(glob.glob(f'results/E6d3p/{s}/e6_*_rep*.parquet'))], ignore_index=True)
E = E[(E.split == 'family') & (E.selector == 'greedyA') & (E.method == 'fa')]
rng = np.random.default_rng(11)
nv = {}
for (m, rep, fold), g in E.groupby(['setting', 'rep', 'fold']):
    g = g.sort_values('k'); ks = g.k.values; v = g.pred_rmse.values
    for e in (0.5, 0.6, 0.7):
        ok = np.where(v <= e)[0]; nv[(m, rep, fold, e)] = int(ks[ok[0]]) if len(ok) else int(ks.max())
U['k_naive'] = [nv.get((r.matrix, r.rep, r.fold, r.tol), np.nan) for r in U.itertuples()]
def boot(x, cl, B=4000):
    u = pd.unique(cl); idx = {c: np.where(cl == c)[0] for c in u}; mm = []
    for _ in range(B):
        ii = np.concatenate([idx[u[p]] for p in rng.integers(0, len(u), len(u))]); mm.append(np.mean(x[ii]))
    return np.percentile(mm, [2.5, 97.5])
rows = []
for (m, e), g in U.groupby(['matrix', 'tol']):
    cap = int(g.cap.iloc[0]); cl = (g.rep.astype(str) + '_' + g.fold.astype(str)).values
    for rule, col in (('naive', 'k_naive'), ('d3', 'k_same'), ('rho_hat_x_d3', 'k_shift'), ('conformal_q90', 'k_c90')):
        kr, kt = g[col].values.astype(float), g.k_true.values.astype(float)
        d = np.log2(kr) - np.log2(kt); tr = kt < cap; both = tr & (kr < cap)
        row = dict(matrix=m, tol=e, rule=rule, n_units=len(g), kcap=cap, frac_truth_reached=float(tr.mean()), n_truth_reached=int(tr.sum()), n_both_reached=int(both.sum()),
                   frac_rule_never_stops=float((kr >= cap).mean()), median_k_rule=float(np.median(kr)), median_k_true=float(np.median(kt)))
        if tr.sum():
            row['log2_ratio_truthreached'] = float(d[tr].mean()); row['tr_lo'], row['tr_hi'] = boot(d[tr], cl[tr])
        if both.sum():
            row['log2_ratio_both'] = float(d[both].mean()); row['both_lo'], row['both_hi'] = boot(d[both], cl[both])
        rows.append(row)
S = pd.DataFrame(rows); S.to_csv('results/E6h6/kstar_pooled.csv', index=False)
pd.set_option('display.width', 250)
print(S[S.tol == 0.7][['matrix', 'rule', 'n_truth_reached', 'n_both_reached', 'log2_ratio_truthreached', 'tr_lo', 'tr_hi', 'log2_ratio_both', 'frac_rule_never_stops']].round(2).to_string())
