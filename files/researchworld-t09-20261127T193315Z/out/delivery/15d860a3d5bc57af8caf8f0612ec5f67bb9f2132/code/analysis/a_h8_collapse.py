"""Request (idea-repo#4, item 2): do the E3b / E3c crossovers collapse onto n_exp = n Pr(relaxed exposure) at fixed curvature,
and does the REG-L plateau equal the projection bias?

Model tested (no parameter fitted on the cells it is tested on, except one global constant):
  design-based sd  ~ c / sqrt(n_exp(kr))          (c is one global constant: median of sd_HAJ sqrt(n_exp) over E3c cells with n <= 20000)
  REG-L plateau    = |exact projection bias| = |mean(proj_L - tau)|
  prediction       : the design-based estimator wins iff  min_kr c / sqrt(n_exp(kr)) < plateau   (relaxation bias of HT is ignored,
                     which favours the design-based side)
Outputs: E3_collapse_cells.csv (one row per E3c / E3b cell), E3_collapse_summary.csv."""
import numpy as np
import pandas as pd
from analysis.summarize import load

OUT = "results/tables"


def hajek_c(df):
    """per (d, kappa, n, kr): sd of the Hajek estimator times sqrt(mean exposed count in the smaller arm)."""
    rows = []
    for (d, k, n), s in df.groupby(["d_", "kappa", "n_"]):
        for kr in (0.1, 0.2):
            e = (s[f"tau_HAJ_{kr}"] - s["tau"]).dropna()
            rows.append(dict(d=d, kappa=k, n=n, kr=kr, sd=e.std(), nexp=s[f"nexp_{kr}"].mean(), c=e.std() * np.sqrt(s[f"nexp_{kr}"].mean())))
    return pd.DataFrame(rows)


def main():
    c3 = load("E3c")
    hc = hajek_c(c3)
    ok = hc[hc.n <= 20000]
    c_glob = float(ok.c.median())
    c_q = tuple(ok.c.quantile([0.25, 0.75]))
    krs = [0.1, 0.2, 0.3]
    # --- design-based side: rmse^2 = c^2 / n_exp + b_kr^2 (c global, b_kr = n-independent relaxation bias, mean over n of the cell)
    rows = []
    for (d, k), s in c3.groupby(["d_", "kappa"]):
        for kr in krs:
            bkr = float((s[f"tau_HAJ_{kr}"] - s["tau"]).mean())
            for n, sn in s.groupby("n_"):
                e = (sn[f"tau_HAJ_{kr}"] - sn["tau"]).dropna()
                if len(e) < 20:
                    continue
                ne = float(sn[f"nexp_{kr}"].mean())
                rows.append(dict(d=d, kappa=k, n=n, kr=kr, nexp=ne, rmse=float(np.sqrt((e ** 2).mean())), b_kr=bkr,
                                 rmse_pred=float(np.sqrt(c_glob ** 2 / ne + bkr ** 2))))
    dm = pd.DataFrame(rows)
    dm["log_ratio"] = np.log(dm.rmse / dm.rmse_pred)
    dm.to_csv(f"{OUT}/E3c_design_model.csv", index=False)
    # --- REG-L side: plateau = |exact projection bias|
    cells = pd.read_csv(f"{OUT}/E3c_cells.csv")
    pl = c3.assign(pb=c3.proj_L - c3.tau).groupby(["d_", "kappa", "n_"]).pb.mean().abs().rename("plateau").reset_index()
    cells = cells.merge(pl, on=["d_", "kappa", "n_"])
    cells["bias_minus_plateau"] = cells.bias_L.abs() - cells.plateau
    # --- predicted winner: best two-term design rmse over kr  vs  observed rmse_L
    best = dm.loc[dm.groupby(["d", "kappa", "n"]).rmse_pred.idxmin()][["d", "kappa", "n", "kr", "nexp", "rmse_pred"]]
    cells = cells.merge(best.rename(columns={"d": "d_", "n": "n_", "kr": "kr_pred", "nexp": "nexp_pred", "rmse_pred": "rmse_design_pred"}),
                        on=["d_", "kappa", "n_"])
    cells["pred_design_wins"] = cells.rmse_design_pred < cells.rmse_L
    cells["obs_design_wins"] = cells.design_beats_L
    cells["grid"] = "E3c"
    # --- E3b (n=5000): same prediction, c global, b_kr taken from the E3b cell itself (n fixed there)
    b = load("E3b")
    bc = pd.read_csv(f"{OUT}/E3b_cells.csv")
    pb = b.assign(pb=b.proj_L - b.tau).groupby(["d_", "p_", "kappa", "sigma"]).pb.mean().abs().rename("plateau").reset_index()
    bc = bc.rename(columns={"d": "d_", "p": "p_"}).merge(pb, on=["d_", "p_", "kappa", "sigma"])
    pr = []
    for kr in (0.1, 0.2, 0.3, 0.4):
        ne = bc[f"nexp{kr}"]
        pr.append(np.sqrt(c_glob ** 2 / ne + bc[f"bias_HAJ{kr}"].fillna(9) ** 2))
    bc["rmse_design_pred"] = np.min(pr, axis=0)
    bc["pred_design_wins"] = bc.rmse_design_pred < bc.rmse_L
    bc["obs_design_wins"] = ~bc.reg_beats_design
    bc["grid"] = "E3b"
    bc["bias_minus_plateau"] = bc.bias_L.abs() - bc.plateau
    bc["n_"] = 5000
    keep = ["grid", "d_", "p_", "kappa", "sigma", "n_", "plateau", "bias_minus_plateau", "rmse_L", "rmse_design_pred",
            "pred_design_wins", "obs_design_wins"]
    cells["p_"], cells["sigma"] = 0.5, 1.0
    allc = pd.concat([cells[keep], bc[keep]], ignore_index=True)
    allc.to_csv(f"{OUT}/E3_collapse_cells.csv", index=False)
    rows = []
    for g, s in allc.groupby("grid"):
        tp = int((s.pred_design_wins & s.obs_design_wins).sum()); tn = int((~s.pred_design_wins & ~s.obs_design_wins).sum())
        fp = int((s.pred_design_wins & ~s.obs_design_wins).sum()); fn = int((~s.pred_design_wins & s.obs_design_wins).sum())
        rows.append(dict(grid=g, n_cells=len(s), tp=tp, tn=tn, fp=fp, fn=fn, accuracy=(tp + tn) / len(s),
                         observed_design_wins=int(s.obs_design_wins.sum()), predicted_design_wins=int(s.pred_design_wins.sum()),
                         max_abs_bias_minus_plateau_over_scale=float(s.bias_minus_plateau.abs().max() / 2.0),
                         median_abs_bias_minus_plateau_over_scale=float(s.bias_minus_plateau.abs().median() / 2.0)))
    s = pd.DataFrame(rows)
    s["c_global"], s["c_q25"], s["c_q75"] = c_glob, c_q[0], c_q[1]
    s["design_model_median_abs_log_err"] = float(dm.log_ratio.abs().median())
    s["design_model_p90_abs_log_err"] = float(dm.log_ratio.abs().quantile(0.9))
    s.to_csv(f"{OUT}/E3_collapse_summary.csv", index=False)
    hc.to_csv(f"{OUT}/E3c_hajek_c.csv", index=False)
    # crossover location in n_exp, per (d, kappa)
    br = []
    for (d, k), t in cells.sort_values("n_").groupby(["d_", "kappa"]):
        wins = t[t.obs_design_wins]
        nf = int(wins.n_.min()) if len(wins) else np.nan
        lose = t[~t.obs_design_wins & (t.n_ < (nf if len(wins) else 1e12))]
        pw = t[t.pred_design_wins]
        br.append(dict(d=d, kappa=k, plateau=t.plateau.median(), n_last_reg_wins=int(lose.n_.max()) if len(lose) else np.nan, n_first_design_wins=nf,
                       n_first_pred_design_wins=int(pw.n_.min()) if len(pw) else np.nan,
                       nexp_first_design_win=float(wins.nexp_pred.iloc[0]) if len(wins) else np.nan))
    pd.DataFrame(br).to_csv(f"{OUT}/E3c_crossover_nexp.csv", index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    print(s.round(3).T.to_string()); print(pd.DataFrame(br).round(3).to_string())
    print("c (n<=20000, kr .1/.2) by d:", ok.groupby("d").c.median().round(2).to_dict(), "by kappa:", ok.groupby("kappa").c.median().round(2).to_dict())


if __name__ == "__main__":
    main()
