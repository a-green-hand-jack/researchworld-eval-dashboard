"""Is the bias cut of a design ordered by exposure mass at the corners? (Outline rev. 11, review 6.) From c4_vs_bernoulli.csv (which carries the outcome-free exposure
shares of corner_mass.py): for reg_frac on the non-zero-bias outcomes (quad_b1, sat4; thresh0.5 shown separately), one row per design cell with |bias| ratio to
Bernoulli (same graph instances, h, p), the cell's share of units with realised exposure above 0.8 (`share_hi`, the treated end) and below 0.2 (`share_lo`) and the
same for the Bernoulli cell. Output: c4_corner_mass.csv (cells), c4_corner_mass_by.csv: for each p and outcome (and the arms pooled, or one arm), Spearman of the
ratio with share_hi, share_lo and share_hi - share_hi_B, and an OLS of log(ratio) on (share_hi, share_lo) with and without arm indicators (R^2, F test of the arm indicators:
does arm identity add anything once the corner shares are known?); `R2_hi_only` / `R2_lo_only` / `corr_hi_lo` say how far the treated end can be separated from the control end. Cells with a bias ratio whose Bernoulli denominator is within 3 SE of zero are dropped (undecidable)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments"))
import numpy as np, pandas as pd
from scipy import stats
import common as C
SUM = os.path.join(C.RES, "summary")

def ols_r2(X, y):
    X = np.column_stack([np.ones(len(y))] + X); b, *_ = np.linalg.lstsq(X, y, rcond=None); r = y - X @ b
    return 1 - (r @ r) / ((y - y.mean()) @ (y - y.mean())), X.shape[1], float(r @ r)

def main():
    c = pd.read_csv(os.path.join(SUM, "c4_vs_bernoulli.csv"), keep_default_na=False, na_values=[""])
    c = c[(c.estimator == "reg_frac") & c.outcome.isin(["quad_b1", "sat4", "thresh0.5"]) & (c.frac_defined >= 0.95)].copy()
    c["decidable_B"] = c.bias_B.abs() > 3 * c.bias_se_B
    c["arm"] = c.config
    c["share_hi_excess"] = c.share_hi - c.share_hi_B
    keep = ["h_in", "p", "arm", "cfg", "k_req", "level_sd", "cut_frac", "outcome", "bias", "bias_B", "abs_bias_ratio", "cuts_bias", "raises_bias", "decidable_B", "dlog_rmse",
            "share_hi", "share_lo", "share_hi_B", "share_lo_B", "share_hi_excess", "sd_x", "sd_x_B"]
    c[keep].to_csv(os.path.join(SUM, "c4_corner_mass.csv"), index=False, float_format="%.5g")
    rows = []
    c = c[c.decidable_B]
    for p in (0.3, 0.5):
        for oc, grp in (("quad_b1", ["quad_b1"]), ("sat4", ["sat4"]), ("quad_b1+sat4", ["quad_b1", "sat4"]), ("thresh0.5", ["thresh0.5"])):
            d = c[(c.p == p) & c.outcome.isin(grp)]
            for sub, f in (("all arms", d.arm.notna()), ("saturation arms", d.arm.str.startswith("sat")), ("cluster arms", d.arm.str.startswith("cluster")),
                           ("sat (narrow)", d.arm == "sat"), ("sat_satw", d.arm == "sat_satw"), ("sat_satu", d.arm == "sat_satu")):
                e = d[f]
                if len(e) < 8: continue
                r = dict(p=p, outcome=oc, subset=sub, n=len(e))
                for v in ("share_hi", "share_lo", "share_hi_excess", "cut_frac", "level_sd"):
                    r["rho_" + v] = stats.spearmanr(e[v], e.abs_bias_ratio)[0]
                y = np.log(e.abs_bias_ratio.values)
                r2s, k1, rss1 = ols_r2([e.share_hi.values, e.share_lo.values], y)
                # can the treated end be told from the control end? (share_hi and share_lo are collinear across designs; at p = 0.5 they are equal for the symmetric designs)
                r["corr_hi_lo"] = float(np.corrcoef(e.share_hi, e.share_lo)[0, 1]) if e.share_hi.std() > 0 and e.share_lo.std() > 0 else np.nan
                r["R2_hi_only"] = ols_r2([e.share_hi.values], y)[0]; r["R2_lo_only"] = ols_r2([e.share_lo.values], y)[0]
                arms = sorted(e.arm.unique())
                if len(arms) > 1:
                    D = [(e.arm == a).astype(float).values for a in arms[1:]] + ([e.outcome.eq("sat4").astype(float).values] if len(grp) > 1 else [])
                    r2a, k2, rss2 = ols_r2([e.share_hi.values, e.share_lo.values] + D, y)
                    Fv = ((rss1 - rss2) / (k2 - k1)) / (rss2 / (len(y) - k2)); r.update(R2_shares=r2s, R2_shares_arms=r2a, F_arm=Fv, p_F_arm=float(stats.f.sf(Fv, k2 - k1, len(y) - k2)), n_arms=len(arms))
                else: r.update(R2_shares=r2s)
                rows.append(r)
    o = pd.DataFrame(rows); o.to_csv(os.path.join(SUM, "c4_corner_mass_by.csv"), index=False, float_format="%.4g")
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    print(o.to_string())
if __name__ == "__main__": main()
