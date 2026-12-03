"""Aggregate Brief rev. 5 runs: E15 (H16 grouping vs rescaling), E16 (H13 positive control hadd), E17 (H17 county votes).
Usage: aggregate_r7.py   (reads results/raw/e15_*.csv.gz, e16_hadd*.csv.gz, e17_*; writes results/r7_*.csv)
Intervals: H16 cell contrasts are paired replicate bootstraps (B=500, 95% percentile); cell values are means over the 100 replicates.
H17: 't' = 95% t interval over the 40 splits; 'boot' = mean +- 1.96 * mean within-split paired county-bootstrap SD (as E13)."""
import glob, os
import numpy as np, pandas as pd
from scipy import stats

RAW, OUT = "results/raw", "results"
rng = np.random.default_rng(11)
GB = ["hln2", "hdir2", "cdir2", "pe2", "hmix2"]
GA = ["hln", "hdir", "cdir", "pe", "hmis"]


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def tci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) < 2:
        return (np.nan, np.nan, np.nan)
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(len(x)); h = stats.t.ppf(0.975, len(x) - 1) * se
    return m, m - h, m + h


def pboot(d, B=500):
    d = np.asarray(d, float); d = d[~np.isnan(d)]
    bs = d[rng.integers(0, len(d), (B, len(d)))].mean(1)
    return d.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)


# ====================================================================== H16
fs = sorted(glob.glob(f"{RAW}/e15_*.csv.gz"))
if fs:
    raw = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    raw["group"] = np.where(raw.family.isin(GB), "B", "A")
    raw = raw[~raw.method.str.startswith("nullperm")]
    CELL = ["group", "family", "K", "tv"]
    mets = ["cov", "ws", "exc_unseen", "exc_cls", "exc_min", "exc_ent", "exc_x", "exc_xg", "exc_x3", "gap_unseen", "logvol", "vol_ok", "r2", "rho", "rho_poly", "rho_gb", "beta_hat", "zero_frac"]
    rows = []
    for key, g in raw.groupby(CELL + ["method"]):
        d = dict(zip(CELL + ["method"], key)); d["R"] = g.rep.nunique()
        for c in mets:
            if c in g and g[c].notna().any():
                m, lo, hi = tci(g[c]); d[c] = m; d[c + "_lo"] = lo; d[c + "_hi"] = hi
        rows.append(d)
    cells = pd.DataFrame(rows); cells.to_csv(f"{OUT}/r7_h16_cells.csv", index=False)
    print("h16 cells", len(cells), "families", sorted(raw.family.unique()))
    # paired contrasts per cell: (a, b) -> exc_unseen(b) - exc_unseen(a)   (positive = a better)
    PAIRS = []
    for k in ("poly", "gb"):
        PAIRS += [(f"euc.mq_{k}", f"euc.rs_{k}", "H16a"), (f"euc.mq_{k}", "euc.none", "mq_vs_none"), (f"euc.rs_{k}", "euc.none", "rs_vs_none"),
                  (f"euc.mq_{k}", "euc.orc", "mq_vs_orc_rescale"), (f"euc.mq_{k}", "euc.mo", "mq_vs_mondrian_oracle"), (f"euc.mq_{k}", f"euc.mt_{k}", "quintile_vs_tercile"),
                  (f"euc.mq_{k}", "euc.mpn", "mq_vs_mpn"), (f"euc.mq_{k}", "euc.mxa_old", "mq_vs_old_mxa"), (f"hel.mq_{k}", f"euc.mq_{k}", "H16b"),
                  (f"hel.mqo_{k}", f"euc.mq_{k}", "H16b_own_sigma"), (f"hel.mt_{k}", f"euc.mt_{k}", "H16b_terciles")]
    PAIRS += [("euc.orc", "euc.none", "orc_vs_none"), ("euc.mo", "euc.orc", "mo_vs_orc")]
    W = {}
    for (grp, fam, K, tv), g in raw.groupby(CELL):
        W[(grp, fam, K, tv)] = g.pivot(index="rep", columns="method", values="exc_unseen")
    V = {(grp, fam, K, tv): g.pivot(index="rep", columns="method", values="logvol") for (grp, fam, K, tv), g in raw.groupby(CELL)}
    Wx = {(grp, fam, K, tv): g.pivot(index="rep", columns="method", values="exc_x") for (grp, fam, K, tv), g in raw.groupby(CELL)}
    con = []
    for key, P in W.items():
        for a, b, name in PAIRS:
            if a not in P or b not in P:
                continue
            m, lo, hi = pboot((P[b] - P[a]).values)           # b minus a: positive = a (the first-named, the proposed one) has smaller exc_unseen
            vd = np.nanmean((V[key][a] - V[key][b]).values) if a in V[key] and b in V[key] else np.nan
            xd = np.nanmean((Wx[key][b] - Wx[key][a]).values)
            con.append(dict(zip(CELL, key), contrast=name, a=a, b=b, adv=m, adv_lo=lo, adv_hi=hi, ge_0p01=bool(m >= 0.01), lo_ge_0p01=bool(lo >= 0.01),
                            worse_by_0p01=bool(m <= -0.01), dlogvol_a_minus_b=vd, vol_flag=bool(abs(vd) > 0.3) if vd == vd else False, adv_x=xd,
                            exc_a=P[a].mean(), exc_b=P[b].mean()))
    con = pd.DataFrame(con); con.to_csv(f"{OUT}/r7_h16_contrasts.csv", index=False)
    ver = []
    for (grp, name, a), g in con.groupby(["group", "contrast", "a"]):
        if name.startswith("H16b"):
            g = g[g.family == "hmix2"] if grp == "B" else g.iloc[0:0]
        if not len(g):
            continue
        k, n = int(g.ge_0p01.sum()), len(g)
        k2 = int((g.ge_0p01 & ~g.vol_flag).sum()); nv = int((~g.vol_flag).sum())
        ver.append(dict(group=grp, contrast=name, a=a, n_cells=n, n_adv_ge_0p01=k, wilson_lo=wilson(k, n)[0], wilson_hi=wilson(k, n)[1],
                        n_lo_ge_0p01=int(g.lo_ge_0p01.sum()), n_worse_by_0p01=int(g.worse_by_0p01.sum()), n_vol_flag=int(g.vol_flag.sum()),
                        n_adv_ge_0p01_no_vol_flag=k2, n_no_vol_flag=nv, mean_adv=g.adv.mean(), median_adv=g.adv.median(), mean_dlogvol=g.dlogvol_a_minus_b.mean(),
                        threshold=">=23/30" if name == "H16a" and grp == "B" else (">=5/6" if name == "H16b" else "")))
    ver = pd.DataFrame(ver); ver.to_csv(f"{OUT}/r7_h16_verdicts.csv", index=False)
    # H16c: correlation between rho(sigma-hat, sigma) and the Mondrian outcome, across cells
    h16c = []
    for k in ("poly", "gb"):
        cc = cells[(cells.method == f"euc.mq_{k}")][CELL + ["exc_unseen", "rho"]].rename(columns={"exc_unseen": "exc_mq", "rho": "rho_sigma"})
        rs = cells[(cells.method == f"euc.rs_{k}")][CELL + ["exc_unseen"]].rename(columns={"exc_unseen": "exc_rs"})
        cc = cc.merge(rs, on=CELL); cc["adv"] = cc.exc_rs - cc.exc_mq
        for grp, gg in list(cc.groupby("group")) + [("all", cc)]:
            r1, p1 = stats.spearmanr(gg.rho_sigma, gg.exc_mq); r2, p2 = stats.spearmanr(gg.rho_sigma, gg.adv)
            h16c.append(dict(sigma_model=k, group=grp, n_cells=len(gg), spearman_rho_vs_exc_mq=r1, p1=p1, spearman_rho_vs_advantage=r2, p2=p2, mean_rho=gg.rho_sigma.mean()))
        cc.to_csv(f"{OUT}/r7_h16c_{k}_cells.csv", index=False)
    pd.DataFrame(h16c).to_csv(f"{OUT}/r7_h16c.csv", index=False)
    print(ver.to_string())

# ====================================================================== H13 positive control (hadd), R6 rule unchanged
GEOMS = ["euc", "hel", "ait", "pw"]
f = glob.glob(f"{RAW}/e16_hadd*.csv.gz")
if f:
    raw = pd.read_csv(f[0]); raw = raw[raw.rep.notna()]
    def rg_stat(Qa, Qb, scales):
        out = []
        for sc in scales:
            ma = np.array([Qa[(g, sc)].mean() for g in GEOMS]); mb = np.array([Qb[(g, sc)].mean() for g in GEOMS])
            out.append(mb[np.argmax(ma)] - mb[np.argmin(ma)])
        return float(np.mean(out))
    def rs_stat(Q, scale="xa2"):
        return float(np.mean([(Q[(g, "none")] - Q[(g, scale)]).mean() for g in GEOMS]))
    sub = lambda Q, idx: {k: v[idx] for k, v in Q.items()}
    cat = lambda Qa, Qb: {k: np.concatenate([Qa[k], Qb[k]]) for k in Qa}
    dec = []
    for key, g in raw[raw.method.str.contains(r"\.(?:none|xa2)$") & ~raw.method.str.startswith("v2")].groupby(["family", "K", "tv", "predictor"]):
        Wd = g.pivot(index="rep", columns="method", values="Q_sum")
        need = [f"{a}.{s}" for a in GEOMS for s in ("none", "xa2")]
        Wd = Wd.dropna(subset=need); reps = Wd.index.values
        Q = {(a, s): Wd[f"{a}.{s}"].values for a in GEOMS for s in ("none", "xa2")}
        ia, ib = np.where(reps % 2 == 1)[0], np.where(reps % 2 == 0)[0]
        Qa, Qb = sub(Q, ia), sub(Q, ib)
        RG = rg_stat(Qa, Qb, ("none", "xa2")); RS = rs_stat(Q)
        RGb, RSb = [], []
        for _ in range(500):
            ja, jb = rng.integers(0, len(ia), len(ia)), rng.integers(0, len(ib), len(ib))
            qa, qb = sub(Qa, ja), sub(Qb, jb)
            RGb.append(rg_stat(qa, qb, ("none", "xa2"))); RSb.append(rs_stat(cat(qa, qb)))
        RGb, RSb = np.array(RGb), np.array(RSb)
        lo1, lo2 = np.percentile(RSb - 2 * RGb, 5), np.percentile(RGb - 2 * RSb, 5)
        cls_ = "S-dominated" if lo1 > 0 else ("G-dominated" if lo2 > 0 else "mixed")
        sel = raw[(raw.family == key[0]) & (raw.K == key[1]) & (raw.tv == key[2]) & (raw.predictor == key[3])]
        dec.append(dict(zip(["family", "K", "tv", "predictor"], key), R=len(Wd), R_G=RG, R_S=RS, d_S_minus_2G_lo=lo1, d_G_minus_2S_lo=lo2, cls=cls_,
                        beta_hat=sel[sel.method == "euc.none"].beta_hat.mean(), zero_frac=sel[sel.method == "euc.none"].zero_frac.mean(),
                        exc_allg_euc_none=sel[sel.method == "euc.none"].exc_allg.mean(), exc_allg_euc_xa2=sel[sel.method == "euc.xa2"].exc_allg.mean(),
                        exc_allg_hel_none=sel[sel.method == "hel.none"].exc_allg.mean(), exc_allg_ait_none=sel[sel.method == "ait.none"].exc_allg.mean()))
    dec = pd.DataFrame(dec); dec.to_csv(f"{OUT}/r7_hadd_decision.csv", index=False)
    print(dec.round(4).to_string())

# ====================================================================== H17
if os.path.exists(f"{RAW}/e17_scale.csv.gz"):
    sc = pd.read_csv(f"{RAW}/e17_scale.csv.gz"); ct = pd.read_csv(f"{RAW}/e17_contrast.csv.gz")
    rows = []
    for me, g in sc.groupby("method"):
        d = dict(method=me, n_splits=g.split.nunique())
        for c in ["cov", "ws", "exc_unseen", "exc_reg", "exc_min", "exc_ent", "exc_vs", "exc_cls", "gap_reg", "gap_min", "gap_ent", "gap_vs", "beta_hat", "tv_test", "zero_frac"]:
            m, lo, hi = tci(g[c]); d[c] = m; d[c + "_lo"] = lo; d[c + "_hi"] = hi
        rows.append(d)
    pd.DataFrame(rows).to_csv(f"{OUT}/r7_h17_summary.csv", index=False)
    rows = []
    for (co, fa), g in ct.groupby(["contrast", "family"]):
        m, lo, hi = tci(g.diff_point); sd = g.diff_sd.mean()
        rows.append(dict(contrast=co, family=fa, n_splits=len(g), diff=m, diff_t_lo=lo, diff_t_hi=hi, boot_sd=sd, diff_boot_lo=m - 1.96 * sd, diff_boot_hi=m + 1.96 * sd,
                         improves_by_0p01_t=bool(hi < 0 and m <= -0.01), improves_by_0p01_boot=bool(m + 1.96 * sd < 0 and m <= -0.01)))
    con = pd.DataFrame(rows); con.to_csv(f"{OUT}/r7_h17_contrasts.csv", index=False)
    e = sc[sc.method == "euc.none"]
    prem = dict(**{f"exc_{f_}": e[f"exc_{f_}"].mean() for f_ in ("reg", "min", "ent", "vs", "cls", "unseen")},
                premise_pass=bool(max(e[f"exc_{f_}"].mean() for f_ in ("reg", "min", "ent")) >= 0.03))
    for col in [c for c in sc.columns if c.startswith("cov_reg") or c.startswith("cov_vs")]:
        prem["absdev_" + col] = float((e[col] - 0.9).abs().mean())
    pd.DataFrame([prem]).to_csv(f"{OUT}/r7_h17_premise.csv", index=False)
    print(pd.DataFrame([prem]).T.to_string()); print(con[con.family == "unseen"].round(4).to_string())
print("done")
