"""SNIPE claims and the corner-cell crossover, from the per-cell table of snipe_cells.py.
    python analysis/snipe_claims.py SNIPE_CELLS.parquet SNIPE_GRAPH_SS.parquet OUT_PREFIX
writes OUT_PREFIX_unbiased.csv      unbiasedness check: (a), (b) at every p for SNIPE(1) and SNIPE(2), (f) at p != 1/2 for SNIPE(2) (and p = 1/2), measured bias against the
                                    exact value 0 in MC-SE units
        OUT_PREFIX_miss.csv         measured bias against the exact expected bias from the realised degrees (closed-neighbourhood mass for (e)), by mechanism, in MC-SE units
        OUT_PREFIX_ratio.csv        paired RMSE ratio SNIPE / Chin, geometric mean of the cell ratios, two-stage bootstrap (cells, then graph draws)
        OUT_PREFIX_sd.csv           SD of SNIPE over the SD of Chin by mechanism and target degree
        OUT_PREFIX_wins.csv         where SNIPE has the lower RMSE: mechanism x degree dispersion x p = 1/2 x d
        OUT_PREFIX_wins_vs_comparators.csv   in those cells, whether the Chin regression and SNIPE beat DM and the Hajek estimators (by mechanism x d)
        OUT_PREFIX_identity.csv     paired SNIPE(1) - Chin bias on (c), (d), (g), (h) (near-regular ER / SBM / WS): MC-SE units and share of tau
        OUT_PREFIX_crossover.csv    corner-cell crossover rule against the measured winner, the majority class and N1, N0 >= 20, by set and noise multiple
        OUT_PREFIX_crossover_cells.csv  the cells of the rule (N1, N0, sigma_c, predicted variance and MSE, measured RMSE, estimable)
        OUT_PREFIX_crossover_nonestimable.csv  cells where Hajek q = 1 is not estimable (a corner cell empty in more than 5% of the draws), counted separately
Population of every table but the identity, ratio and miss ones: Bernoulli designs, s > 0, no edge noise, noise multiple 0.5 (the run's noise level)
unless the table says otherwise. Hajek q = 1 is estimable in a cell when it is defined in >= 95% of the draws."""
import sys

import numpy as np
import pandas as pd

B = 2000
REG = ("ER", "SBM", "WS")                       # near-regular families
MS = 0.5


def gm(x):
    return float(np.exp(np.mean(np.log(x))))


def base_set(c, sigma=MS):
    return c[(c.design == "bern") & (c.edge_noise_q == 0) & (c.s > 0) & (c.sigma == sigma)]


def unbiased(c):
    b = base_set(c)
    rows = []
    for est, mechs in (("snipe1", ("a", "b")), ("snipe2", ("a", "b")), ("snipe2", ("f",)), ("snipe1", ("f",))):
        for mech in mechs:
            k = b[b.mechanism == mech]
            for lab, kk in (("all p", k), ("p != 0.5", k[k.p != 0.5]), ("p = 0.5", k[k.p == 0.5])):
                if len(kk) == 0:
                    continue
                z = kk[f"{est}_bias"] / kk[f"{est}_bias_mcse"]
                rows.append(dict(estimator=est, mechanism=mech, p_set=lab, set="all", n_cells=len(kk), mean_bias=kk[f"{est}_bias"].mean(), max_abs_bias=kk[f"{est}_bias"].abs().max(),
                                 median_abs_z=z.abs().median(), max_abs_z=z.abs().max(), share_beyond_2_se=(z.abs() > 2).mean(), share_beyond_3_se=(z.abs() > 3).mean(),
                                 exact_value=0.0, claimed=est == "snipe2" or mech != "f"))
                for sname, ks in kk.groupby("set"):
                    zz = ks[f"{est}_bias"] / ks[f"{est}_bias_mcse"]
                    rows.append(dict(estimator=est, mechanism=mech, p_set=lab, set=sname, n_cells=len(ks), mean_bias=ks[f"{est}_bias"].mean(), max_abs_bias=ks[f"{est}_bias"].abs().max(),
                                     median_abs_z=zz.abs().median(), max_abs_z=zz.abs().max(), share_beyond_2_se=(zz.abs() > 2).mean(), share_beyond_3_se=(zz.abs() > 3).mean(),
                                     exact_value=0.0, claimed=est == "snipe2" or mech != "f"))
    return pd.DataFrame(rows)


def miss(c):
    b = c[(c.design == "bern") & (c.s > 0) & (c.sigma == MS)]
    rows = []
    for est in ("snipe1", "snipe2"):
        k = b[np.isfinite(b[f"{est}_exact_bias"])]
        z = (k[f"{est}_bias"] - k[f"{est}_exact_bias"]) / k[f"{est}_bias_mcse"]
        k = k.assign(z=z, gap=k[f"{est}_bias"] - k[f"{est}_exact_bias"])
        for lab, kk in [("all", k)] + [(m, g) for m, g in k.groupby("mechanism")]:
            rows.append(dict(estimator=est, mechanism=lab, n_cells=len(kk), median_abs_gap=kk.gap.abs().median(), max_abs_gap=kk.gap.abs().max(), median_abs_z=kk.z.abs().median(),
                             share_beyond_2_se=(kk.z.abs() > 2).mean(), share_beyond_3_se=(kk.z.abs() > 3).mean(), max_abs_z=kk.z.abs().max(),
                             median_abs_exact_bias=kk[f"{est}_exact_bias"].abs().median(), n_edge_noise=int((kk.edge_noise_q > 0).sum())))
    return pd.DataFrame(rows)


def ratio(c, ss, rng):
    b = c[(c.edge_noise_q == 0) & (c.s > 0) & (c.sigma == MS)]            # Bernoulli and cluster designs (clustered SNIPE(1) is SNIPE(1) here; SNIPE(2) is undefined under clusters)
    # per-graph sums, joined on (run, mechanism, s)
    sub = ss.merge(b[["run_id", "mechanism", "s", "graph", "set", "design", "p", "d_target"]].drop_duplicates(), on=["run_id", "mechanism", "s"])
    cells = {}
    for (r, m, s), k in sub.groupby(["run_id", "mechanism", "s"]):
        k = k.sort_values("g")
        cells[(r, m, s)] = (dict(mechanism=m, graph=k.graph.iloc[0], set=k["set"].iloc[0], design=k.design.iloc[0]),
                            k[["e2_snipe1", "e2_snipe2", "e2_chin"]].values, k.n.values)
    rows = []

    def summarise(sel, lab):
        for est, col in (("snipe1", 0), ("snipe2", 1)):
            cl = [v for v in sel if np.isfinite(v[1][:, col]).all()]
            if len(cl) < 2:
                continue
            pt = [0.5 * np.log(v[1][:, col].sum() / v[1][:, 2].sum()) for v in cl]
            bs = []
            for _ in range(B):
                ci = rng.integers(0, len(cl), len(cl))
                t = []
                for i in ci:
                    gi = rng.integers(0, len(cl[i][1]), len(cl[i][1]))
                    t.append(0.5 * np.log(cl[i][1][gi, col].sum() / cl[i][1][gi, 2].sum()))
                bs.append(np.mean(t))
            lo, hi = np.exp(np.percentile(bs, [2.5, 97.5]))
            rows.append(dict(group=lab[0], level=lab[1], estimator=est, n_cells=len(cl), geo_mean_ratio_to_chin=float(np.exp(np.mean(pt))), ratio_ci_lo=float(lo), ratio_ci_hi=float(hi),
                             median_cell_ratio=float(np.exp(np.median(pt))), share_cells_below_1=float((np.array(pt) < 0).mean())))

    allc = list(cells.values())
    for dsg in ("bern", "cluster"):
        d_ = [v for v in allc if v[0]["design"] == dsg]
        for sname in ("original", "confirmatory", "fine", "all"):
            sel = [v for v in d_ if sname == "all" or v[0]["set"] == sname]
            if not sel:
                continue
            summarise(sel, (f"design={dsg}, set={sname}", "all mechanisms"))
            if dsg == "bern" and sname in ("original", "confirmatory"):
                for m in sorted({v[0]["mechanism"] for v in sel}):
                    summarise([v for v in sel if v[0]["mechanism"] == m], (f"design={dsg}, set={sname}", f"mechanism {m}"))
                for g in sorted({v[0]["graph"] for v in sel}):
                    summarise([v for v in sel if v[0]["graph"] == g], (f"design={dsg}, set={sname}", f"graph {g}"))
    return pd.DataFrame(rows)


def sd_table(c):
    b = base_set(c)
    b = b[b.design == "bern"].assign(r1=lambda x: x.snipe1_sd / x.chin_sd, r2=lambda x: x.snipe2_sd / x.chin_sd)
    t = b.groupby(["mechanism", "d_target"]).agg(n_cells=("r1", "size"), median_sd_ratio_snipe1=("r1", "median"), median_sd_ratio_snipe2=("r2", "median"),
                                                 min_sd_ratio_snipe1=("r1", "min"), max_sd_ratio_snipe1=("r1", "max")).reset_index()
    t2 = b.groupby(["d_target"]).agg(n_cells=("r1", "size"), median_sd_ratio_snipe1=("r1", "median"), median_sd_ratio_snipe2=("r2", "median"),
                                     min_sd_ratio_snipe1=("r1", "min"), max_sd_ratio_snipe1=("r1", "max")).reset_index().assign(mechanism="all")
    return pd.concat([t2, t]).reset_index(drop=True)


def wins(c):
    b = base_set(c)
    b = b[b.design == "bern"].copy()
    b["degree_dispersion"] = np.where(b.graph.isin(REG), "near-regular (ER, SBM, WS)", "dispersed (BA, DC-SBM, HK, LN, real)")
    b["p_half"] = np.where(b.p == 0.5, "p = 0.5", "p != 0.5")
    rows = []
    for est in ("snipe1", "snipe2"):
        b["w"] = b[f"{est}_rmse"] < b.chin_rmse
        b["lr"] = np.log(b[f"{est}_rmse"] / b.chin_rmse)
        for by in (["mechanism", "degree_dispersion"], ["mechanism", "p_half", "d_target"], ["mechanism", "degree_dispersion", "d_target"]):
            t = b.groupby(by).agg(n_cells=("w", "size"), share_snipe_lower_rmse=("w", "mean"), median_ratio=("lr", lambda x: float(np.exp(np.median(x))))).reset_index()
            t.insert(0, "estimator", est)
            t.insert(1, "by", " x ".join(by))
            rows.append(t.astype({k: str for k in by}))
    return pd.concat(rows, ignore_index=True)


def wins_vs_comparators(c):
    """In the cells where SNIPE(1) or SNIPE(2) has a lower RMSE than the Chin regression: how often the regression and SNIPE beat DM, Hajek q = 0.75 and
    Hajek q = 1 (an undefined estimator has RMSE infinity, so it is beaten); by mechanism x d_target and over all d."""
    b = base_set(c)
    b = b[b.design == "bern"].copy()
    rows = []
    for est in ("snipe1", "snipe2"):
        w = b[b[f"{est}_rmse"] < b.chin_rmse].copy()
        cmp_ = {k: w[f"{k}_rmse"].where(w[f"{k}_defined"].astype(bool), np.inf) for k in ("dm", "hajek75", "hajek100")}
        best = pd.concat(cmp_, axis=1).min(axis=1)
        w = w.assign(chin_beats_dm=w.chin_rmse < cmp_["dm"], chin_beats_h75=w.chin_rmse < cmp_["hajek75"], chin_beats_h100=w.chin_rmse < cmp_["hajek100"],
                     chin_beats_all=w.chin_rmse < best, snipe_beats_dm=w[f"{est}_rmse"] < cmp_["dm"], snipe_beats_all=w[f"{est}_rmse"] < best)
        tot = b.groupby(["mechanism", "d_target"]).size().rename("n_cells_all")
        for by in (["mechanism", "d_target"], ["mechanism"]):
            t = w.groupby(by).agg(n_cells_snipe_lower=("chin_beats_dm", "size"), chin_beats_dm=("chin_beats_dm", "sum"), chin_beats_hajek75=("chin_beats_h75", "sum"),
                                  chin_beats_hajek100=("chin_beats_h100", "sum"), chin_beats_all_three=("chin_beats_all", "sum"), snipe_beats_dm=("snipe_beats_dm", "sum"),
                                  snipe_beats_all_three=("snipe_beats_all", "sum")).reset_index()
            t["n_cells_all"] = [int(b[(b.mechanism == r.mechanism) & ((b.d_target == r.d_target) if "d_target" in by else True)].shape[0]) for r in t.itertuples()]
            t.insert(0, "estimator", est)
            rows.append(t)
    return pd.concat(rows, ignore_index=True)


def identity(c):
    b = base_set(c)
    b = b[(b.design == "bern") & b.mechanism.isin(list("cdgh"))].copy()
    b["near_regular"] = b.graph.isin(REG)
    b["z"] = b.snipe1_minus_chin_bias / b.snipe1_minus_chin_bias_mcse
    b["ok3"] = b.z.abs() <= 3
    b["ok002"] = b.snipe1_minus_chin_bias.abs() <= 0.02
    b["ok_both"] = b.ok3 & b.ok002
    rows = []
    for lab, k in [("near-regular (ER, SBM, WS)", b[b.near_regular]), ("dispersed (BA, DC-SBM, HK, LN, real)", b[~b.near_regular])]:
        for by in (None, "mechanism", "d_target", "set"):
            for lev, kk in ([("all", k)] if by is None else list(k.groupby(by))):
                rows.append(dict(graph_class=lab, by=by or "all", level=str(lev), n_cells=len(kk), median_diff=kk.snipe1_minus_chin_bias.median(), median_abs_diff=kk.snipe1_minus_chin_bias.abs().median(),
                                 max_abs_diff=kk.snipe1_minus_chin_bias.abs().max(), median_abs_z=kk.z.abs().median(), share_within_3_se=kk.ok3.mean(),
                                 share_within_0_02=kk.ok002.mean(), share_both=kk.ok_both.mean(),
                                 median_rel_diff=float((kk.snipe1_minus_chin_bias / kk.chin_bias).median())))
    return pd.DataFrame(rows)


def group_boot(cells, ref_cols, rng):
    """cells with columns grp, agree, ref agreements; resample groups; return the difference of the pooled agreement to each reference"""
    grp = {g: k for g, k in cells.groupby("grp")}
    keys = list(grp)
    out = {r: [] for r in ref_cols}
    for _ in range(B):
        sel = pd.concat([grp[keys[i]] for i in rng.integers(0, len(keys), len(keys))])
        a = sel.agree.mean()
        for r in ref_cols:
            if r == "majority":
                pm = sel.meas.mean()
                out[r].append(a - max(pm, 1 - pm))
            else:
                out[r].append(a - sel[r].mean())
    return {r: np.percentile(v, [2.5, 97.5]) for r, v in out.items()}


def crossover(c, rng):
    rows, cellrows, nonest = [], [], []
    for sigma in (0.5, 0.25, 1.0):
        b = base_set(c, sigma)
        b = b[b.set.isin(["original", "confirmatory"])].copy()
        b["estimable"] = (b.hajek100_defined >= 0.95) & np.isfinite(b.hajek100_pred_var)
        b["pred"] = b.hajek100_pred_var < b.chin_pred_mse
        b["pred_sd"] = b.hajek100_pred_var < b.chin_sd ** 2 + b.chin_bias ** 2        # descriptive variant: Chin MSE from its measured SD
        b["pred_kish"] = b.hajek100_pred_var_kish < b.chin_pred_mse       # descriptive variant: N1, N0 replaced by the realised weights' effective sizes
        b["meas"] = b.hajek100_rmse < b.chin_rmse
        b["rule20"] = (b.N1 >= 20) & (b.N0 >= 20)
        b["grp"] = b.mechanism + "|" + b.graph
        b["var_ratio_meas_over_pred"] = (b.hajek100_sd ** 2) / b.hajek100_pred_var
        for sname in ("confirmatory", "original"):
            k = b[b.set == sname]
            e = k[k.estimable].copy()
            if sigma == 0.5:
                cellrows.append(k[["set", "run_id", "mechanism", "s", "graph", "d_target", "p", "N1", "N0", "corner_t_obs", "corner_c_obs", "share_corner_empty", "hajek100_defined",
                                   "estimable", "sigma_c2", "hajek100_pred_var", "hajek100_pred_var_kish", "chin_bias", "chin_noise_var", "chin_pred_mse", "hajek100_rmse", "chin_rmse", "hajek100_sd",
                                   "var_ratio_meas_over_pred", "pred", "pred_kish", "meas", "rule20"]])
                ne = k[~k.estimable]
                if len(ne):
                    t = ne.groupby(["graph", "d_target", "p"]).size().rename("n_cells_not_estimable").reset_index()
                    t.insert(0, "set", sname)
                    t["of_cells"] = [int(((k.graph == r.graph) & (k.d_target == r.d_target) & (k.p == r.p)).sum()) for r in t.itertuples()]
                    t["measured_winner_hajek_where_defined_share"] = [float(ne[(ne.graph == r.graph) & (ne.d_target == r.d_target) & (ne.p == r.p)].meas.mean()) for r in t.itertuples()]
                    nonest.append(t)
            if len(e) == 0:
                continue
            e["agree"] = e.pred == e.meas
            e["majority"] = float(max(e.meas.mean(), 1 - e.meas.mean()))
            e["rule20_agree"] = e.rule20 == e.meas
            e["agree_sd"] = e.pred_sd == e.meas
            e["agree_kish"] = e.pred_kish == e.meas
            e["pred_t"] = e.pred.astype(float)
            ref = e.assign(rule20=e.rule20_agree.astype(float), majority=0.0)
            ci = group_boot(ref.assign(meas=e.meas.astype(float), agree=e.agree.astype(float)), ["majority", "rule20"], rng)
            ag, mj, r20 = e.agree.mean(), max(e.meas.mean(), 1 - e.meas.mean()), e.rule20_agree.mean()
            rows.append(dict(set=sname, sigma=sigma, n_cells_total=len(k), n_estimable=len(e), n_not_estimable=len(k) - len(e), n_groups=e.grp.nunique(),
                             share_hajek_wins_measured=e.meas.mean(), share_hajek_wins_predicted=e.pred.mean(),
                             agreement=ag, agreement_majority_class=mj, agreement_rule_N_ge_20=r20,
                             diff_vs_majority=ag - mj, diff_vs_majority_ci_lo=ci["majority"][0], diff_vs_majority_ci_hi=ci["majority"][1],
                             diff_vs_rule20=ag - r20, diff_vs_rule20_ci_lo=ci["rule20"][0], diff_vs_rule20_ci_hi=ci["rule20"][1],
                             pass_bar=bool(ag >= 0.8 and ag - mj >= 0.05 and ag - r20 >= 0.05 and ci["majority"][0] > 0 and ci["rule20"][0] > 0),
                             agreement_variant_chin_sd=e.agree_sd.mean(), agreement_variant_kish=e.agree_kish.mean(),
                             median_var_ratio_meas_over_pred_kish=float((e.hajek100_sd ** 2 / e.hajek100_pred_var_kish).median()), median_var_ratio_meas_over_pred=float(e.var_ratio_meas_over_pred.median()),
                             p10_var_ratio=float(e.var_ratio_meas_over_pred.quantile(0.1)), p90_var_ratio=float(e.var_ratio_meas_over_pred.quantile(0.9)),
                             pred_hajek_true_pos=int((e.pred & e.meas).sum()), pred_hajek_false_pos=int((e.pred & ~e.meas).sum()),
                             pred_chin_true_neg=int((~e.pred & ~e.meas).sum()), pred_chin_false_neg=int((~e.pred & e.meas).sum())))
    ne = pd.concat(nonest) if nonest else pd.DataFrame()
    return pd.DataFrame(rows), pd.concat(cellrows), ne


def main(cells_path, ss_path, prefix):
    c = pd.read_parquet(cells_path)
    ss = pd.read_parquet(ss_path)
    rng = np.random.default_rng(20261212)
    unbiased(c).to_csv(prefix + "_unbiased.csv", index=False)
    miss(c).to_csv(prefix + "_miss.csv", index=False)
    ratio(c, ss, rng).to_csv(prefix + "_ratio.csv", index=False)
    sd_table(c).to_csv(prefix + "_sd.csv", index=False)
    wins(c).to_csv(prefix + "_wins.csv", index=False)
    wins_vs_comparators(c).to_csv(prefix + "_wins_vs_comparators.csv", index=False)
    identity(c).to_csv(prefix + "_identity.csv", index=False)
    cr, cc, ne = crossover(c, rng)
    cr.to_csv(prefix + "_crossover.csv", index=False)
    cc.to_csv(prefix + "_crossover_cells.csv", index=False)
    ne.to_csv(prefix + "_crossover_nonestimable.csv", index=False)


if __name__ == "__main__":
    main(*sys.argv[1:4])
