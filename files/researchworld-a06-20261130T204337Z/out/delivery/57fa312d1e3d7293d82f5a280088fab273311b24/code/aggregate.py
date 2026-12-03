"""Build the delivered result files (results/*.csv, setup.json) from the raw replay outputs in results/raw/.
usage: aggregate.py [RAW_DIR] [OUT_DIR] [GRID]      (default results/raw -> results, GRID 72; GRID is the number of configurations of the grid, a last column `grid`)
Raw inputs (all optional; a file is built when its inputs exist):
  {dev,confirm}[_sI]_{gap,methods,reserve}.csv {dev,confirm}[_sI]_decisions.parquet (sI = shard i)
  synth_gap.csv calib_*.csv leakage_*.npz (+ setup_raw.json)
"""
import sys, os, glob, json, numpy as np, pandas as pd

RAW = sys.argv[1] if len(sys.argv) > 1 else "/hutian/repo/results/raw"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/hutian/repo/results"
GRID = int(sys.argv[3]) if len(sys.argv) > 3 else 72
Z = 1.959964
BAND = (0.93, 0.97)           # coverage band 95 +- 2 pt
FLOOR = 0.90                  # no cell may be clearly below this
SHARE = 0.80                  # share of cells that must be in / above the band
MARGIN = 0.05                 # equivalence margin on naive - corrected rates (C3)
DELTAS = [0.0, 0.01, 0.02]    # delta of the claim rules (0, 1, 2 points)
RULES = [(k, dl) for k in ("est", "lb") for dl in DELTAS]    # claim rules: reported difference > delta (est) | its lower bound > delta (lb)
BINS = [-1, -0.03, -0.02, -0.01, 0.0, 0.01, 0.02, 0.03, 1]


def rule_name(kind, delta):
    return f"{'est' if kind == 'est' else 'lb'}>{int(round(delta * 100))}pt"


def wilson(k, n):
    n = np.asarray(n, float); p = np.asarray(k, float) / np.maximum(n, 1)
    d = 1 + Z * Z / n; c = (p + Z * Z / (2 * n)) / d
    h = Z * np.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return np.clip(c - h, 0, 1), np.clip(c + h, 0, 1)


def rd(name):
    p = f"{RAW}/{name}"
    return pd.read_csv(p) if os.path.exists(p) else None


def both(pattern):
    # one file per split, or one per shard of a split (dev_s3_methods.csv ...): every file matching {split}_*{pattern}
    fs = sorted(f for s in ("dev", "confirm") for f in glob.glob(f"{RAW}/{s}_*{pattern}"))
    if not fs:
        return None
    rd_ = pd.read_parquet if pattern.endswith("parquet") else pd.read_csv
    return pd.concat([rd_(f) for f in fs], ignore_index=True)


def write(df, name, grid=True):
    if grid and "grid" not in df:
        df = df.assign(grid=GRID)       # the grid the rows come from (60 base configurations, 72 with the widening block)
    df.to_csv(f"{OUT}/{name}", index=False)
    print(name, df.shape, flush=True)


# ------------------------------------------------------------------------------------------------ gap.csv, gap_pred.csv
def gap_files():
    g = both("gap.csv")
    if g is None:
        return
    g["exhaustive_over_pool"] = (g["search"] == "random").astype(int)
    keep = ["split", "synthetic", "search", "regime", "pool", "n", "K", "exhaustive_over_pool", "full_grid", "G_mean", "G_lo", "G_hi", "Ghat_mean", "Ghat_se", "theta_mean",
            "theta_se", "sigma_theta", "Keff", "Keff_pr", "G_pred", "G_pred_pr", "G_triv", "G_triv_shr", "n_rep", "truth_se", "source"]
    write(g[keep + ["cfg_idx"]], "gap.csv")
    s = pd.read_csv(f"{RAW}/synth_gap.csv") if os.path.exists(f"{RAW}/synth_gap.csv") else None
    real = []
    for variant, pc, kc in (("null_bootstrap", "G_pred", "Keff"), ("participation_ratio", "G_pred_pr", "Keff_pr")):
        r = g.rename(columns={"G_mean": "G_meas"})[["split", "synthetic", "search", "regime", "pool", "n", "K", "G_meas", "G_lo", "G_hi",
                                                    "sigma_theta", "n_rep", "G_triv", "G_triv_shr"]].copy()
        r["G_pred"] = g[pc]; r["Keff"] = g[kc]; r["Keff_variant"] = variant; r["source"] = "real"
        real.append(r)
        if s is not None:
            t = s.rename(columns={"G_meas": "G_meas"})[["split", "synthetic", "search", "pool", "n", "K", "G_meas", "G_lo", "G_hi",
                                                        "sigma_theta", "n_rep", "w"]].copy()
            t["regime"] = "synthetic"; t["G_pred"] = s[pc]; t["Keff"] = s[kc]; t["Keff_variant"] = variant; t["source"] = "synthetic"
            real.append(t)
    gp = pd.concat(real, ignore_index=True)
    gp["grid"] = np.where(gp["source"] == "real", GRID, np.nan)     # synthetic rows belong to no real grid
    write(gp, "gap_pred.csv")


# ------------------------------------------------------------------------------------------------ methods.csv
def verdicts(cells, col="cover_ntv"):
    """Acceptance rule (frozen in story-repo#4, amended in experiment-repo#5): reliable if coverage >= 0.93 in >= 80% of cells and
    no cell clearly below 0.90; not reliable if >= 20% of cells are clearly below 0.93 (upper MC limit) or any is clearly below
    0.90; otherwise undecided (also with fewer than 3 cells).  `col` is the coverage column: cover_ntv (adjusted for truth
    noise) or cover (raw)."""
    c, hi = cells[col].values, cells[col + "_hi"].values
    n = len(c)
    share_ok = float((c >= BAND[0]).mean())
    share_below = float((hi < BAND[0]).mean())
    if n < 3:
        v = "undecided"
    elif share_ok >= SHARE and (hi >= FLOOR).all() and c.min() >= FLOOR:
        v = "reliable"
    elif share_below >= 1 - SHARE or (hi < FLOOR).any():
        v = "not reliable"
    else:
        v = "undecided"
    return v, share_below, share_ok


def disjoint_pools(cfg_sets, tries=300, seed=0):
    """Number of pairwise disjoint configuration sets among the distinct pools (lower bound: best of `tries` greedy passes in
    random order; exact when it reaches floor(grid / smallest pool))."""
    sets = sorted({frozenset(int(x) for x in c.split()) for c in cfg_sets}, key=sorted)
    rng = np.random.default_rng(seed)
    best = 0
    for _ in range(tries):
        used, k = set(), 0
        for i in rng.permutation(len(sets)):
            if not (sets[i] & used):
                used |= sets[i]; k += 1
        best = max(best, k)
    return len(sets), best


MIN_DISJOINT = 3


def final_verdict(v_adj, v_raw, n_disjoint):
    """Side-by-side rule (experiment-repo#5): the adjusted and the raw verdict must agree, else undecided; 'reliable' needs
    >= 3 disjoint pools, with fewer it reads 'consistent with reliable'."""
    if v_adj != v_raw:
        return "undecided"
    if v_adj == "reliable" and n_disjoint < MIN_DISJOINT:
        return "consistent with reliable"
    return v_adj


def method_row(split, meth, search, regime, d, extra):
    R = d["R"].sum()
    out = dict(split=split, synthetic=0, method=meth, search=search, regime=regime, **extra, n_search=int(d["n_search"].iloc[0]),
               m_reserve=int(d["m_reserve"].iloc[0]), n_cells=len(d), n_pools=d["pool"].nunique(), n_rep=int(R),
               sigma_theta=d["sigma_theta"].mean(), K_min=int(d["K"].min()), K_max=int(d["K"].max()),
               exhaustive_over_pool=int(search == "random"), share_full_grid=float(d["full_grid"].mean()))
    out["n_distinct_pools"], out["n_disjoint_pools"] = disjoint_pools(d["cfg_idx"].unique())
    for q in ("cover", "cover_ntv", "lbcover", "lbcover_ntv"):
        k = (d[q] * d["R"]).sum()
        out[q] = k / R; out[q + "_lo"], out[q + "_hi"] = wilson(k, R)
        out["mc_halfwidth_" + q] = float((out[q + "_hi"] - out[q + "_lo"]) / 2)
    out["bias"] = d["bias"].mean(); out["bias_se"] = float(np.sqrt((d["bias_se"] ** 2).sum()) / len(d))
    out["bias_lo"], out["bias_hi"] = out["bias"] - Z * out["bias_se"], out["bias"] + Z * out["bias_se"]
    out["rmse"] = float(np.sqrt((d["rmse"] ** 2).mean())); out["rmse_ntv"] = float(np.sqrt((d["rmse_ntv"] ** 2).mean()))
    out["width"] = d["width"].mean(); out["width_se"] = float(np.sqrt((d["width_se"] ** 2).sum()) / len(d))
    out["cover_notruthvar"] = out["cover_ntv"]
    out["worst_cell_cover"] = float(d["cover_ntv"].min())
    out["worst_cell_cover_raw"] = float(d["cover"].min())
    out["share_cells_below_band"] = float((d["cover_ntv_hi"] < BAND[0]).mean())
    out["share_cells_below_band_raw"] = float((d["cover_hi"] < BAND[0]).mean())
    out["share_cells_in_or_above_band"] = float((d["cover_ntv"] >= BAND[0]).mean())
    out["share_cells_above_band"] = float((d["cover_ntv_lo"] > BAND[1]).mean())
    out["pool_sd_cover"] = float(d.groupby("pool")["cover_ntv"].mean().std(ddof=1)) if d["pool"].nunique() > 1 else np.nan
    out["verdict_adjusted"] = verdicts(d, "cover_ntv")[0]
    out["verdict_raw"] = verdicts(d, "cover")[0]
    out["verdict"] = final_verdict(out["verdict_adjusted"], out["verdict_raw"], out["n_disjoint_pools"])
    return out


def methods_file():
    m = both("methods.csv")
    if m is None:
        return
    rows = [method_row(split, meth, search, regime, d, dict(N=N))
            for (split, meth, search, regime, N), d in m.groupby(["split", "method", "search", "regime", "N"])]
    write(pd.DataFrame(rows), "methods.csv")
    # the same rule within one pool size K (the operating point K = 20 allows only two disjoint pools of the 40 configurations)
    rows = []
    for (split, meth, search, regime, N, K), d in m.groupby(["split", "method", "search", "regime", "N", "K"]):
        r = method_row(split, meth, search, regime, d, dict(N=N, K=int(K)))
        r["full_grid"] = int(d["full_grid"].iloc[0])
        rows.append(r)
    write(pd.DataFrame(rows), "methods_byK.csv")
    m.to_csv(f"{OUT}/methods_cells.csv", index=False)


# ------------------------------------------------------------------------------------------------ reserve.csv
def reserve_file():
    r = both("reserve.csv")
    if r is None:
        return
    rows = []
    for (split, meth, search, regime, N, m_res), d in r.groupby(["split", "method", "search", "regime", "N", "m_reserve"]):
        R = d["R"].sum()
        out = dict(split=split, synthetic=0, method=meth, search=search, regime=regime, N=N, m=m_res, n=int(d["n_search"].iloc[0]),
                   frac=float(d["frac"].iloc[0]), n_cells=len(d), n_pools=d["pool"].nunique(), n_rep=int(R),
                   exhaustive_over_pool=int(search == "random"), share_full_grid=float(d["full_grid"].mean()))
        out["n_distinct_pools"], out["n_disjoint_pools"] = disjoint_pools(d["cfg_idx"].unique())
        for q in ("cover", "cover_ntv"):
            k = (d[q] * d["R"]).sum(); out[q] = k / R; out[q + "_lo"], out[q + "_hi"] = wilson(k, R)
        out["width"] = d["width"].mean(); out["width_lo"] = out["width"] - Z * np.sqrt((d["width_se"] ** 2).sum()) / len(d)
        out["width_hi"] = out["width"] + Z * np.sqrt((d["width_se"] ** 2).sum()) / len(d)
        out["rmse"] = float(np.sqrt((d["rmse"] ** 2).mean())); out["rmse_ntv"] = float(np.sqrt((d["rmse_ntv"] ** 2).mean()))
        out["bias"] = d["bias"].mean(); out["bias_se"] = float(np.sqrt((d["bias_se"] ** 2).sum()) / len(d))
        out["theta_chat_loss"] = d["theta_chat_loss"].mean()
        se = np.sqrt(((d["theta_chat_loss_hi"] - d["theta_chat_loss_lo"]) / (2 * Z)) ** 2).pow(2).sum() ** 0.5 / len(d)
        out["theta_chat_loss_lo"], out["theta_chat_loss_hi"] = out["theta_chat_loss"] - Z * se, out["theta_chat_loss"] + Z * se
        rows.append(out)
    write(pd.DataFrame(rows), "reserve.csv")


# ------------------------------------------------------------------------------------------------ decisions.csv, oc.csv
REPORTS = {"naive": ("dhat_naive", "lb_naive", "d_true"), "R3": ("dhat_R3", "lb_R3", "d_true"), "CF": ("dhat_CF", "lb_CF", "d_true"),
           "split": ("dhat_split", "lb_split", "d_true_split")}


def pair_type(r):
    if r["pair"] == 1:
        return "tuned_vs_best" if r["ref_rank"] == 1 else "tuned_vs_ref"
    return {2: "K_budget", 3: "search_alg", 4: "null_halves"}[r["pair"]]


def decisions_files():
    d = both("decisions.parquet")
    if d is None:
        return
    d = d.copy()
    d["ptype"] = [("tuned_vs_best" if (p == 1 and rr == 1) else "tuned_vs_ref") if p == 1 else {2: "K_budget", 3: "search_alg", 4: "null_halves"}[p]
                  for p, rr in zip(d["pair"], d["ref_rank"].fillna(0))]
    d["Kratio"] = (d["K_A"] / d["K_B"]).round(2)
    d["positive_control"] = (d["ptype"] == "tuned_vs_best").astype(int)
    rows, oc = [], []
    for rep, (dh, lb, dt) in REPORTS.items():
        for kind, delta in RULES:
            claim = (d[lb] > delta) if kind == "lb" else (d[dh] > delta)
            d[f"claim_{rep}_{kind}{delta}"] = claim; d[f"fc_{rep}_{kind}{delta}"] = claim & (d[dt] <= 0)
            d[f"fcs_{rep}_{kind}{delta}"] = claim & (d[dt] < delta)       # stricter reading: false if the true difference is below delta
        d[f"mis_{rep}"] = (np.sign(d[dh]) != np.sign(d[dt])) & (d[dt].abs() > 0.01)
    keys = ["split", "synthetic", "ptype", "positive_control", "Kratio", "N"]
    for kv, g in d.groupby(keys):
        n = len(g)
        for rep, (dh, lb, dt) in REPORTS.items():
            for kind, delta in RULES:
                rk = f"{kind}{delta}"
                row = dict(zip(keys, kv)); row.update(report=rep, claim_rule=rule_name(kind, delta), rule_kind=kind, delta=delta, n_rep=n,
                                                      n_cells=g["pool"].nunique())
                fcr = g[f"fc_{rep}_{rk}"]; cl = g[f"claim_{rep}_{rk}"]
                row["claim_rate"] = cl.mean(); row["claim_lo"], row["claim_hi"] = wilson(cl.sum(), n)
                row["false_claim"] = fcr.mean(); row["lo"], row["hi"] = wilson(fcr.sum(), n)
                fs = g[f"fcs_{rep}_{rk}"]
                row["false_claim_strict"] = fs.mean(); row["strict_lo"], row["strict_hi"] = wilson(fs.sum(), n)
                row["n_distinct_pools"], row["n_disjoint_pools"] = disjoint_pools(g["cfg_idx"].unique())
                # paired difference naive - report in the false-claim rate (equivalence, +-5 pt)
                if rep != "naive":
                    x = g[f"fc_naive_{rk}"].astype(float) - fcr.astype(float)
                    se = x.std(ddof=1) / np.sqrt(n) if n > 1 else np.nan
                    row["fc_diff_naive_minus_report"] = x.mean(); row["fc_diff_lo"] = x.mean() - Z * se; row["fc_diff_hi"] = x.mean() + Z * se
                    row["fc_equivalent_5pt"] = bool(row["fc_diff_lo"] > -MARGIN and row["fc_diff_hi"] < MARGIN)
                mr = g[f"mis_{rep}"]
                sel = g[dt].abs() > 0.01
                row["misrank"] = float(mr[sel].mean()) if sel.any() else np.nan
                row["n_misrank_base"] = int(sel.sum())
                if sel.any():
                    row["misrank_lo"], row["misrank_hi"] = wilson(mr[sel].sum(), sel.sum())
                for j in (1, 2, 3):
                    s2 = g[dt] >= j / 100
                    row[f"power{j}"] = float(cl[s2].mean()) if s2.any() else np.nan
                rows.append(row)
    write(pd.DataFrame(rows), "decisions.csv")
    # operating-characteristic curves: claim rate by bin of the true difference
    okeys = ["split", "synthetic", "ptype", "positive_control"]
    for kv, g in d.groupby(okeys):
        for rep, (dh, lb, dt) in REPORTS.items():
            b = pd.cut(g[dt], BINS)
            for kind, delta in RULES:
                cl = g[f"claim_{rep}_{kind}{delta}"]
                for iv, gg in cl.groupby(b, observed=True):
                    n = len(gg)
                    if n < 20:
                        continue
                    lo, hi = wilson(gg.sum(), n)
                    row = dict(zip(okeys, kv)); row.update(report=rep, claim_rule=rule_name(kind, delta), rule_kind=kind, delta=delta, true_delta_bin=str(iv),
                                                           true_delta_mid=float(iv.mid), claim_rate=gg.mean(), lo=lo, hi=hi, n_rep=n,
                                                           n_cells=g.loc[gg.index, "pool"].nunique())
                    oc.append(row)
    write(pd.DataFrame(oc), "oc.csv")


# ------------------------------------------------------------------------------------------------ calib.csv
def calib_file():
    fs = sorted(glob.glob(f"{RAW}/calib_*.csv"))
    if not fs:
        return
    c = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    c["synthetic"] = 1
    if "split" not in c:
        c["split"] = "generic"
    c["split"] = c["split"].fillna("generic")    # the generic-model file has no split column
    write(c, "calib.csv", grid=False)


# ------------------------------------------------------------------------------------------------ leakage.csv
def leakage_file():
    fs = sorted(glob.glob(f"{RAW}/leakage_*.npz"))
    if not fs:
        return
    rows = []
    for f in fs:
        z = np.load(f)
        gold = z["gold"]; N = len(gold)
        def corr(lg):
            return (np.argmax(np.where(np.arange(10)[None] < z["nopt"][:, None], lg, -np.inf), 1) == gold).astype(float)
        def margin(lg):
            lg = np.where(np.arange(10)[None] < z["nopt"][:, None], lg, -np.inf)
            g = lg[np.arange(N), gold]; o = lg.copy(); o[np.arange(N), gold] = -np.inf
            return g - o.max(1)
        k = int(z["k"])
        for metric, fn in (("correct", corr), ("margin", margin)):
            for arm, other in (("self_vs_other_item", z["ctrl"]), ("self_vs_no_extra_demo", z["base"])):
                x = fn(z["leak"]) - fn(other)
                mu, se = x.mean(), x.std(ddof=1) / np.sqrt(N)
                for n_s in (30, 50, 100, 200, 300):
                    rows.append(dict(split="confirm", synthetic=0, n_demos=k, n=n_s, metric=metric, contrast=arm, delta_item=mu,
                                     delta_mean=min(k, n_s) / n_s * mu, lo=min(k, n_s) / n_s * (mu - Z * se), hi=min(k, n_s) / n_s * (mu + Z * se),
                                     delta_item_lo=mu - Z * se, delta_item_hi=mu + Z * se, n_items=N, config=str(z["name"])))
    write(pd.DataFrame(rows), "leakage.csv", grid=False)


def shift_file():
    d = rd("shift.csv")
    if d is not None:
        write(d, "shift.csv")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for fn in (gap_files, methods_file, reserve_file, decisions_files, calib_file, leakage_file, shift_file):
        fn()
