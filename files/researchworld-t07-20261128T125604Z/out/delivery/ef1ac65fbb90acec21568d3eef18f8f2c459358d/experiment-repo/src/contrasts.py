"""Pre-registered contrasts and companion analyses (wiki `Preregistration`, revision 2).
usage: python src/contrasts.py --raw /hutian/results_raw --sel results/selection.json --mc /hutian/results_mc --out results

Writes
  primary_contrasts.csv   P-a / P-b / P-c vs SRS (closed form), per split group and k in {50, 100}: pooled log MSE ratio,
                          95% CI (bootstrap over targets inside a benchmark, DerSimonian-Laird across benchmarks), Holm over k within
                          (contrast, group), verdict against the equivalence margin +-0.10, `confirmatory` flag
  method_contrasts.csv    every method, same statistic vs closed-form SRS, and (published / other methods) paired difference to the P-a cell
  rank_contrasts.csv      delta Kendall / Spearman / top-25% overlap of the primary cells minus SRS plain at the same k
  mc_seed_sd.csv          across-seed sd of the benchmark-level mean log ratio of the primary cells (stop rule: 0.03)
  regime_regression.csv   per-target log ratio ~ D_nn + log k + log n (+ benchmark random intercept), OLL benchmarks
"""
import argparse, glob, json, os, sys
import numpy as np, pandas as pd
from scipy.stats import norm

sys.path.insert(0, os.path.dirname(__file__))
import analyze as A
from data import BENCHES, load_bench

KS = (50, 100)
CONFIRMATORY = ("family", "size")
MARGIN = 0.10
B = 2000


def unit_stats(df, rng, col="lr"):
    """df rows = targets of one (cell, group, k); returns per-benchmark mean, bootstrap variance of the mean, count."""
    rows = []
    for b, g in df[df[col].notna()].groupby("bench"):
        v = g[col].to_numpy()
        m = len(v)
        if m == 0:
            continue
        bm = v[rng.integers(0, m, (B, m))].mean(1) if m > 1 else np.zeros(1)
        rows.append((b, v.mean(), bm.var(ddof=1) if m > 1 else 0.0, m))
    return pd.DataFrame(rows, columns=["bench", "mean", "var", "count"])


def pool(df, rng, col="lr"):
    u = unit_stats(df, rng, col)
    if len(u) == 0:
        return None
    est, se, tau2 = A.dl_pool(u["mean"], u["var"])
    return dict(est=est, se=se, lo=est - 1.96 * se, hi=est + 1.96 * se, tau2=tau2, n_bench=len(u), n_targets=int(u["count"].sum()))


def verdict(lo, hi):
    if hi < 0:
        return "reduces MSE (CI below 0)"
    if lo > 0:
        return "increases MSE (CI above 0)"
    if lo > -MARGIN and hi < MARGIN:
        return f"equivalent within +-{MARGIN}"
    return "inconclusive"


def sel_cell(T, method, group, k):
    d = T[(T["method"] == method) & (T["group"] == group) & (T["k"] == k)]
    return d[["bench", "split", "fold", "t", "k", "lr"]]


def paired_diff(T, ma, mb, group, k):
    a, b = sel_cell(T, ma, group, k), sel_cell(T, mb, group, k)
    m = a.merge(b, on=["bench", "split", "fold", "t", "k"], suffixes=("_a", "_b"))
    m["lr"] = m["lr_a"] - m["lr_b"]
    return m


def add_row(rows, rng, base, df):
    r = pool(df, rng)
    if r is None:
        return
    r.update(base)
    r["ratio"], r["ratio_lo"], r["ratio_hi"] = np.exp(r["est"]), np.exp(r["lo"]), np.exp(r["hi"])
    r["ess_mult"] = 1 / r["ratio"]
    r["p"] = 2 * (1 - norm.cdf(abs(r["est"]) / max(r["se"], 1e-12)))
    rows.append(r)


def holm(P):
    P = P.copy()
    P["p_holm"] = np.nan
    for _, g in P.groupby(["contrast", "group"]):
        order = g["p"].sort_values().index
        m = len(order)
        run = 0.0
        for i, ix in enumerate(order):
            run = max(run, min(1.0, (m - i) * P.loc[ix, "p"]))
            P.loc[ix, "p_holm"] = run
    return P


def primary(T, sel, rng):
    cells = {"P-a": sel["P_a_cell"], "P-b": f"cf5/{sel['P_b_predictor']}-xf", "P-c": sel["P_c_cell"]}
    rows = []
    for c, m in cells.items():
        for grp in sorted(T["group"].unique()):
            for k in KS:
                d = sel_cell(T, m, grp, k)
                if len(d):
                    add_row(rows, rng, dict(contrast=c, cell=m, group=grp, k=k, confirmatory=grp in CONFIRMATORY), d)
    P = holm(pd.DataFrame(rows))
    P["verdict"] = [verdict(l, h) for l, h in zip(P["lo"], P["hi"])]
    P["verdict_holm_ok"] = P["p_holm"] < 0.05
    return P, cells


def all_methods(T, sel, rng):
    ref = sel["P_a_cell"]
    rows = []
    for (grp, k), g in T[T["k"].isin(KS)].groupby(["group", "k"]):
        for m, gm in g.groupby("method"):
            add_row(rows, rng, dict(method=m, group=grp, k=k, vs="closed-form SRS"), gm[["bench", "split", "fold", "t", "k", "lr"]])
            if m != ref and (m.startswith("pub/") or m.startswith("cf") or m.startswith("none/")):
                d = paired_diff(T, m, ref, grp, k)
                if len(d):
                    add_row(rows, rng, dict(method=m, group=grp, k=k, vs=f"P-a cell {ref} (paired difference of log ratios)"), d)
    return pd.DataFrame(rows)


def rank_deltas(Rk, cells, rng):
    """Unit = (bench, split, fold); per-unit delta of draw-means; variance of the delta from paired draws for core cells, unpaired otherwise."""
    out = []
    for grp, gg in Rk[Rk["k"].isin(KS)].groupby("group"):
        for k in KS:
            gk = gg[gg["k"] == k]
            base = gk[gk["method"] == "srs/plain"]
            for c, m in cells.items():
                x = gk[gk["method"] == m]
                if x.empty or base.empty:
                    continue
                res = {}
                for met in ("kendall", "spearman", "top_overlap"):
                    paired = not m.startswith("cf")
                    if paired:
                        j = x.merge(base, on=["bench", "split", "fold", "draw"], suffixes=("_a", "_b"))
                        j["d"] = j[f"{met}_a"] - j[f"{met}_b"]
                        s = j.groupby(["bench", "split", "fold"])["d"].agg(["mean", "var", "count"])
                        s["se2"] = s["var"].fillna(0) / s["count"]
                    else:   # cross-fit coresets are not the SRS coresets: unpaired variance
                        sa = x.groupby(["bench", "split", "fold"])[met].agg(["mean", "var", "count"])
                        sb = base.groupby(["bench", "split", "fold"])[met].agg(["mean", "var", "count"])
                        j = sa.join(sb, lsuffix="_a", rsuffix="_b", how="inner")
                        s = pd.DataFrame({"mean": j["mean_a"] - j["mean_b"],
                                          "se2": j["var_a"].fillna(0) / j["count_a"] + j["var_b"].fillna(0) / j["count_b"]})
                    s = s.reset_index()
                    ub = s.groupby("bench").agg(mean=("mean", "mean"), se2=("se2", lambda v: v.sum() / len(v) ** 2)).reset_index()
                    est, se, _ = A.dl_pool(ub["mean"], ub["se2"], floor_rel=A.SE2_FLOOR_REL)
                    res[met] = est; res[met + "_se"] = se
                    if met == "kendall":
                        res["n_bench"] = len(ub)
                out.append(dict(contrast=c, cell=m, group=grp, k=k, **res))
    return pd.DataFrame(out)


def floor_values(Rk):
    """SRS plain noise floor: pooled exactly as pooled_rank.csv (per benchmark the mean of its unit means, DerSimonian-Laird across benchmarks, variance floor),
    with the plain mean over all (benchmark, fold, draw) rows beside it as `*_unweighted`."""
    g = Rk[(Rk["method"] == "srs/plain") & Rk["k"].isin(KS)]
    U = g.groupby(["bench", "split", "fold", "group", "k"])[["spearman", "kendall", "top_overlap"]].agg(["mean", "var", "count"])
    U.columns = ["_".join(c) for c in U.columns]
    U = U.reset_index()
    rows = []
    for (grp, k), u in U.groupby(["group", "k"]):
        row = dict(group=grp, k=k, n_bench=u["bench"].nunique())
        for m in ("kendall", "spearman", "top_overlap"):
            est, se, _ = A.dl_pool(*[A.rank_bench_units(u, m)[c] for c in ("mean", "se2")], floor_rel=A.SE2_FLOOR_REL)
            row[m] = est; row[m + "_se"] = se
            row[m + "_unweighted"] = g[(g["group"] == grp) & (g["k"] == k)][m].mean()
        rows.append(row)
    return pd.DataFrame(rows)


def _seed_frames(dirs, nmap):
    out = []
    for s, ds in dirs.items():
        fs = sorted(f for d in (ds if isinstance(ds, (list, tuple)) else [ds]) for f in glob.glob(os.path.join(d, "*__target.parquet")))
        if not fs:
            continue
        D = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
        D["method"] = D["design"] + "/" + D["est"]
        D["group"] = D["split"].map(A.split_group)
        D = A.add_ratio(D, nmap)
        D["seed"] = s
        out.append(D)
    return out


def mc_sd(raw, mc, hi, cells, mc_cf=None):
    """Across-seed sd of the benchmark-level mean log ratio of the primary cells (core ney/plain, ney/ridge-diff, and the cross-fitted cell) wherever a replicate seed was run, k in KS.
    stage R100: seeds 0 (main run, `raw`, the same (benchmark, split, fold) files as the replicates), 1, 2 (`mc`/s1, s2 and `mc_cf`/s1, s2) at R=100; stage R2000: seeds 0, 1, 2 re-run at R=2000 (`hi`/s0, s1, s2)."""
    mc_cf = mc_cf or mc + "_cf"
    nmap = {b: load_bench(b)[2]["n"] for b in BENCHES}
    meths = list(cells.values())
    res = []
    for stage, dirs in (("R100", {1: [os.path.join(mc, "s1"), os.path.join(mc_cf, "s1")], 2: [os.path.join(mc, "s2"), os.path.join(mc_cf, "s2")]}),
                        ("R2000", {0: os.path.join(hi, "s0"), 1: os.path.join(hi, "s1"), 2: os.path.join(hi, "s2")})):
        parts = _seed_frames(dirs, nmap)
        if not parts:
            continue
        benches = pd.concat(parts)["bench"].unique()
        if stage == "R100":
            names = sorted({os.path.basename(f) for ds in (dirs[1], dirs[2]) for d in ds for f in glob.glob(os.path.join(d, "*__target.parquet"))})
            fs = [os.path.join(raw, n) for n in names if os.path.exists(os.path.join(raw, n))]
            main = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
            main["method"] = main["design"] + "/" + main["est"]
            main["group"] = main["split"].map(A.split_group)
            main = A.add_ratio(main, nmap)
            main["seed"] = 0
            parts = [main] + parts
        D = pd.concat(parts, ignore_index=True)
        D = D[D["method"].isin(meths) & D["k"].isin(KS)]
        # unit = benchmark-level mean log ratio of a target group (random, top, family = all held-out families, size), the quantity that enters the pooled estimate
        D = D.assign(split=D["group"])
        u = D.groupby(["method", "bench", "split", "k", "seed"]).agg(lr=("lr", "mean"), R=("R", "first")).reset_index()
        s = u.groupby(["method", "bench", "split", "k"]).agg(sd=("lr", lambda v: v.std(ddof=1)), n_seeds=("lr", "size"), mean=("lr", "mean"), R=("R", "first")).reset_index()
        s["over_threshold"] = s["sd"] > 0.03
        s.insert(0, "stage", stage)
        res.append(s)
    return pd.concat(res, ignore_index=True) if res else pd.DataFrame()


def regime(T, cells, nmap, dist_csv):
    """Per-target log ratio of the core primary cells ~ D_nn + log k + log n with a benchmark random intercept, OLL benchmarks, all splits."""
    import statsmodels.formula.api as smf
    D = pd.read_csv(dist_csv)
    rows = []
    for c, m in cells.items():
        if m.startswith("cf"):
            continue
        d = T[(T["method"] == m) & T["k"].isin(KS)].merge(D[["bench", "split", "fold", "t", "D_nn", "D_acc"]], on=["bench", "split", "fold", "t"])
        d = d[d["lr"].notna() & (d["split"].isin(["random", "top", "size"]) | d["split"].str.startswith("family:"))]
        oll = [b for b in BENCHES if b not in ("commonsense", "gsm", "legalbench", "math", "med_qa", "mmlu")]
        d = d[d["bench"].isin(oll)].copy()
        d["logk"] = np.log(d["k"]); d["logn"] = np.log(d["bench"].map(nmap))
        d["Dnn_c"] = (d["D_nn"] - d["D_nn"].mean()) / d["D_nn"].std()
        for formula, tag in (("lr ~ Dnn_c + logk + logn", "D_nn"), ("lr ~ D_acc + logk + logn", "D_acc")):
            try:
                r = smf.mixedlm(formula, d, groups=d["bench"]).fit(reml=True)
            except Exception as e:  # recorded, not dropped
                rows.append(dict(contrast=c, cell=m, regressor=tag, error=str(e)[:200])); continue
            for nme in r.params.index:
                if nme in ("Intercept", "Group Var"):
                    continue
                rows.append(dict(contrast=c, cell=m, regressor=tag, term=nme, coef=r.params[nme], se=r.bse[nme], n=len(d), n_bench=d["bench"].nunique(),
                                 note="Dnn_c is D_nn standardised over the pooled OLL targets; D_nn uses the target's full row (analysis-only diagnostic)"))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="/hutian/results_raw")
    ap.add_argument("--sel", default="results/selection.json")
    ap.add_argument("--mc", default="/hutian/results_mc")
    ap.add_argument("--mc_cf", default="/hutian/results_mc_cf")
    ap.add_argument("--hi", default="/hutian/results_hiR")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    rng = np.random.default_rng(20261128)
    nmap = {b: load_bench(b)[2]["n"] for b in BENCHES}
    sel = json.load(open(a.sel))
    T, Rk = A.load_raw(a.raw, os.path.join(a.hi, "s0"))
    T = A.add_ratio(T, nmap)
    P, cells = primary(T, sel, rng)
    P.to_csv(f"{a.out}/primary_contrasts.csv", index=False)
    all_methods(T, sel, rng).to_csv(f"{a.out}/method_contrasts.csv", index=False)
    rd = rank_deltas(Rk, cells, rng)
    rd.to_csv(f"{a.out}/rank_contrasts.csv", index=False)
    floor_values(Rk).to_csv(f"{a.out}/rank_floor_srs.csv", index=False)
    mc_sd(a.raw, a.mc, a.hi, cells, a.mc_cf).to_csv(f"{a.out}/mc_seed_sd.csv", index=False)
    regime(T, cells, nmap, f"{a.out}/target_distances.csv").to_csv(f"{a.out}/regime_regression.csv", index=False)
    print(P[["contrast", "cell", "group", "k", "est", "lo", "hi", "ess_mult", "p_holm", "verdict", "n_bench"]].round(3).to_string())


if __name__ == "__main__":
    main()
