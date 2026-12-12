"""E6 (matched n), E7 (scaling in n), E8 (robustness to the model spec) and the design comparison on full data.
Reads results/{e2,e6,e7,e8}/ and results/tables/e2_claims.csv; writes results/tables/{f5_scaling,f5_slopes,e6_matched,e6_design_fit,e8_robust}.csv.
All z, k*, eps* are of the claims that hold on the data of the row; k* is a verified-witness upper bound (see README)."""
import glob, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import *

os.makedirs("results/tables", exist_ok=True)
rng = np.random.default_rng(0)


def boot_ci(x, f, B=2000, unit=None):
    """percentile bootstrap of f(x) resampling `unit` groups (or rows)."""
    x = np.asarray(x)
    if unit is None:
        idx = [rng.integers(0, len(x), len(x)) for _ in range(B)]
        v = [f(x[i]) for i in idx]
    else:
        u = pd.Series(unit).reset_index(drop=True); groups = [g.index.values for _, g in u.groupby(u)]
        v = []
        for _ in range(B):
            pick = rng.integers(0, len(groups), len(groups))
            v.append(f(x[np.concatenate([groups[i] for i in pick])]))
    return tuple(np.percentile(v, [2.5, 97.5]))


def prep(df):
    df = label_design(df)
    df["supported"] = df.p_boot >= 0.95
    assert df.verified.all(), "unverified witness"
    # results come from several revisions; fliplib/{bt,claims,flip}.py are identical across them (see results/README.md)
    assert df.rev.nunique() <= 3, df.rev.unique()
    assert df.p_boot.between(0, 1).all() and (df.kstar >= 0).all()
    return df


# ---------------- E7: scaling by subsample fraction (population claims, held in the subsample)
if os.path.isdir("results/e7") and glob.glob("results/e7/*.csv"):
    e7 = prep(load_dir("results/e7/*.csv"))
    assert not e7.duplicated(["dataset", "adv", "level", "rep", "type", "k", "nameA", "nameB"]).any(), "duplicate e7 rows"
    e7["log_n"] = np.log(e7.n_sub); e7["log_k"] = np.log(e7.kstar.clip(lower=1)); e7["log_eps"] = np.log(e7.eps.clip(lower=1e-12))
    e7["log_z"] = np.log(e7.z.clip(lower=1e-9))
    g = e7.groupby(["dataset", "design", "adv", "level"])
    out = g.agg(n_sub=("n_sub", "median"), reps=("rep", "nunique"), n_claim_rows=("kstar", "size"), z_med=("z", "median"),
                kstar_med=("kstar", "median"), eps_med=("eps", "median"), ratio_med=("ratio", "median"), supported_share=("supported", "mean"),
                holds_share=("type", "size")).reset_index()
    # spread over replicates: median over claims within replicate, then IQR over replicates
    rep = e7.groupby(["dataset", "adv", "level", "rep"]).agg(z=("z", "median"), kstar=("kstar", "median"), eps=("eps", "median")).reset_index()
    sp = rep.groupby(["dataset", "adv", "level"]).agg(**{f"{c}_rep_{q}": (c, f) for c in ("z", "kstar", "eps")
                                                         for q, f in (("p25", lambda s: s.quantile(.25)), ("p75", lambda s: s.quantile(.75)))}).reset_index()
    out = out.merge(sp, on=["dataset", "adv", "level"]).drop(columns="holds_share")
    out.to_csv("results/tables/f5_scaling.csv", index=False)
    # per-claim OLS slopes over the levels at which the claim holds in >= 5 replicates; summarised per dataset
    sl = []
    for (ds, adv, t, k, a, b), c in e7.groupby(["dataset", "adv", "type", "k", "nameA", "nameB"]):
        m = c.groupby("level").agg(log_n=("log_n", "mean"), log_k=("log_k", "median"), log_eps=("log_eps", "median"), log_z=("log_z", "median"), c=("rep", "size"))
        m = m[m.c >= 5]
        if len(m) >= 3 and m.log_n.nunique() >= 3:
            X = np.c_[np.ones(len(m)), m.log_n]
            sl.append(dict(dataset=ds, adv=adv, type=t, nameA=a, nameB=b, levels=len(m),
                           slope_logk=np.linalg.lstsq(X, m.log_k, rcond=None)[0][1], slope_logeps=np.linalg.lstsq(X, m.log_eps, rcond=None)[0][1],
                           slope_logz=np.linalg.lstsq(X, m.log_z, rcond=None)[0][1]))
    sl = pd.DataFrame(sl, columns=["dataset", "adv", "type", "nameA", "nameB", "levels", "slope_logk", "slope_logeps", "slope_logz"])
    rows = []
    for (ds, adv), c in sl.groupby(["dataset", "adv"]):
        for col in ("slope_logk", "slope_logeps", "slope_logz"):
            lo, hi = boot_ci(c[col].values, np.median, 1000)
            rows.append(dict(dataset=ds, adv=adv, quantity=col, n_claims=len(c), median=c[col].median(), ci_lo=lo, ci_hi=hi))
    pd.DataFrame(rows).to_csv("results/tables/f5_slopes.csv", index=False)
    sl.to_csv("results/tables/f5_slopes_claims.csv", index=False)
    print("E7 f5_scaling", out.shape, "f5_slopes", len(rows))
else:
    print("E7: no results")

# ---------------- E6: matched n across designs, claims re-derived from each subsample
if glob.glob("results/e6/*.csv"):
    e6 = prep(load_dir("results/e6/*.csv"))
    e6 = e6[e6.supported & (e6.z > 0) & (e6.kstar > 0)].copy()
    e6["unit"] = e6.dataset + "|" + e6.level.astype(str) + "|" + e6.rep.astype(str)
    rows = []
    for (ds, adv, lev), c in e6.groupby(["dataset", "adv", "level"]):
        rows.append(dict(dataset=ds, design=c.design.iloc[0], adv=adv, n=lev, reps=c.rep.nunique(), n_claims=len(c), z_med=c.z.median(),
                         eps_med=c.eps.median(), kstar_med=c.kstar.median(), ratio_med=c.ratio.median(),
                         ratio_lo=boot_ci(c.ratio.values, np.median, 1000, c.unit.values)[0], ratio_hi=boot_ci(c.ratio.values, np.median, 1000, c.unit.values)[1]))
    pd.DataFrame(rows).to_csv("results/tables/e6_matched.csv", index=False)
    # log ratio ~ design + log z (matched z through the covariate), per adversary and n; bootstrap over replicate-units
    fit = []
    for (adv, lev), c in e6.groupby(["adv", "level"]):
        if c.design.nunique() < 2:
            continue
        D = pd.get_dummies(c.design, drop_first=False).astype(float)
        X = np.c_[D.values, np.log(c.z.values)]
        y = np.log(c.ratio.values)
        names = list(D.columns) + ["log_z"]
        def f(idx):
            return np.linalg.lstsq(X[idx], y[idx], rcond=None)[0]
        w = f(np.arange(len(y)))
        units = c.unit.values
        u = pd.Series(units); groups = [g.index.values for _, g in u.groupby(u)]
        bs = np.array([f(np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])) for _ in range(300)])
        for j, nm in enumerate(names):
            fit.append(dict(adv=adv, n=lev, term=nm, coef=w[j], ci_lo=np.percentile(bs[:, j], 2.5), ci_hi=np.percentile(bs[:, j], 97.5), n_rows=len(y)))
    pd.DataFrame(fit).to_csv("results/tables/e6_design_fit.csv", index=False)
    print("E6 e6_matched", len(rows), "fit", len(fit))
else:
    print("E6: no results")

# ---------------- E8: robustness of k* to the model spec (ridge, ties dropped), on the claims common with the default spec
if glob.glob("results/e8/*.csv"):
    base = pd.read_csv("results/tables/e2_claims.csv", keep_default_na=False, na_values=[""])
    e8 = prep(load_dir("results/e8/*.csv"))
    e8["spec"] = np.where(e8.dataset.str.contains(r"\+notie"), "ties dropped", "ridge lam=" + e8.lam.astype(str))
    e8["base_dataset"] = e8.dataset.str.replace("+notie", "", regex=False)
    k = ["dataset", "adv", "type", "k", "nameA", "nameB"]
    b = base.drop(columns=["type"]).rename(columns={"claim_type": "type", "topk_k": "k"})
    b = b[["dataset", "adv", "type", "k", "nameA", "nameB", "k_greedy_relax", "z", "z_iid", "n", "supported", "eps_star"]].rename(
        columns={"dataset": "base_dataset", "k_greedy_relax": "k_base", "z": "z_base", "n": "n_base", "supported": "supported_base", "eps_star": "eps_base", "z_iid": "z_iid_base"})
    m = e8.merge(b, on=["base_dataset", "adv", "type", "k", "nameA", "nameB"], how="left")
    rows = []
    for (spec, fam, adv), c in m.groupby(["spec", "family", "adv"]):
        cc = c.dropna(subset=["k_base"])
        cc = cc[(cc.kstar > 0) & (cc.k_base > 0)]
        if len(cc) < 5:
            continue
        lr = np.log(cc.kstar / cc.k_base)
        from scipy.stats import spearmanr
        lo, hi = boot_ci(lr.values, np.median, 1000)
        rows.append(dict(spec=spec, family=fam, adv=adv, claims_in_spec=len(c), claims_common=len(cc), share_common=len(cc) / len(c),
                         median_k_ratio=float(np.exp(lr.median())), ratio_lo=float(np.exp(lo)), ratio_hi=float(np.exp(hi)),
                         spearman_k=float(spearmanr(cc.kstar, cc.k_base)[0]),
                         median_ratio_in_spec=float(cc.ratio.median()), median_ratio_base=float((cc.k_base / (cc.z_base * np.sqrt(cc.n_base))).median())))
    pd.DataFrame(rows).to_csv("results/tables/e8_robust.csv", index=False)
    print("E8 e8_robust", len(rows))
else:
    print("E8: no results")

# ---------------- iid vs cluster z on the default spec: how much does the cluster bootstrap matter for supported/ratio
b = pd.read_csv("results/tables/e2_claims.csv", keep_default_na=False, na_values=[""])
b = b[b.adv == "remove"]
rows = []
for (fam, t), c in b.groupby(["family", "claim_type"]):
    rows.append(dict(family=fam, claim_type=t, n_claims=len(c), supported_boot=c.supported.mean(), supported_iid=(c.p_iid >= 0.95).mean(),
                     median_z_over_z_iid=float((c.z / c.z_iid).median())))
pd.DataFrame(rows).to_csv("results/tables/e8_iid_vs_cluster.csv", index=False)

# ---------------- E6a: paired comparison, MT-Bench human vs GPT-4 on the same battles
if glob.glob("results/e6a_*/e6a_claims.csv"):
    p = load_dir("results/e6a_*/e6a_claims.csv")
    p["nameB"] = p.nameB.fillna("")
    assert p.rev.nunique() == 1 and p.verified[p.holds].all()
    k = ["adv", "variant", "rep", "type", "k", "nameA", "nameB"]
    h, g = p[p.source == "human"], p[p.source == "gpt4"]
    m = h.merge(g, on=k, suffixes=("_h", "_g"))
    assert len(m) == len(h) == len(g)
    m = m[m.holds_h & m.holds_g]            # same claim true in both label sources
    m["d_logratio"] = np.log(m.ratio_g / m.ratio_h)
    m["d_logz"] = np.log(m.z_g / m.z_h)
    m["d_logk"] = np.log(m.kstar_g / m.kstar_h)
    m.to_csv("results/tables/e6a_pairs.csv", index=False)
    rows = []
    for (adv, var, ty), c in m.groupby(["adv", "variant", "type"]):
        # average over the human-vote draws first so each claim counts once; bootstrap over claims
        pc = c.groupby(["nameA", "nameB", "k"]).agg(d_logratio=("d_logratio", "mean"), d_logz=("d_logz", "mean"), d_logk=("d_logk", "mean")).reset_index()
        for col in ("d_logratio", "d_logz", "d_logk"):
            lo, hi = boot_ci(pc[col].values, np.mean, 2000)
            rows.append(dict(adv=adv, variant=var, type=ty, quantity=col, n_claims=len(pc), reps=c.rep.nunique(), mean=pc[col].mean(), ci_lo=lo, ci_hi=hi,
                             share_gpt4_larger=float((pc[col] > 0).mean())))
    pd.DataFrame(rows).to_csv("results/tables/e6a_summary.csv", index=False)
    print("E6a pairs", len(m), "summary", len(rows))

# ---------------- E6 primary: cross-design comparison of log(k*/(z sqrt n)) on full-data E2 claims
b = pd.read_csv("results/tables/e2_claims.csv", keep_default_na=False, na_values=[""])
b["nameB"] = b.nameB.fillna("")
# independent-ish units: whole-platform datasets and non-overlapping partitions (MT-Bench categories, NBA seasons);
# arena140k:en/nonen, MT-Bench :t1/:t2 and the whole MT-Bench sets overlap with these and are left out of the primary fit
unit = (b.dataset.isin(["arena55k", "arena140k"]) | b.dataset.str.contains("cat=") | (b.family == "nba"))
bp = b[unit & b.supported & (b.claim_type == "pair") & (b.z > 0) & (b.k_star > 0)].copy()
bp["log_ratio"] = np.log(bp.k_over_z_sqrt_n); bp["log_z"] = np.log(bp.z); bp["log_n"] = np.log(bp.n)
rows, zb = [], []
for adv, c in bp.groupby("adv"):
    c = c.reset_index(drop=True)
    D = pd.get_dummies(c.design).astype(float)
    cols = list(D.columns)
    ds = c.dataset.values
    ug = pd.Series(np.arange(len(c))).groupby(ds).apply(lambda s: s.values).tolist()
    y = c.log_ratio.values
    for spec, extra in (("design + log z", ["log_z"]), ("design + log z + log n", ["log_z", "log_n"])):
        X = np.c_[D.values, c[extra].values]

        def f(ix):
            if (X[ix][:, :len(cols)].sum(0) == 0).any():  # a design absent from the resample: coefficient undefined
                return np.full(X.shape[1], np.nan)
            return np.linalg.lstsq(X[ix], y[ix], rcond=None)[0]
        w = f(np.arange(len(y)))
        bs = np.array([f(np.concatenate([ug[i] for i in rng.integers(0, len(ug), len(ug))])) for _ in range(1000)])
        for j, nm in enumerate(cols + extra):
            rows.append(dict(adv=adv, spec=spec, term=nm, coef=w[j], ci_lo=np.nanpercentile(bs[:, j], 2.5), ci_hi=np.nanpercentile(bs[:, j], 97.5),
                             boot_valid_share=float(np.isfinite(bs[:, j]).mean()), n_claims=len(y), n_datasets=len(ug),
                             datasets_per_design=int(c[c.design == nm].dataset.nunique()) if nm in cols else np.nan))
        # variance split of dataset-mean residuals: between designs vs between datasets within design
        r = y - X[:, len(cols):] @ w[len(cols):]
        dm = pd.DataFrame(dict(r=r, ds=ds, design=c.design.values)).groupby(["design", "ds"]).r.mean().reset_index()
        tot = dm.r.var(ddof=0); within = dm.groupby("design").r.transform(lambda s: s - s.mean()).var(ddof=0)
        rows.append(dict(adv=adv, spec=spec, term="share_of_dataset_mean_variance_between_designs", coef=1 - within / tot, n_claims=len(y), n_datasets=len(dm)))
    # matched-z bins
    c["zbin"] = pd.cut(c.z, [2, 4, 8, 16, 1e9], right=False, labels=["[2,4)", "[4,8)", "[8,16)", "16+"])
    for (des, zbn), cc in c.groupby(["design", "zbin"], observed=True):
        ugd = cc.dataset.unique()
        ix = [cc.index[cc.dataset == d_].values for d_ in ugd]
        med = [np.median(c.log_ratio.values[np.concatenate([ix[i] for i in rng.integers(0, len(ix), len(ix))])]) for _ in range(500)] if len(ix) > 1 else [np.nan, np.nan]
        zb.append(dict(adv=adv, design=des, z_bin=zbn, n_claims=len(cc), n_datasets=len(ugd), ratio_med=float(np.exp(cc.log_ratio.median())),
                       ratio_lo=float(np.exp(np.nanpercentile(med, 2.5))), ratio_hi=float(np.exp(np.nanpercentile(med, 97.5)))))
pd.DataFrame(rows).to_csv("results/tables/e6_regression.csv", index=False)
pd.DataFrame(zb).to_csv("results/tables/e6_zbins.csv", index=False)
print("E6 regression", len(rows), "zbins", len(zb))
