"""Aggregate E13 (H12 CIFAR-10H sigma-hat(x), H15 semi-synthetic known-scale source) into results/e13_*.csv.
Usage: aggregate_e13.py [raw prefix = results/raw/e13]
Intervals: 't' = 95% t-interval over the 40 random splits; 'boot' = mean +- 1.96 * mean within-split paired image-bootstrap SD (conservative: it
does not shrink with the number of splits). A contrast is `s1 - s0` of the excess gap of a family (negative = s1 better)."""
import sys
import numpy as np, pandas as pd
from scipy import stats

pre = sys.argv[1] if len(sys.argv) > 1 else "results/raw/e13"
OUT = "results"
sc = pd.read_csv(pre + "_scale.csv.gz"); ct = pd.read_csv(pre + "_contrast.csv.gz")
print("splits", sc.split.nunique(), "scale rows", len(sc), "contrast rows", len(ct))


def tci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) < 2:
        return np.nan, np.nan, np.nan
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(len(x))
    h = stats.t.ppf(0.975, len(x) - 1) * se
    return m, m - h, m + h


# ---- per-method summary
fams = [c[4:] for c in sc.columns if c.startswith("exc_") and c != "exc_all"]
rows = []
for (pn, tg, me), g in sc.groupby(["predictor", "target", "method"]):
    d = dict(predictor=pn, target=tg, method=me, geom=g.geom.iloc[0], scale=g.scale.iloc[0], n_splits=g.split.nunique(), n_cal=int(g.n_cal.iloc[0]), m=int(g.m.iloc[0]))
    for c in ["cov", "ws", "r2", "exc_all"] + [f"exc_{f}" for f in fams]:
        if c in g and g[c].notna().any():
            m, lo, hi = tci(g[c]); d[c] = m; d[c + "_lo"] = lo; d[c + "_hi"] = hi
    rows.append(d)
summ = pd.DataFrame(rows)
summ.to_csv(f"{OUT}/e13_scale_summary.csv", index=False)

# ---- contrasts (H12 on target full and N10; H15 group contrasts on sem1/sem5)
cc = ct[ct.contrast.notna()]
rows = []
for (pn, tg, ge, co, fa), g in cc.groupby(["predictor", "target", "geom", "contrast", "family"]):
    m, lo, hi = tci(g.diff_point)
    sd = g.diff_sd.mean()
    rows.append(dict(predictor=pn, target=tg, geom=ge, contrast=co, family=fa, n_splits=len(g), diff=m, diff_t_lo=lo, diff_t_hi=hi,
                     boot_sd=sd, diff_boot_lo=m - 1.96 * sd, diff_boot_hi=m + 1.96 * sd,
                     improves_t=bool(hi < 0), improves_boot=bool(m + 1.96 * sd < 0)))
con = pd.DataFrame(rows)
con.to_csv(f"{OUT}/e13_contrasts.csv", index=False)

# ---- H12 verdict table: sigma-hat (emb) vs p-hat-only scores on class and p-hat slices, per predictor and geometry
h12 = []
for pn in ("i", "ii"):
    for ge in ("euc", "hel", "ait", "pw"):
        for ref in ("none", "loc", "mp"):
            sel = con[(con.predictor == pn) & (con.target == "full") & (con.geom == ge) & (con.contrast == f"emb-{ref}")]
            if not len(sel) and ref != "none":
                continue
            r = {"predictor": pn, "geom": ge, "vs": ref}
            for fa in ("cls", "min", "ent", "sB"):
                x = sel[sel.family == fa]
                if len(x):
                    x = x.iloc[0]
                    r.update({f"{fa}_diff": x["diff"], f"{fa}_t_lo": x.diff_t_lo, f"{fa}_t_hi": x.diff_t_hi, f"{fa}_boot_lo": x.diff_boot_lo, f"{fa}_boot_hi": x.diff_boot_hi})
            primary = all(r.get(f"{f}_t_hi", 1) < 0 for f in ("cls", "min", "ent"))
            r["primary_all_three_improve_t"] = bool(primary)
            r["primary_all_three_improve_boot"] = all(r.get(f"{f}_boot_hi", 1) < 0 for f in ("cls", "min", "ent"))
            r["secondary_sB_contradicts"] = bool(r.get("sB_t_lo", -1) > 0)
            h12.append(r)
pd.DataFrame(h12).to_csv(f"{OUT}/e13_h12.csv", index=False)

# ---- H15 scale recovery (primary) and gap (secondary)
rec = []
for (pn, tg, ge), g in ct[ct.gm0.notna()].groupby(["predictor", "target", "geom"]):
    d = dict(predictor=pn, design=tg, geom=ge, n_splits=len(g))
    for k in (0, 1):
        for c, nm in ((f"gm{k}", "sigma_hat_grp"), (f"gmr{k}", "sigma_hat_rms_grp"), (f"obs_logrms{k}", "observed_logrms"), (f"obs_meanlog{k}", "observed_meanlog"), (f"pred{k}", "formula")):
            m, lo, hi = tci(g[c]); d[f"{nm}_g{k}"] = m; d[f"{nm}_g{k}_lo"] = lo; d[f"{nm}_g{k}_hi"] = hi
    for k in (0, 1, 2):
        d[f"zero_share_g{k}"] = g[f"zero_share{k}"].mean()
    m, lo, hi = tci(g.slope); d.update(slope=m, slope_lo=lo, slope_hi=hi)
    d["primary_pass_log_sigma_hat"] = bool(abs(d["sigma_hat_grp_g0"] - d["formula_g0"]) <= 0.05 and abs(d["sigma_hat_grp_g1"] - d["formula_g1"]) <= 0.05 and d["sigma_hat_grp_g0"] > d["sigma_hat_grp_g1"] > 0)
    d["primary_pass_rms_sigma_hat_exploratory"] = bool(abs(d["sigma_hat_rms_grp_g0"] - d["formula_g0"]) <= 0.05 and abs(d["sigma_hat_rms_grp_g1"] - d["formula_g1"]) <= 0.05 and d["sigma_hat_rms_grp_g0"] > d["sigma_hat_rms_grp_g1"] > 0)
    rec.append(d)
pd.DataFrame(rec).to_csv(f"{OUT}/e13_h15_recovery.csv", index=False)

gap = summ[summ.target.isin(["sem1", "sem5"])][["predictor", "target", "geom", "scale", "n_splits", "r2", "exc_grp", "exc_grp_lo", "exc_grp_hi", "exc_g23", "exc_g23_lo", "exc_g23_hi", "exc_cls", "exc_min", "exc_ent", "exc_sB", "cov"]]
gap.to_csv(f"{OUT}/e13_h15_gap.csv", index=False)
print("done")
