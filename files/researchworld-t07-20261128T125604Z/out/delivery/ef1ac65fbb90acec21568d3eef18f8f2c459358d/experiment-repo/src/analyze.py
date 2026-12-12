"""Aggregate raw per-target / per-draw results into the tables the paper reports (written to results/*.csv).
usage: python src/analyze.py --raw /hutian/results_raw --out results
Primary effect: per target log(MSE_method / MSE_SRS,closed-form); pooled over benchmarks by DerSimonian-Laird random effects.
"""
import argparse, glob, os, sys, json
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from data import BENCHES, load_bench


def split_group(s):
    if s.startswith("family:"):
        return "family"
    return s


def _read(d, kind):
    fs = sorted(glob.glob(os.path.join(d, f"*__{kind}.parquet")))
    return pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True) if fs else None


def load_raw(raw, hi=None):
    """Raw per-target and per-draw tables. `hi` = directory of higher-R re-runs (same code, seed 0, R raised by the Monte-Carlo
    stopping rule): its (bench, split, fold, k, design, est) cells replace the R=100 cells of `raw` (cross-fit and published-baseline rows are not in it and stay) (the first 100 draws are identical)."""
    T, Rk = _read(raw, "target"), _read(raw, "rank")
    if hi and os.path.isdir(hi) and _read(hi, "target") is not None:
        for name, D in (("target", T), ("rank", Rk)):
            H = _read(hi, name)
            key = ["bench", "split", "fold", "k", "design", "est"]
            hk = H[key].drop_duplicates()
            m = D[key].merge(hk.assign(_hi=1), on=key, how="left")["_hi"].fillna(0).values == 1
            D2 = pd.concat([D[~m], H], ignore_index=True)
            if name == "target":
                T = D2
            else:
                Rk = D2
    for d in (T, Rk):
        d["group"] = d["split"].map(split_group)
        d["method"] = d["design"] + "/" + d["est"]
    return T, Rk


def add_ratio(T, nmap):
    T = T.copy()
    T["n"] = T["bench"].map(nmap)
    T["mse_srs_cf"] = T["acc"] * (1 - T["acc"]) * (1.0 / T["k"] - 1.0 / T["n"])
    # targets with acc in {0,1} have zero SRS variance: the ratio is undefined, so they are left out of the ratio pools
    # (still counted in bias / rank tables); their number is written to degenerate_targets.csv
    T["lr"] = np.where(T["mse_srs_cf"] > 1e-12, np.log(np.maximum(T["mse"], 1e-12) / np.maximum(T["mse_srs_cf"], 1e-12)), np.nan)
    T["bias2_share"] = np.where(T["mse"] > 0, T["bias"] ** 2 / np.maximum(T["mse"], 1e-12), 0)
    return T


SE2_FLOOR_REL = 0.25      # variance floor for ranking pools: 0.25 x the median positive variance of the cell (weights at most 4x the typical one)


def rank_bench_units(g, m):
    """g: per-unit rows of one (group, method, k) cell with columns bench, {m}_mean/_var/_count. Returns per-benchmark mean and variance of the mean."""
    rows = []
    for b, u in g.groupby("bench"):
        mu = u[f"{m}_mean"].to_numpy(float)
        if len(u) > 1:
            v = mu.var(ddof=1) / len(u)
        else:
            v = float(np.nan_to_num(u[f"{m}_var"].iloc[0])) / u[f"{m}_count"].iloc[0]
        rows.append((b, mu.mean(), v))
    return pd.DataFrame(rows, columns=["bench", "mean", "se2"])


def dl_pool(mu, se2, floor_rel=None):
    """DerSimonian-Laird random-effects mean. Returns (est, se, tau2). `floor_rel`: floor the variances at floor_rel x the median positive variance
    (a unit with variance 0 would otherwise dominate the pool)."""
    mu, se2 = np.asarray(mu, float), np.asarray(se2, float)
    if floor_rel is not None:
        pos = se2[se2 > 1e-12]
        se2 = np.maximum(se2, floor_rel * np.median(pos) if len(pos) else 1e-6)
    se2 = np.maximum(se2, 1e-12)
    w = 1 / se2
    fe = (w * mu).sum() / w.sum()
    Q = (w * (mu - fe) ** 2).sum()
    df = len(mu) - 1
    c = w.sum() - (w ** 2).sum() / w.sum()
    tau2 = max(0.0, (Q - df) / c) if df > 0 and c > 0 else 0.0
    ws = 1 / (se2 + tau2)
    est = (ws * mu).sum() / ws.sum()
    return est, np.sqrt(1 / ws.sum()), tau2


def pooled(T, col="lr", keys=("group", "method", "k"), unit=("bench",)):
    """Per unit (benchmark by default) mean of col over targets, then random-effects pooling across units."""
    T = T[T[col].notna()]
    u = T.groupby(list(keys) + list(unit))[col].agg(["mean", "var", "count"]).reset_index()
    u["se2"] = u["var"].fillna(0) / u["count"]
    rows = []
    for key, g in u.groupby(list(keys)):
        est, se, tau2 = dl_pool(g["mean"], g["se2"])
        rows.append(dict(zip(keys, key), est=est, se=se, lo=est - 1.96 * se, hi=est + 1.96 * se, tau2=tau2,
                         n_units=len(g), n_targets=int(g["count"].sum())))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="/hutian/results_raw")
    ap.add_argument("--hi", default="/hutian/results_hiR/s0")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    nmap = {b: load_bench(b)[2]["n"] for b in BENCHES}
    T, Rk = load_raw(a.raw, a.hi)
    T = add_ratio(T, nmap)
    T[T["mse_srs_cf"] <= 1e-12].groupby(["bench", "group", "k"])["t"].nunique().rename("n_targets_zero_variance").reset_index().to_csv(f"{a.out}/degenerate_targets.csv", index=False)
    T["fold_unit"] = T["bench"] + ":" + T["split"] + ":" + T["fold"].astype(str)
    T["k_over_n"] = T["k"] / T["n"]

    # 1. pooled log MSE ratio vs closed-form SRS (units: benchmark)
    P = pooled(T)
    P["ratio"] = np.exp(P["est"]); P["ratio_lo"] = np.exp(P["lo"]); P["ratio_hi"] = np.exp(P["hi"])
    P["ess_mult"] = 1 / P["ratio"]
    P.to_csv(f"{a.out}/pooled_mse_ratio.csv", index=False)
    # headline pool excludes cells with k/n > 0.25 (pre-registered)
    Th = T[T["k_over_n"] <= 0.25]
    Ph = pooled(Th)
    Ph["ratio"] = np.exp(Ph["est"]); Ph["ratio_lo"] = np.exp(Ph["lo"]); Ph["ratio_hi"] = np.exp(Ph["hi"])
    Ph.to_csv(f"{a.out}/pooled_mse_ratio_headline.csv", index=False)

    # 2. per-benchmark ratio (geometric mean over targets)
    pb = T.groupby(["bench", "group", "method", "k"]).agg(lr=("lr", "mean"), bias=("bias", "mean"), abs_bias=("bias", lambda v: np.abs(v).mean()),
                                                          rmse=("mse", lambda v: np.sqrt(v.mean())), n_targets=("t", "nunique")).reset_index()
    pb["ratio"] = np.exp(pb["lr"])
    pb.to_csv(f"{a.out}/per_bench_mse_ratio.csv", index=False)

    # 3. sanity: design-unbiased cells (mean z^2 of bias over targets should be ~1; mean signed z ~ 0)
    Tz = T.copy()
    Tz["var_mc"] = np.maximum(Tz["mse"] - Tz["bias"] ** 2, 1e-12)
    Tz["z"] = Tz["bias"] / np.sqrt(Tz["var_mc"] / Tz["R"])
    sz = Tz.groupby(["group", "method", "k"]).agg(mean_z=("z", "mean"), mean_z2=("z", lambda v: (v ** 2).mean()), mean_bias=("bias", "mean"),
                                                  mean_abs_bias=("bias", lambda v: np.abs(v).mean()), n=("z", "size")).reset_index()
    sz.to_csv(f"{a.out}/bias_sanity.csv", index=False)

    # 4. bias^2 share of MSE and pooled signed bias by split
    bs = T.groupby(["group", "method", "k"]).agg(bias2_share=("bias2_share", "mean"), mean_bias=("bias", "mean"),
                                                 mean_abs_bias=("bias", lambda v: np.abs(v).mean()),
                                                 frac_worse_than_srs=("lr", lambda v: (v > 0).mean())).reset_index()
    bs.to_csv(f"{a.out}/bias_variance_share.csv", index=False)

    # 5. ranking: per (bench, split, fold, method, k) mean over draws; pooled across (bench, fold) units
    Rg = Rk.groupby(["bench", "split", "fold", "group", "method", "k"])[["spearman", "kendall", "top_overlap"]].agg(["mean", "var", "count"])
    Rg.columns = ["_".join(c) for c in Rg.columns]
    Rg = Rg.reset_index()
    Rg["unit"] = Rg["bench"] + ":" + Rg["split"] + ":" + Rg["fold"].astype(str)
    # pooled over benchmarks (as the MSE pools): per benchmark the mean of its unit means (units = folds of a split group), its variance from the
    # spread of the unit means (single-unit benchmarks: Monte-Carlo variance of the draw mean), floored (zero-variance benchmarks, e.g. overlap = 1 in
    # every draw, would otherwise get infinite weight), then DerSimonian-Laird across benchmarks
    rows = []
    for key, g in Rg.groupby(["group", "method", "k"]):
        row = dict(group=key[0], method=key[1], k=key[2], n_units=len(g))
        for m in ("spearman", "kendall", "top_overlap"):
            ub = rank_bench_units(g, m)
            est, se, tau2 = dl_pool(ub["mean"], ub["se2"], floor_rel=SE2_FLOOR_REL)
            row[m] = est; row[m + "_se"] = se
        row["n_bench"] = g["bench"].nunique()
        rows.append(row)
    pd.DataFrame(rows).to_csv(f"{a.out}/pooled_rank.csv", index=False)
    Rg.to_csv(f"{a.out}/per_split_rank.csv", index=False)

    # 6. detectability per (bench, group, k) for a reference contrast (ney/plain vs closed-form SRS): 1.96*sd/sqrt(T)
    ref = T[T["method"] == "ney/plain"]
    det = ref.groupby(["bench", "group", "k"]).agg(n_targets=("t", "size"), sd_lr=("lr", "std")).reset_index()
    det["ci_halfwidth"] = 1.96 * det["sd_lr"] / np.sqrt(det["n_targets"])      # half-width of a 95% CI for a mean log ratio, independent targets assumed
    det["mde_80"] = 2.8 * det["sd_lr"] / np.sqrt(det["n_targets"])             # minimum detectable log ratio at 80% power, alpha=0.05
    det.to_csv(f"{a.out}/detectability.csv", index=False)
    # 7. method table (id -> design, predictor, estimator, tier, simplification) for the figures / T3
    mt = pd.DataFrame(sorted(T["method"].unique()), columns=["method"])
    mt[["design", "estimator"]] = mt["method"].str.split("/", n=1, expand=True)
    PRED = {"plain": "none", "mb": None}
    def pred_of(e):
        for p_ in ("src", "cal", "irt", "ridge"):
            if e.startswith(p_):
                return p_
        return {"plain": "none", "rslearn": "ridge (sources' coreset outcomes -> accuracy)", "srcmean": "none"}.get(e, "published method")
    mt["predictor"] = mt["estimator"].map(pred_of)
    mt["variant"] = mt["estimator"].map(lambda e: "diff" if e.endswith("-diff") else "model-based" if e.endswith("-mb") else "shrinkage" if e.endswith("-reg") else "cross-fit" if e.endswith("-xf") else "plain/other")
    mt["tier"] = mt["design"].map(lambda d: "published" if d == "pub" else "cross-fit" if d.startswith("cf") else "main")
    mt["shared_or_target_adaptive"] = np.where(mt["design"] == "pub", "published (see simplification)", "shared (source-only design; estimator uses the target's coreset only)")
    SIMPL = dict(anchor="vendored kmedoids version (benchpred), 3 seeds", pirt="own 2PL IRT fit, k-means anchors on item parameters, lambda=k/n; no gpIRT", dopt="vendored double-optimize, 3 seeds",
                 sortsearch="vendored sort-and-search", lasso="LARS path to k nonzeros on source models", pcaproj="simplified PCA projection with ridge", metalite="simplified: IRT-information item selection + GAM; not the full metabench pipeline")
    mt["simplification"] = [SIMPL.get(e.split("/")[-1], "") if d == "pub" else "" for d, e in zip(mt["design"], mt["method"])]
    mt.to_csv(f"{a.out}/method_table.csv", index=False)
    # 8. method_runs.csv (T3): what ran, per (kind, benchmark, split, fold); published methods individually with failure reasons
    from data import make_splits
    rows = []
    for b in BENCHES:
        Yb, nb, _ = load_bench(b)
        for sp in make_splits(b, Yb, nb):
            sn = sp["split"].replace(":", "-")
            for kind, suf, tier, planned in (("core", "", "main", True), ("pub", "__pub", "published", True),
                                             ("cf", "__cf", "cross-fit", sp["split"] == "top" or sp["split"] == "size" or sp["split"].startswith("family:") or (sp["split"] == "random" and sp["fold"] == 0))):
                mp = os.path.join(a.raw, f"{b}__{sn}__{sp['fold']}{suf}__meta.json")
                base = dict(bench=b, split=sp["split"], fold=sp["fold"], tier=tier)
                if os.path.exists(mp):
                    mj = json.load(open(mp))
                    if kind == "pub":
                        for m_ in mj["methods"]:
                            f_ = mj["failures"].get(m_)
                            rows.append(dict(base, method=m_, ran=f_ is None, reason_not_run=("" if f_ is None else str(f_)[:200])))
                    else:
                        rows.append(dict(base, method=kind, ran=True, reason_not_run=""))
                else:
                    rows.append(dict(base, method=kind, ran=False, reason_not_run=("not finished at analysis time" if planned else "not planned for this split")))
    pd.DataFrame(rows).to_csv(f"{a.out}/method_runs.csv", index=False)
    print("tables written", a.out)


if __name__ == "__main__":
    main()
