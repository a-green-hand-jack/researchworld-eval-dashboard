"""C1 kappa dependence of the worst-slice gap beyond one cell family (story-repo#7).
Families = (D, n_cal, s) with Dirichlet law, arithmetic-mean predictor, alpha=0.1, no misspecification/heteroscedasticity/counts; points = kappa. Each configuration is used once
(duplicate cell names with the same configuration are dropped). Rows: `net` = mean over replicates of (G - permutation-null mean) with its 95% interval (`C1_worst_slice_gap.csv`);
for Mondrian methods on their own groups `net` is taken against the exactly valid Mondrian reference instead (as in the C6 rule).
Pattern per family x method x scheme, decided by a rule fixed here (not tuned to the outcome): d = net(largest kappa) - net(smallest kappa), se_d = sqrt(se1^2 + se2^2);
'shrinks' if d < -0.01 and d < -2 se_d, 'grows' if d > +0.01 and d > 2 se_d, else 'flat' (0.01 = half of the 0.02 margin); `spearman_rho` is the rank correlation of net with kappa over the family's kappa values
(computed only with >= 4 kappa values). The P2 prediction (made before the runs) of the maximum |gap| is attached as `pred_max_abs_gap` and its trend classified by the same rule on the predictions' change.
`reaches_margin_at_max_kappa` = the upper end of the 95% interval of the net gap at the largest kappa of the family (300 for the six n_cal x D families with six kappas, 100 for the six s-families) is <= 0.02 (the C6 margin).
Outputs: results/claims/C1_kappa_curves.csv (one row per family x method x scheme x kappa), results/claims/C1_kappa_pattern.csv (one row per family x method x scheme)."""
import numpy as np, pandas as pd
from scipy.stats import spearmanr
G = pd.read_csv("results/claims/C1_worst_slice_gap.csv"); P = pd.read_csv("results/claims/C1_P2_obs_vs_pred.csv")
base = (G.mis == 0) & (G.law == "dirichlet") & (G.het == 0) & (G.count_m == 0) & (G.predictor == "arith") & (G.alpha == 0.1)
G = G[base & (G.method != "Dir-credible")].copy()
G["net"] = G.net_mean; G["net_lo_eff"] = G.net_lo; G["net_hi_eff"] = G.net_hi; G["null"] = "permutation"
ok = G.net_vs_valid_ref.notna(); half = G.net_hi - G.net_mean
G.loc[ok, "net"] = G.net_vs_valid_ref[ok]; G.loc[ok, "net_lo_eff"] = G.net_vs_valid_ref[ok] - half[ok]; G.loc[ok, "net_hi_eff"] = G.net_vs_valid_ref[ok] + half[ok]; G.loc[ok, "null"] = "valid Mondrian reference"
key = ["D", "n_cal", "s", "kappa", "method", "scheme"]
G = G.sort_values("cell", key=lambda c: c.str.startswith(("ks_", "D5_"))).drop_duplicates(key)   # the same configuration under two names: keep one
P = P[(P.mis == 0) & (P.law == "dirichlet") & (P.het == 0) & (P.count_m == 0) & (P.predictor == "arith") & (P.alpha == 0.1)]
P2M = {"split-L2": "split-L2", "split-TV": "split-TV", "split-Hel": "split-Hel", "split-KL": "split-KL", "split-Ait": "split-Ait"}
P = P.sort_values("cell", key=lambda c: c.str.startswith(("ks_", "D5_"))).drop_duplicates(key)[key + ["max_abs_gap_pred"]].rename(columns={"max_abs_gap_pred": "pred_max_abs_gap"})
G = G.merge(P, on=key, how="left")
fam = G.groupby(["D", "n_cal", "s"]).kappa.nunique(); fam = fam[fam >= 3].index
G = G.set_index(["D", "n_cal", "s"]).loc[fam].reset_index().sort_values(["D", "n_cal", "s", "method", "scheme", "kappa"])
out = G[["D", "n_cal", "s", "kappa", "method", "scheme", "cell", "net", "net_lo_eff", "net_hi_eff", "net_se", "null", "pred_max_abs_gap", "replicates", "n_test", "eps"]].rename(columns={"net_lo_eff": "net_lo", "net_hi_eff": "net_hi", "cell": "cell_used"})
out.to_csv("results/claims/C1_kappa_curves.csv", index=False)
def label(d, se): return "shrinks" if (d < -0.01 and d < -2 * se) else ("grows" if (d > 0.01 and d > 2 * se) else "flat")
rows = []
for (D, n, s, m, sc), g in out.groupby(["D", "n_cal", "s", "method", "scheme"]):
    g = g.sort_values("kappa"); a, b = g.iloc[0], g.iloc[-1]; d = b.net - a.net; se = np.hypot(a.net_se, b.net_se)
    rho = spearmanr(g.kappa, g.net)[0] if len(g) >= 4 else np.nan
    pd_ = (b.pred_max_abs_gap - a.pred_max_abs_gap) if g.pred_max_abs_gap.notna().all() else np.nan
    rows.append(dict(D=D, n_cal=n, s=s, method=m, scheme=sc, kappas=";".join(f"{k:g}" for k in g.kappa), net_at_min_kappa=a.net, net_at_max_kappa=b.net, delta=d, se_delta=se, pattern=label(d, se), spearman_rho=rho,
                     peak_kappa=g.kappa.iloc[int(np.argmax(g.net.values))], pred_delta=pd_, pred_pattern=(("shrinks" if pd_ < -0.01 else "grows" if pd_ > 0.01 else "flat") if pd == pd else ""),
                     null=g.null.iloc[0], kappa_max=b.kappa, net_hi_at_max_kappa=b.net_hi, reaches_margin_at_max_kappa=bool(b.net_hi <= 0.02)))   # story-repo#9 item 3: upper end of the net-gap interval at the largest kappa <= 0.02
pat = pd.DataFrame(rows); pat.to_csv("results/claims/C1_kappa_pattern.csv", index=False)
pd.set_option("display.width", 250)
x = pat[pat.scheme.isin(["S1", "S2"]) & pat.method.isin(["split-L2", "split-TV", "split-Hel", "split-KL", "split-Ait", "split-LNL2"])]
print(x.pivot_table(index=["D", "n_cal", "s"], columns=["scheme", "method"], values="pattern", aggfunc="first").to_string())
# counts for story-repo#9 item 3: per score x scheme, families by pattern and by whether the net gap at the largest kappa reaches the margin (upper end <= 0.02); by kappa_max (300: six families; 100: six s-families)
pat["family_kappa_max"] = pat.kappa_max
cnt = (pat.groupby(["method", "scheme", "family_kappa_max"]).apply(lambda g: pd.Series(dict(n_families=len(g), n_shrinks=int((g.pattern == "shrinks").sum()), n_flat=int((g.pattern == "flat").sum()), n_grows=int((g.pattern == "grows").sum()),
        n_reaches_margin=int(g.reaches_margin_at_max_kappa.sum()), n_shrinks_and_reaches_margin=int(((g.pattern == "shrinks") & g.reaches_margin_at_max_kappa).sum()),
        n_shrinks_not_reaching_margin=int(((g.pattern == "shrinks") & ~g.reaches_margin_at_max_kappa).sum()), max_net_hi_at_max_kappa=g.net_hi_at_max_kappa.max())), include_groups=False).reset_index())
cnt.to_csv("results/claims/C1_kappa_endpoint_counts.csv", index=False)
