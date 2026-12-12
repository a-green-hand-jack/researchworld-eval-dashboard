"""Primary endpoint: per (regime, n, estimator) aggregate over benchmarks the RMSE ratio to random mean.
 - per-benchmark win count (ratio < 1) and two-sided sign test
 - random-effects meta-analysis (DerSimonian-Laird) of per-benchmark log ratios, SE from the clustered bootstrap
 - H1 non-inferiority: upper 95% limit of the pooled ratio <= 1.05; Holm over the primary family
usage: 11_primary.py <cell_summary.csv> <out csv> [comma list of benchmarks to exclude]"""
import sys, numpy as np, pandas as pd
from scipy import stats
df = pd.read_csv(sys.argv[1])
df = df[df.param == "ALL"]
EXCL = sys.argv[3].split(",") if len(sys.argv) > 3 else []
df = df[~df.bench.isin(EXCL)]
PRIMARY_N = (50, 200)
FAMILY = [("neyman", "diff_src"), ("neyman", "dsplit_lr"), ("neyman", "diff_lr")]
M = 1.05


def dl(logr, se):
    w = 1 / se ** 2
    mu = (w * logr).sum() / w.sum()
    Q = (w * (logr - mu) ** 2).sum()
    k = len(logr)
    tau2 = max(0.0, (Q - (k - 1)) / (w.sum() - (w ** 2).sum() / w.sum())) if k > 1 else 0.0
    ws = 1 / (se ** 2 + tau2)
    mu = (ws * logr).sum() / ws.sum()
    se_mu = np.sqrt(1 / ws.sum())
    return mu, se_mu, tau2


rows = []
for (regime, n, sel, est), g in df.groupby(["regime", "n", "sel", "est"]):
    g = g.dropna(subset=["rmse_ratio"])
    if len(g) < 2:
        continue
    lr, se = np.log(g.rmse_ratio.values), g.rmse_logratio_se.values
    se = np.maximum(se, 1e-4)
    mu, sm, tau2 = dl(lr, se)
    wins = int((g.rmse_ratio < 1).sum())
    k = len(g)
    rows.append(dict(regime=regime, n=n, sel=sel, est=est, k_bench=k, wins=wins, sign_p=stats.binomtest(wins, k, 0.5).pvalue,
                     pooled_ratio=np.exp(mu), lo=np.exp(mu - 1.96 * sm), hi=np.exp(mu + 1.96 * sm), tau=np.sqrt(tau2),
                     p_noninf=stats.norm.cdf((mu - np.log(M)) / sm), p_superior=stats.norm.cdf(mu / sm),
                     median_ratio=g.rmse_ratio.median(), worst_ratio=g.rmse_ratio.max()))
out = pd.DataFrame(rows)
fam = out[out.apply(lambda r: (r.sel, r.est) in FAMILY and r.n in PRIMARY_N, axis=1)].copy()
# Holm over family on the non-inferiority tests
fam = fam.sort_values("p_noninf")
m = len(fam)
fam["p_noninf_holm"] = np.minimum(1, np.maximum.accumulate((m - np.arange(m)) * fam.p_noninf.values))
fam["noninferior_H1"] = (fam.hi <= M) & (fam.p_noninf_holm < 0.05)
out["is_named_primary"] = ((out.sel == "neyman") & (out.est == "diff_src")).astype(int)
out = out.merge(fam[["regime", "n", "sel", "est", "p_noninf_holm", "noninferior_H1"]], how="left", on=["regime", "n", "sel", "est"])
out.to_csv(sys.argv[2], index=False)
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30)
print(out[out.apply(lambda r: r.n in PRIMARY_N, axis=1)].round(3).to_string())
