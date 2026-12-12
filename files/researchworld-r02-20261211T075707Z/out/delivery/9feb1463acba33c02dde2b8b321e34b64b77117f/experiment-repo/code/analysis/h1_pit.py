"""H1 / C1: coverage given the calibration set against the exact Beta(k, n+1-k) law (DESIGN.md section 1, H1).

For every (cell, score) the 200 replications give an estimate c_i of the coverage given the calibration set, with
estimation error se_i (finite test draws / finite x sample). Under H0 the true coverage C_i ~ Beta(a, b) and
c_i ~ Beta convolved with N(0, se_i^2), so PIT_i = E_{C~Beta}[Phi((c_i - C)/se_i)] is uniform; computed by quadrature on
J quantile nodes of the Beta law. Per cell: KS test of PIT uniformity; mean coverage c_bar vs the Beta mean (z test with
the empirical SD over replications). Holm over all (cell, score) tests of the file at family-wise 5%.
Mondrian cells are not covered by the Beta law: reported as marginal coverage vs 1-alpha - 3 SE only.
usage: python3 analysis/h1_pit.py results/tidy/cases.parquet results/h1_pit_tests.csv [--atomic]"""
import sys
import numpy as np, pandas as pd
from scipy import stats

J = 4000


def pit(c, se, a, b):
    nodes = stats.beta.ppf((np.arange(J) + 0.5) / J, a, b)
    return stats.norm.cdf((c[:, None] - nodes[None, :]) / np.maximum(se[:, None], 1e-12)).mean(1)


def holm(p, level=0.05):
    o = np.argsort(p); m = len(p); rej = np.zeros(m, bool)
    for r, i in enumerate(o):
        if p[i] <= level / (m - r): rej[i] = True
        else: break
    return rej


def run(df):
    keys = ["generator", "regime", "n_cal", "score_family", "score_scale", "calibration", "tie_rule", "N_votes"]
    rows = []
    for k, g in df.groupby(keys, dropna=False):
        a, b = g.beta_a.iloc[0], g.beta_b.iloc[0]
        row = dict(zip(keys, k))
        row.update(n_rep=len(g), cov_mean=g.coverage_given_cal.mean(), cov_sd=g.coverage_given_cal.std(),
                   beta_mean=a / (a + b), mean_se=g.coverage_se.mean())
        if g.calibration.iloc[0] == "split":
            u = pit(g.coverage_given_cal.values, g.coverage_se.values, a, b)
            row["ks_stat"], row["ks_p"] = stats.kstest(u, "uniform")
            # variance of the estimate under H0: Beta variance + mean se^2
            v = a * b / ((a + b) ** 2 * (a + b + 1)) + (g.coverage_se ** 2).mean()
            z = (g.coverage_given_cal.mean() - a / (a + b)) / np.sqrt(v / len(g))
            row["mean_z"], row["mean_p"] = z, 2 * stats.norm.sf(abs(z))
        else:  # Mondrian: marginal coverage >= 1 - alpha - 3 SE
            se = g.coverage_given_cal.std() / np.sqrt(len(g))
            row["mean_z"] = (g.coverage_given_cal.mean() - (1 - g.alpha.iloc[0])) / se
            row["ks_p"] = row["mean_p"] = np.nan
            row["fail_mondrian_3se"] = bool(row["mean_z"] < -3)
        rows.append(row)
    out = pd.DataFrame(rows)
    for col in ("ks_p", "mean_p"):
        m = out[col].notna()
        out.loc[m, col + "_holm_reject"] = holm(out.loc[m, col].values)
    return out


if __name__ == "__main__":
    df = pd.read_parquet(sys.argv[1])
    df = df[df.score_scale != "oracle_scale"] if "--no-oracle" in sys.argv else df
    out = run(df)
    out.to_csv(sys.argv[2], index=False)
    sp = out[out.calibration == "split"]
    print(f"{len(sp)} split cells x scores; Holm rejections: KS {int(sp.ks_p_holm_reject.sum())}, mean {int(sp.mean_p_holm_reject.sum())}; "
          f"min KS p {sp.ks_p.min():.3g}, min mean p {sp.mean_p.min():.3g}; share KS p<0.05 {np.mean(sp.ks_p < .05):.3f}; Mondrian 3SE failures {int(out.get('fail_mondrian_3se', pd.Series(dtype=bool)).sum())}")
