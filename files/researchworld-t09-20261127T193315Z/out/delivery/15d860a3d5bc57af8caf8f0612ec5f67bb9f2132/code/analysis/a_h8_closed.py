"""H8 closed form (idea-repo Brief rev. 7): the REG-L / design-based crossover at
    n_exp* = c^2 / (b_L^2 + sigma^2 L / n)         (design-based variance c^2/n_exp = REG-L MSE),
equivalently n* = (c^2/pi - sigma^2 L) / b_L^2 with pi = n_exp / n.  b_L = |exact projection bias| (n-independent), L = mean Lpop_L, sigma = 1, c = the global
constant of a_h8_collapse (median of sd_HAJ sqrt(n_exp), n <= 20000).  The relaxation bias of the design-based estimator is ignored, which favours the design side.
Per (d, kappa) cell of E3c: observed crossing = log-interpolation in n of log(rmse_design_best / rmse_L) = 0 (design_best = best of the Hajek kr in {.1,.2,.3} by data),
predicted = smallest n* over kr.  Variant 2 (post hoc): the relaxation bias b_kr of the Hajek estimator enters, n* = (c^2/pi - sigma^2 L)/(b_L^2 - b_kr^2).  Output E3c_closed_form.csv (one row per cell), E3c_closed_form_summary.csv (share within a factor 2, median log ratio)."""
import numpy as np
import pandas as pd
from analysis.summarize import load

OUT = "results/tables"
KRS = (0.1, 0.2, 0.3)


def main():
    c3 = load("E3c")
    hc = pd.read_csv(f"{OUT}/E3c_hajek_c.csv")
    c = float(hc[hc.n <= 20000].c.median())
    cells = pd.read_csv(f"{OUT}/E3c_cells.csv")
    rows = []
    for (d, k), s in c3.groupby(["d_", "kappa"]):
        b = float((s.proj_L - s.tau).mean().__abs__())
        sig = float(s.sigma.iloc[0])
        L = float(s.Lpop_L.mean())
        pi = {kr: float((s[f"nexp_{kr}"] / s.n_).mean()) for kr in KRS}
        pred = {}
        for kr in KRS:
            num = c ** 2 / pi[kr] - sig ** 2 * L
            pred[kr] = num / b ** 2 if num > 0 and b > 0 else np.inf
        bkr = {kr: float((s[f"tau_HAJ_{kr}"] - s.tau).mean().__abs__()) for kr in KRS}     # n-independent relaxation bias of the Hajek estimator (post hoc variant)
        predb = {}
        for kr in KRS:
            num, den = c ** 2 / pi[kr] - sig ** 2 * L, b ** 2 - bkr[kr] ** 2
            predb[kr] = num / den if num > 0 and den > 0 else np.inf
        kr_b = min(predb, key=predb.get)
        kr_p = min(pred, key=pred.get)
        n_pred = pred[kr_p]
        cc = cells[(cells.d_ == d) & (cells.kappa == k)].sort_values("n_")
        lr = np.log(cc.rmse_design_best.values / cc.rmse_L.values)
        n = cc.n_.values.astype(float)
        n_obs, kr_obs = np.nan, None
        for i in range(1, len(n)):
            if lr[i - 1] > 0 >= lr[i] or (lr[i - 1] > 0 and lr[i] <= 0):
                t = lr[i - 1] / (lr[i - 1] - lr[i])
                n_obs = float(np.exp(np.log(n[i - 1]) + t * (np.log(n[i]) - np.log(n[i - 1]))))
                kr_obs = float(str(cc.design_best.values[i]).split("_")[-1]) if "_" in str(cc.design_best.values[i]) else np.nan
                break
        censored = np.isnan(n_obs)
        kr_use = kr_obs if kr_obs in pi else kr_p
        rows.append(dict(d=d, kappa=k, b_L=b, L=L, c=c, pi_best=pi[kr_p], kr_pred=kr_p, n_star_pred=n_pred, nexp_star_pred=n_pred * pi[kr_p] if np.isfinite(n_pred) else np.nan,
                         n_star_obs=n_obs, nexp_star_obs=n_obs * pi[kr_use] if not censored else np.nan, observed_censored=censored,
                         n_star_pred_bias=predb[kr_b], nexp_star_pred_bias=predb[kr_b] * pi[kr_b] if np.isfinite(predb[kr_b]) else np.nan, kr_pred_bias=kr_b, b_kr=bkr[kr_b],
                         n_max_grid=float(n.max()), lr_at_max=float(lr[-1])))
    t = pd.DataFrame(rows)
    t["log_ratio_nexp"] = np.log(t.nexp_star_pred / t.nexp_star_obs)
    t["log_ratio_n"] = np.log(t.n_star_pred / t.n_star_obs)
    t["log_ratio_nexp_bias"] = np.log(t.nexp_star_pred_bias / t.nexp_star_obs)
    t["within2_nexp_bias"] = t.log_ratio_nexp_bias.abs() < np.log(2)
    t["within2_nexp"] = t.log_ratio_nexp.abs() < np.log(2)
    t.to_csv(f"{OUT}/E3c_closed_form.csv", index=False)
    ok = t[~t.observed_censored & np.isfinite(t.log_ratio_nexp)]
    summ = dict(cells=len(t), uncensored=len(ok), within_factor2=float(ok.within2_nexp.mean()) if len(ok) else np.nan,
                median_log_ratio=float(ok.log_ratio_nexp.median()) if len(ok) else np.nan,
                within_factor2_with_relaxation_bias=float(ok.within2_nexp_bias.mean()) if len(ok) else np.nan,
                median_log_ratio_with_relaxation_bias=float(ok.log_ratio_nexp_bias.replace([np.inf, -np.inf], np.nan).median()) if len(ok) else np.nan,
                spread_log_ratio=float(ok.log_ratio_nexp.std()) if len(ok) > 1 else np.nan, c=c,
                censored_pred_before_grid_end=int((t.observed_censored & (t.n_star_pred < t.n_max_grid)).sum()),
                censored_pred_after_grid_end=int((t.observed_censored & ~(t.n_star_pred < t.n_max_grid)).sum()))
    pd.DataFrame([summ]).to_csv(f"{OUT}/E3c_closed_form_summary.csv", index=False)
    return t, summ


if __name__ == "__main__":
    t, s = main()
    pd.set_option("display.width", 250)
    print(t.round(3).to_string()); print(s)
