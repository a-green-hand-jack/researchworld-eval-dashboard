"""Real-data analysis (DESIGN.md addendum A): merge task outputs, R1 (validity), R2 (contrasts of log region size), R3 (slabs), R4 (failure case), R5.
usage: python3 code/analysis/real_analysis.py results/real_raw results/real
Writes per-split rows (real_splits.parquet), per (case, n_cal, method) summaries (real_summary.csv), contrasts (real_contrasts.csv),
slab coverage (real_slabs.csv) and the failure-case table (real_failure.csv). CIs are of two labelled kinds:
 *split* = spread over the random splits (the splits reuse the same items, so it understates variability),
 *item*  = bootstrap over items (1000 resamples) of the per-item means over the splits in which the item is a test item."""
import sys, os, glob, re
import numpy as np, pandas as pd
from scipy import stats

ALPHA = 0.1
NB = 1000
LAM_GEOMS = ("0.0", "0.25", "0.5", "0.75", "1.0", "hell", "ell")


def load(raw):
    rows, sums = [], {}
    for f in sorted(glob.glob(os.path.join(raw, "real-*.parquet"))):
        base = f[:-8]
        if not os.path.exists(base + ".npz"):
            continue
        df = pd.read_parquet(f)
        tid = os.path.basename(base)
        m = re.match(r"real-(.+)-n(\d+)-r\d+", tid)
        df["group"] = f"{m.group(1)}|{m.group(2)}"
        rows.append(df)
        z = np.load(base + ".npz")
        g = df["group"].iloc[0]
        if g not in sums:
            sums[g] = dict(methods=list(z["methods"]), cov=z["cov"].copy(), nt=z["nt"].copy(), lc=z["lc"].copy(), nlc=z["nlc"].copy())
        else:
            s = sums[g]
            assert s["methods"] == list(z["methods"])
            for k in ("cov", "nt", "lc", "nlc"):
                s[k] += z[k]
    return pd.concat(rows, ignore_index=True), sums


def expected_cov(method, n_cal, alpha=ALPHA):
    """Exact expectation over random splits of the marginal coverage (randomised ties), None if only a bound holds."""
    k = np.ceil((n_cal + 1) * (1 - alpha))
    if method.startswith("raw2x"):
        return np.ceil((2 * n_cal + 1) * (1 - alpha)) / (2 * n_cal + 1)
    if method.startswith(("raw|", "norm|", "lac", "aps", "raps")):
        return k / (n_cal + 1)
    return None  # mond (bin-wise), box (union bound), nocf: no exact value


def boot_ratio(num, den, rng, nb=NB):
    """Bootstrap over items of sum(num)/sum(den)."""
    n = len(num)
    idx = rng.integers(0, n, size=(nb, n))
    r = num[idx].sum(1) / den[idx].sum(1)
    return np.percentile(r, [2.5, 97.5])


def summary(df, sums, rng):
    out = []
    for (grp, method), g in df.groupby(["group", "method"]):
        case, n_cal = grp.split("|"); n_cal = int(n_cal)
        s = sums[grp]; j = s["methods"].index(method)
        keep = s["nt"] > 0
        lo, hi = boot_ratio(s["cov"][keep, j], s["nt"][keep], rng)
        e = expected_cov(method, n_cal)
        sd = g["cov"].std(ddof=1)
        r = dict(case=case, n_cal=n_cal, method=method, n_splits=len(g), cov=g["cov"].mean(), cov_sd_split=sd,
                 cov_ci_split_lo=g["cov"].mean() - 1.96 * sd / np.sqrt(len(g)), cov_ci_split_hi=g["cov"].mean() + 1.96 * sd / np.sqrt(len(g)),
                 cov_ci_item_lo=lo, cov_ci_item_hi=hi, expected_cov=e,
                 z_vs_expected=(g["cov"].mean() - e) / (sd / np.sqrt(len(g))) if e is not None else np.nan)
        if "logcount" in g and g["logcount"].notna().any():
            r.update(logcount=g["logcount"].mean(), logcount_vs_nocf=g["logcount_vs_nocf"].mean(), count_fail=g["count_fail"].mean())
            # R5 intervals of the size relative to the no-conformal region, two labelled kinds (split spread; item bootstrap)
            v = g["logcount_vs_nocf"].dropna()
            if len(v) > 2:
                se = v.std(ddof=1) / np.sqrt(len(v))
                r.update(vs_nocf_ci_split_lo=v.mean() - 1.96 * se, vs_nocf_ci_split_hi=v.mean() + 1.96 * se)
            jn = [i for i, m in enumerate(s["methods"]) if m.startswith("nocf")]
            if jn and method != s["methods"][jn[0]]:
                mi = item_means(s, j) - item_means(s, jn[0])
                mi = mi[~np.isnan(mi)]
                if len(mi) > 2:
                    bs = np.array([mi[rng.integers(0, len(mi), len(mi))].mean() for _ in range(NB)])
                    r.update(vs_nocf_ci_item_lo=np.percentile(bs, 2.5), vs_nocf_ci_item_hi=np.percentile(bs, 97.5), vs_nocf_item_mean=mi.mean())
        if "label_set_size" in g and g["label_set_size"].notna().any():
            r["label_set_size"] = g["label_set_size"].mean()
        out.append(r)
    return pd.DataFrame(out)


def item_means(s, j):
    ok = s["nlc"][:, j] > 0
    m = np.full(len(ok), np.nan)
    m[ok] = s["lc"][ok, j] / s["nlc"][ok, j]
    return m


def contrasts(df, sums, rng, K_of):
    out = []
    pairs = []
    for v in ("raw", "norm"):
        for g in ("0.0", "0.25", "0.5", "0.75", "hell"):
            pairs.append((f"{v}|{g}", f"{v}|1.0"))
    pairs += [("raw|ell", "raw|1.0"), ("box|bonf", "raw|1.0"), ("norm|1.0", "raw|1.0"), ("mond|1.0", "raw|1.0"),
              ("raw2x|1.0", "raw|1.0"), ("norm|0.5", "raw|0.5"), ("mond|0.5", "raw|0.5"), ("norm|0.0", "raw|0.0"), ("mond|0.0", "raw|0.0")]
    for grp, s in sums.items():
        case, n_cal = grp.split("|"); n_cal = int(n_cal)
        K = K_of(case)
        delta = 0.025 * (K - 1)
        g = df[df.group == grp]
        for a, b in pairs:
            if a not in s["methods"] or b not in s["methods"]:
                continue
            ja, jb = s["methods"].index(a), s["methods"].index(b)
            ga = g[g.method == a].set_index("rep")["logcount"]; gb = g[g.method == b].set_index("rep")["logcount"]
            d = (ga - gb).dropna()
            if len(d) < 3:
                continue
            # item-level
            mi = item_means(s, ja) - item_means(s, jb)
            mi = mi[~np.isnan(mi)]
            bs = np.array([mi[rng.integers(0, len(mi), len(mi))].mean() for _ in range(NB)])
            ilo, ihi = np.percentile(bs, [5, 95])  # 90% interval for TOST
            ilo95, ihi95 = np.percentile(bs, [2.5, 97.5])
            se = d.std(ddof=1) / np.sqrt(len(d))
            tq = stats.t.ppf(0.95, len(d) - 1)
            slo, shi = d.mean() - tq * se, d.mean() + tq * se
            t95 = stats.t.ppf(0.975, len(d) - 1)
            slo95, shi95 = d.mean() - t95 * se, d.mean() + t95 * se
            # verdict rule of the synthetic study (contrasts.py), on the wider of the two interval kinds (split spread, item bootstrap)
            lo90, hi90 = min(slo, ilo), max(shi, ihi)
            lo95, hi95 = min(slo95, ilo95), max(shi95, ihi95)
            def verdict(l90, h90, l95, h95):
                if l90 > -delta and h90 < delta:
                    return "equivalent"
                return "different" if (l95 > 0 or h95 < 0) else "inconclusive"
            out.append(dict(case=case, n_cal=n_cal, A=a, B=b, K=K, delta=delta, diff_split=d.mean(), split_lo90=slo, split_hi90=shi,
                            diff_item=mi.mean(), item_lo90=ilo, item_hi90=ihi, item_lo95=ilo95, item_hi95=ihi95,
                            lo90=lo90, hi90=hi90, lo95=lo95, hi95=hi95, verdict=verdict(lo90, hi90, lo95, hi95),
                            verdict_item=verdict(ilo, ihi, ilo95, ihi95), verdict_split=verdict(slo, shi, slo95, shi95),
                            n_items=len(mi), n_splits=len(d)))
    return pd.DataFrame(out)


def slabs(df):
    cols = [c for c in df.columns if c.startswith("cov_") and not c.endswith("_")]
    out = []
    for (grp, method), g in df.groupby(["group", "method"]):
        case, n_cal = grp.split("|")
        for c in cols:
            nm = "n_" + c[4:]
            if nm not in g or g[c].notna().sum() == 0:
                continue
            w = g[nm]
            out.append(dict(case=case, n_cal=int(n_cal), method=method, slab=c[4:], cov=np.nanmean(g[c]), cov_sd_split=np.nanstd(g[c], ddof=1),
                            mean_n_test=w.mean(), n_splits=int(g[c].notna().sum())))
    return pd.DataFrame(out)


def main(raw, out):
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(20261211)
    df, sums = load(raw)
    df.to_parquet(os.path.join(out, "real_splits.parquet"), index=False)
    K_of = lambda case: 10 if case.startswith("cifar") else 3
    summ = summary(df, sums, rng)
    isf = summ.case.str.match(r"F\d")
    summ["is_failure_case"] = isf
    summ["breaks_item_ci"] = isf & (summ.cov_ci_item_hi < 1 - ALPHA)   # pre-stated criterion R4: item-bootstrap CI wholly below 1 - alpha
    summ["shortfall"] = np.where(isf, (1 - ALPHA) - summ["cov"], np.nan)
    summ.to_csv(os.path.join(out, "real_summary.csv"), index=False)
    ctr = contrasts(df[df.logcount.notna()], sums, rng, K_of)
    ctr.to_csv(os.path.join(out, "real_contrasts.csv"), index=False)
    slabs(df).to_csv(os.path.join(out, "real_slabs.csv"), index=False)
    print(summ.groupby("case").size())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
