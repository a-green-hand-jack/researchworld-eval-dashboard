"""Aggregate E10-E12 raw outputs into results/e10_*.csv (cells, factorial decision rule R6, ANOVA, regret H14, H9/H10/H11 verdicts).
Usage: aggregate_e10.py   (reads results/raw/e10_*.csv.gz, e10nd*, e12_audit.csv.gz; writes results/e10_*.csv, e12_loc_audit.csv)
Conventions: intervals are 95% t-intervals over replicates; bootstrap = replicate bootstrap (B=500, one-sided 95% lower bound = 5th percentile);
H9 is evaluated on exc_allg (max over min, ent, cls, x, 4x4 x1-x2 grid, x3 bins) because pe and hmis act through coordinates the E2 families (x1, x2 single bins) cannot resolve."""
import glob, os, sys
import numpy as np, pandas as pd
from scipy import stats

RAW, OUT = "results/raw", "results"
GEOMS = ["euc", "hel", "ait", "pw"]
GROUP = {"ln": "A", "dir": "A", "mult": "A", "zidir": "A", "gp25": "B", "gp75": "B", "hdir": "B", "cdir": "B", "pe": "B", "hmis": "B",
         "hln": "A", "pow25": "A", "pow75": "A", "mixed": "A"}   # A: E2 generators (new seeds); B: new generators
rng = np.random.default_rng(7)


def tci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    n = len(x)
    if n < 2:
        return (np.nan, np.nan, np.nan)
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(n)
    h = stats.t.ppf(0.975, n - 1) * se
    return m, m - h, m + h


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def load(pattern):
    fs = sorted(glob.glob(pattern))
    return pd.concat([pd.read_csv(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()


raw = load(f"{RAW}/e10_*_K*.csv.gz")
raw = raw[raw.rep.notna()]
print("raw rows", len(raw), "families", sorted(raw.family.unique()))
raw["group"] = raw.family.map(GROUP)
CELL = ["family", "K", "tv", "predictor"]
metrics = ["cov", "ws", "exc_all", "exc_allg", "exc_min", "exc_ent", "exc_cls", "exc_x", "exc_xg", "exc_x3", "Q_sum", "Q_min", "Q_cls", "Q_x",
           "logvol", "vol_ok", "r2", "r2_orc", "beta_hat", "gamma_hat", "drop", "zero_frac"]
rows = []
for key, g in raw.groupby(CELL + ["method"]):
    d = dict(zip(CELL + ["method"], key)); d["R"] = g.rep.nunique(); d["n_cal"] = int(g.n_cal.iloc[0]); d["m"] = int(g.m.iloc[0]); d["n_diag"] = int(g.n_diag.iloc[0])
    for c in metrics:
        if c in g:
            m, lo, hi = tci(g[c].values)
            d[c] = m; d[c + "_lo"] = lo; d[c + "_hi"] = hi
    d["fail_0.02"] = d["exc_allg"] > 0.02; d["fail_0.03"] = d["exc_allg"] > 0.03; d["fail_0.05"] = d["exc_allg"] > 0.05
    d["group"] = GROUP[d["family"]]
    rows.append(d)
cells = pd.DataFrame(rows)
cells.to_csv(f"{OUT}/e10_cells.csv", index=False)
print("e10_cells", len(cells))

# ------------------------------------------------------------------ R6 decision rule and ANOVA
def wide(g, col="Q_sum", prefix=""):
    return g.pivot(index="rep", columns="method", values=col)


def rg_stat(Qa, Qb, scales):
    """R_G: rank geometries per scale on Qa (half A), read the range on Qb (half B). Qa, Qb: dict (g, s) -> replicate array."""
    out = []
    for sc in scales:
        ma = np.array([Qa[(g, sc)].mean() for g in GEOMS]); mb = np.array([Qb[(g, sc)].mean() for g in GEOMS])
        out.append(mb[np.argmax(ma)] - mb[np.argmin(ma)])
    return float(np.mean(out))


def rs_stat(Q, scale="xa2"):
    return float(np.mean([(Q[(g, "none")] - Q[(g, scale)]).mean() for g in GEOMS]))


def sub(Q, idx):
    return {k: v[idx] for k, v in Q.items()}


def cat(Qa, Qb):
    return {k: np.concatenate([Qa[k], Qb[k]]) for k in Qa}


def anova(Q, scales):
    """two-way (geometry x scale) with replicates; returns shares of explained SS and the F-free sums of squares."""
    arr = np.stack([[Q[(g, s)] for s in scales] for g in GEOMS])   # (G, S, R)
    G, Sn, Rn = arr.shape
    gm = arr.mean()
    mg, ms, mgs = arr.mean((1, 2)), arr.mean((0, 2)), arr.mean(2)
    ssg = Rn * Sn * ((mg - gm) ** 2).sum(); sss = Rn * G * ((ms - gm) ** 2).sum()
    ssgs = Rn * ((mgs - mg[:, None] - ms[None, :] + gm) ** 2).sum()
    sse = ((arr - mgs[:, :, None]) ** 2).sum()
    ex = ssg + sss + ssgs
    return dict(ss_G=ssg, ss_S=sss, ss_GS=ssgs, ss_err=sse, share_G=ssg / ex, share_S=sss / ex, share_GS=ssgs / ex)


dec = []
for key, g in raw[raw.method.str.contains(r"\.(?:none|xa2|orc)$") & ~raw.method.str.startswith("v2")].groupby(CELL):
    W = wide(g)
    need = [f"{a}.{s}" for a in GEOMS for s in ("none", "xa2")]
    if not all(c in W for c in need):
        continue
    W = W.dropna(subset=need)
    reps = W.index.values
    Q = {(a, s): W[f"{a}.{s}"].values for a in GEOMS for s in ("none", "xa2")}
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
    d = dict(zip(CELL, key)); d.update(R=len(W), R_G=RG, R_S=RS, d_S_minus_2G_lo=lo1, d_G_minus_2S_lo=lo2, cls=cls_,
              R_G_lo=np.percentile(RGb, 5), R_G_hi=np.percentile(RGb, 95), R_S_lo=np.percentile(RSb, 5), R_S_hi=np.percentile(RSb, 95))
    d.update({f"anova2_{k}": v for k, v in anova(Q, ["none", "xa2"]).items()})
    Wf = wide(g)
    if all(f"{a}.orc" in Wf for a in GEOMS):
        Wf = Wf.dropna(subset=need + [f"{a}.orc" for a in GEOMS])
        Qf = {(a, s): Wf[f"{a}.{s}"].values for a in GEOMS for s in ("none", "xa2", "orc")}
        d["R_S_orc"] = rs_stat(Qf, "orc")
        d.update({f"anova3_{k}": v for k, v in anova(Qf, ["none", "xa2", "orc"]).items()})
    nc = [f"nullperm.{a}.{s}" for a in GEOMS for s in ("none", "xa2")]
    if all(c in Wf for c in nc):
        Wn = wide(g)[nc].dropna()
        rn = Wn.index.values
        Qn = {(a, s): Wn[f"nullperm.{a}.{s}"].values for a in GEOMS for s in ("none", "xa2")}
        d["R_G_null"] = rg_stat(sub(Qn, np.where(rn % 2 == 1)[0]), sub(Qn, np.where(rn % 2 == 0)[0]), ("none", "xa2"))
    dec.append(d)
dec = pd.DataFrame(dec)
dec["group"] = dec.family.map(GROUP)
dec.to_csv(f"{OUT}/e10_factorial_decision.csv", index=False)

# ------------------------------------------------------------------ H13 arms, H9, H10, H11, H14 from the cell table
fit = cells[cells.predictor == "fit"]
orc = cells[cells.predictor == "orc"]


def cell_val(df, fam, K, tv, method, col="exc_allg"):
    r = df[(df.family == fam) & (df.K == K) & (df.tv == tv) & (df.method == method)]
    return float(r[col].iloc[0]) if len(r) else np.nan


verd = []
if len(dec):
    f = dec[dec.predictor == "fit"]
    for arm, fams, want in (("sanity", ["hln", "hdir"], "S-dominated"), ("G", ["gp25", "gp75"], "G-dominated")):
        s = f[f.family.isin(fams)]
        k = int((s.cls == want).sum()); n = len(s)
        verd.append(dict(hyp="H13", item=arm, n_cells=n, n_pass=k, wilson_lo=wilson(k, n)[0], wilson_hi=wilson(k, n)[1],
                         detail="; ".join(f"{c}={int((s.cls == c).sum())}" for c in ("S-dominated", "G-dominated", "mixed")),
                         threshold=">=9/12" if arm == "sanity" else ">=8/12"))

cellkeys = fit[["family", "K", "tv"]].drop_duplicates().values.tolist()
h9 = []
for col in ("exc_allg", "exc_all"):
    for fam, K, tv in cellkeys:
        if fam not in ("hln", "hdir", "cdir", "pe", "hmis"):
            continue
        cv = lambda df, m: cell_val(df, fam, K, tv, m, col)
        pon = [f"{g}.{s}" for g in GEOMS for s in ("none", "loc", "mcls") if f"{g}.{s}" in set(fit.method)]
        best_ponly = min(cv(fit, m) for m in pon)
        xa = cv(fit, "pw.xa2"); orcx = cv(fit, "pw.orc"); xa3 = cv(fit, "pw.xa3")
        d = dict(metric=col, family=fam, K=K, tv=tv, best_phat_only=best_ponly, pw_xa2=xa, pw_xa3=xa3, euc_xa2=cv(fit, "euc.xa2"),
                 pw_orc_sigma=orcx, pw_none=cv(fit, "pw.none"), pw_loc=cv(fit, "pw.loc"),
                 pw_mcls=cv(fit, "pw.mcls"), oracle_pred_pw_xa2=cv(orc, "pw.xa2"), oracle_pred_best=min(cv(orc, m) for m in ("euc.none", "hel.none", "ait.none", "pw.none")))
        for deg, xv in (("xa2", xa), ("xa3", xa3)):
            if fam in ("hln", "hdir"):
                d[f"pass_{deg}"] = bool(best_ponly >= 0.08 and xv <= 0.03)
            elif fam == "cdir":
                d[f"pass_{deg}"] = bool(xv <= 0.03 and d["pw_loc"] < d["pw_none"])
            elif fam == "pe":
                d[f"pass_{deg}"] = bool(xv >= 0.05 and d["oracle_pred_pw_xa2" if deg == "xa2" else "oracle_pred_pw_xa2"] <= 0.03)
            elif fam == "hmis":
                d[f"pass_{deg}"] = bool(xv >= 0.05 and orcx <= 0.03)
        d["pass"] = d["pass_xa2"]
        h9.append(d)
h9 = pd.DataFrame(h9)
h9.to_csv(f"{OUT}/e10_h9_cells.csv", index=False)
for (met, fam), g in h9.groupby(["metric", "family"]):
    for deg in ("xa2", "xa3"):
        k, n = int(g[f"pass_{deg}"].sum()), len(g)
        verd.append(dict(hyp="H9", item=f"{fam} [{deg}, {met}]", n_cells=n, n_pass=k, wilson_lo=wilson(k, n)[0], wilson_hi=wilson(k, n)[1],
                         detail="confirms" if k >= 5 else "does not confirm (>=5/6 needed)", threshold=">=5/6"))

h10 = []
for fam, K, tv in cellkeys:
    if fam not in ("ln", "dir", "mult", "zidir", "gp25", "gp75"):
        continue
    e = {m: cell_val(fit, fam, K, tv, m + ".none") for m in ("euc", "hel", "ait", "pw", "v2")}
    bh = cell_val(fit, fam, K, tv, "euc.none", "beta_hat")
    best = min(e["euc"], e["hel"], e["ait"])
    h10.append(dict(family=fam, K=K, tv=tv, group=GROUP[fam], beta_hat=bh, **{f"exc_{k}": v for k, v in e.items()}, oracle_best_fixed=best,
                    max_euc_hel=max(e["euc"], e["hel"]), ok_max_euc_hel=max(e["euc"], e["hel"]) <= 0.03,
                    ait_gt_005=e["ait"] > 0.05, low_beta=bh <= 0.7,
                    v2_within=e["v2"] <= best + 0.01, pw_within=e["pw"] <= best + 0.01))
h10 = pd.DataFrame(h10)
h10.to_csv(f"{OUT}/e10_h10_h11_cells.csv", index=False)
for grp, g in h10.groupby("group"):
    k, n = int(g.ok_max_euc_hel.sum()), len(g)
    verd.append(dict(hyp="H10a", item=f"group {grp}", n_cells=n, n_pass=k, wilson_lo=wilson(k, n)[0], wilson_hi=wilson(k, n)[1], threshold=">=75% of cells"))
    gl = g[g.low_beta]
    k2, n2 = int(gl.ait_gt_005.sum()), len(gl)
    verd.append(dict(hyp="H10b", item=f"group {grp} (cells with mean beta-hat <= 0.7)", n_cells=n2, n_pass=k2, wilson_lo=wilson(k2, n2)[0], wilson_hi=wilson(k2, n2)[1], threshold="every such cell"))
    for nm, col in (("v2", "v2_within"), ("continuous gamma-hat", "pw_within")):
        k3, n3 = int(g[col].sum()), len(g)
        verd.append(dict(hyp="H11", item=f"group {grp}: {nm}", n_cells=n3, n_pass=k3, wilson_lo=wilson(k3, n3)[0], wilson_hi=wilson(k3, n3)[1], threshold=">=80% within 0.01"))
# per-family breakdown
for fam, g in h10.groupby("family"):
    verd.append(dict(hyp="H10/H11 by family", item=fam, n_cells=len(g), n_pass=int(g.ok_max_euc_hel.sum()),
                     detail=f"v2 within: {int(g.v2_within.sum())}/{len(g)}, gamma-hat within: {int(g.pw_within.sum())}/{len(g)}, ait>0.05: {int(g.ait_gt_005.sum())}/{len(g)}"))

# regret (H14): within F = {euc, hel, ait}, fitted predictor, no scale model; replicate bootstrap
reg = []
base = raw[(raw.predictor == "fit") & raw.method.isin(["euc.none", "hel.none", "ait.none"])]
cellsets = {}
for (fam, K, tv), g in base.groupby(["family", "K", "tv"]):
    W = g.pivot(index="rep", columns="method", values="exc_all")
    if W.shape[1] == 3:
        cellsets[(fam, K, tv)] = W
H14 = []
SETS = {"B-headline: Gamma-power gp25, gp75 (12 cells)": ["gp25", "gp75"],
        "B-all new generators gp25, gp75, hdir, cdir, pe, hmis (36 cells)": ["gp25", "gp75", "hdir", "cdir", "pe", "hmis"],
        "A: re-used ln, dir, mult, zidir, new seeds (24 cells)": ["ln", "dir", "mult", "zidir"],
        "other re-used hln, pow25, pow75, mixed (24 cells)": ["hln", "pow25", "pow75", "mixed"],
        "all (84 cells)": list(GROUP)}
bhat = fit[fit.method == "euc.none"].set_index(["family", "K", "tv"]).beta_hat
for sel_name, fams in SETS.items():
    keys = [k for k in cellsets if k[0] in fams]
    if not keys:
        continue
    def stat(boot, only_lowbeta=False):
        rg = {s: [] for s in ("euc.none", "hel.none", "ait.none")}
        for k in keys:
            if only_lowbeta and not bhat.get(k, 1.0) <= 0.7:
                continue
            W = cellsets[k]
            if boot:
                W = W.iloc[rng.integers(0, len(W), len(W))]
            mu = W.mean()
            for s in rg:
                rg[s].append(mu[s] - mu.min())
        return {s: (np.mean(v) if v else np.nan, np.max(v) if v else np.nan) for s, v in rg.items()}, len(rg["euc.none"])
    pt, _ = stat(False)
    ptl, nl = stat(False, True)
    bs = [stat(True)[0] for _ in range(300)]
    bsl = [stat(True, True)[0] for _ in range(300)]
    for s in pt:
        rm = [b[s][0] for b in bs]; rx = [b[s][1] for b in bs]
        rxl = [b[s][1] for b in bsl]
        H14.append(dict(set=sel_name, score=s.split(".")[0], n_cells=len(keys), R_mean=pt[s][0], R_mean_lo=np.percentile(rm, 2.5), R_mean_hi=np.percentile(rm, 97.5),
                        R_max=pt[s][1], R_max_lo=np.percentile(rx, 2.5), R_max_hi=np.percentile(rx, 97.5),
                        n_lowbeta_cells=nl, R_max_lowbeta=ptl[s][1], R_max_lowbeta_lo=np.nanpercentile(rxl, 2.5) if nl else np.nan, R_max_lowbeta_hi=np.nanpercentile(rxl, 97.5) if nl else np.nan,
                        safe_default_pass=bool(pt[s][0] <= 0.03 and pt[s][1] <= 0.08) if s != "ait.none" else np.nan,
                        ait_Rmax_ge_0p10_lowbeta=bool(ptl[s][1] >= 0.10) if s == "ait.none" and nl else np.nan))
H14 = pd.DataFrame(H14)
H14.to_csv(f"{OUT}/e10_regret.csv", index=False)
# per-cell regret table
pc = []
for k, W in cellsets.items():
    mu = W.mean()
    for s in mu.index:
        pc.append(dict(family=k[0], K=k[1], tv=k[2], group=GROUP[k[0]], score=s.split(".")[0], exc_all=mu[s], regret=mu[s] - mu.min()))
pd.DataFrame(pc).to_csv(f"{OUT}/e10_regret_cells.csv", index=False)

pd.DataFrame(verd).to_csv(f"{OUT}/e10_verdicts.csv", index=False)

# ------------------------------------------------------------------ n_diag sensitivity (S generators, fitted predictor)
nd = load(f"{RAW}/e10nd*_*.csv.gz")
if len(nd):
    nd = nd[(nd.predictor == "fit") & nd.method.isin(["pw.none", "pw.xa2", "pw.xa3", "pw.orc", "euc.xa2", "euc.orc", "euc.none"]) & nd.rep.notna()]
    mid = raw[(raw.predictor == "fit") & raw.method.isin(["pw.none", "pw.xa2", "pw.xa3", "pw.orc", "euc.xa2", "euc.orc", "euc.none"]) & raw.family.isin(nd.family.unique())]
    allnd = pd.concat([nd, mid])
    t = allnd.groupby(["family", "K", "tv", "n_diag", "method"]).agg(R=("rep", "nunique"), exc_allg=("exc_allg", "mean"), exc_all=("exc_all", "mean"), r2=("r2", "mean"), r2_orc=("r2_orc", "mean"), Q_sum=("Q_sum", "mean")).reset_index()
    t.to_csv(f"{OUT}/e10_ndiag_sensitivity.csv", index=False)

# ------------------------------------------------------------------ E12 bug audit
au = load(f"{RAW}/e12_audit.csv.gz")
if len(au):
    t = au.groupby(["K", "method"]).agg(R=("rep", "nunique"), cov=("cov", "mean"), exc_all=("exc_all", "mean"), exc_min=("exc_min", "mean"), exc_ent=("exc_ent", "mean"),
                                         exc_cls=("exc_cls", "mean"), r2=("r2", "mean"), r2_orc=("r2_orc", "mean")).reset_index()
    t.to_csv(f"{OUT}/e12_loc_audit.csv", index=False)
print("done")
