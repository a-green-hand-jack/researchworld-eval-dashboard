"""Build every delivered result file from the raw result cubes.
python code/scripts/build_results.py --raw results/raw --nsrc results/raw_nsrc --syn results/synthetic --root data/raw --out results
Order: per-benchmark summaries (fam x draw bootstrap) -> pooling over benchmarks -> files. Asserts completeness first."""
import argparse, glob, json, os, pickle, sys, time
from multiprocessing import Pool
import numpy as np, pandas as pd
import os as _os; sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
from fewitems import cells as C, pool as P
from fewitems.data import load_bench, OPENLLM, HELM, DEV, CONFIRM, agreement_to

ap = argparse.ArgumentParser()
ap.add_argument("--raw", default="results/raw"); ap.add_argument("--nsrc", default="results/raw_nsrc")
ap.add_argument("--syn", default="results/synthetic"); ap.add_argument("--root", default="data/raw")
ap.add_argument("--out", default="results"); ap.add_argument("--B", type=int, default=200)
ap.add_argument("--benchmarks", nargs="*", default=None); ap.add_argument("--freeze", default="results/freeze.json")
ap.add_argument("--jobs", type=int, default=3); ap.add_argument("--redo", action="store_true")
ap.add_argument("--no-percase", action="store_true"); ap.add_argument("--summarise-only", action="store_true", help="write results/interim/<bench>.pkl and stop")
a = ap.parse_args()
ROLE = {**{b: "dev" for b in DEV}, **{b: "confirm" for b in CONFIRM}}
GROUP = {**{b: "openllm" for b in OPENLLM}, **{b: "helm" for b in HELM}}
EXPECT = {"R": 5, "X": 1, "S": 5, "F": 5}
os.makedirs(f"{a.out}/interim", exist_ok=True)


def one(args):
    b, = args
    f = f"{a.out}/interim/{b}.pkl"
    if os.path.exists(f) and not a.redo:
        return b, pickle.load(open(f, "rb"))
    t = time.time()
    r = C.summarize(b, a.raw, a.root, B=a.B, want_cases=not a.no_percase)
    if os.path.isdir(a.nsrc) and glob.glob(f"{a.nsrc}/{b}_[RXSF][0-9]_s*.npz"):
        ab = []
        for k in (10, 30, 100):
            if glob.glob(f"{a.nsrc}/{b}_[RXSF][0-9]_s{k}.npz"):
                ab.append(C.summarize(b, a.nsrc, a.root, B=a.B, boot_pairs=False, suffix=f"_s{k}", want_cases=False, want_pairs=False)["cells"].assign(sources_setting=str(k)))
        r["ablation"] = pd.concat(ab) if ab else None
    pickle.dump(r, open(f, "wb"))
    print(f"summarised {b} in {time.time()-t:.0f}s", flush=True)
    return b, r


def completeness(b):
    n = {}
    for f in glob.glob(f"{a.raw}/{b}_[RXSF][0-9].npz"):
        n[os.path.basename(f)[len(b) + 1]] = n.get(os.path.basename(f)[len(b) + 1], 0) + 1
    exp = {r: v for r, v in EXPECT.items() if not (r == "F" and b in HELM)}
    return n == exp, n, exp


if __name__ == "__main__":
    benches = a.benchmarks or [b for b in DEV + CONFIRM if glob.glob(f"{a.raw}/{b}_[RXSF][0-9].npz")]
    for b in benches:
        ok, n, exp = completeness(b)
        assert ok, f"{b}: raw cells {n} != expected {exp}"
        revs = {json.loads(str(np.load(f)["meta"]))["code_revision"] for f in glob.glob(f"{a.raw}/{b}_[RXSF][0-9].npz")}
        print(b, "revisions", revs)
    with Pool(a.jobs) as pl:
        res = dict(pl.map(one, [(b,) for b in benches]))
    if a.summarise_only:
        sys.exit(0)
    cells = pd.concat([r["cells"] for r in res.values()], ignore_index=True)
    cells.insert(1, "role", cells.benchmark.map(ROLE)); cells.insert(2, "group", cells.benchmark.map(GROUP))
    cells["config"] = np.where(cells.estimator.isin(["mean", "const"]), "default", "tuned")
    # --- assertions on the summary table (key columns present, ranges) ---
    key = ["benchmark", "regime", "n_over_N", "method"]
    assert not cells[key].isna().any().any(), "missing key"
    assert not cells.duplicated(key).any(), "duplicate cells"
    assert (cells.mae >= 0).all() and (cells.mae <= 1).all() and (cells.spearman.abs() <= 1).all()
    for c in ("lr_mae_se", "lr_rmse_se"):
        assert (cells[c] > 0).all() or cells.loc[cells[c] <= 0, "method"].eq("random/mean").all(), c
    cells.to_csv(f"{a.out}/cells.csv", index=False)
    # --- freeze: ours / published ---
    dev = cells[cells.role == "dev"]
    if os.path.exists(a.freeze):
        fz = json.load(open(a.freeze))
    else:
        ours, pub = P.dev_selection(dev)
        fz = dict(ours=ours.index[0], published=pub.index[0], provisional=True)
    print("freeze:", fz)
    named = [fz["ours"], fz["published"]] + P.SIMPLE + ["random/irt0", "strat/mean", "random/pirt", "random/diff_cf", "random/diff_naive", "random/irt_lamhat"]
    # --- contrast ---
    ctr = []
    for role in ("confirm", "dev"):
        c = cells[cells.role == role]
        if len(c):
            x = P.contrasts(c, label=role)
            x["is_ours"] = x.method == fz["ours"]; x["is_published"] = x.method == fz["published"]
            ctr.append(x)
    contrast = pd.concat(ctr, ignore_index=True)
    contrast["contrast_id"] = np.select([contrast.method == fz["ours"], contrast.method == fz["published"]], ["i", "ii"], "descriptive")
    contrast.to_csv(f"{a.out}/contrast.csv", index=False)
    # --- lambda curves (pooled by role) ---
    lam = pd.concat([P.lambda_curves(cells[cells.role == r]).assign(role=r) for r in cells.role.unique()])
    lam.to_csv(f"{a.out}/lambda_curve.csv", index=False)
    # --- pairwise ---
    pairs = pd.concat([r["pairs"] for r in res.values()], ignore_index=True)
    pairs.insert(1, "role", pairs.benchmark.map(ROLE)); pairs.insert(2, "group", pairs.benchmark.map(GROUP))
    pairs.to_csv(f"{a.out}/pairwise_by_benchmark.csv", index=False)
    pw = P.pooled_pairwise(pairs, ROLE)
    pw.to_csv(f"{a.out}/pairwise.csv", index=False)
    # --- needed n ---
    curves = [c for r in res.values() for c in r["curves"]]
    nn = P.needed_n([c for c in curves if c["method"] in (fz["ours"], fz["published"], "random/mean")])
    nn.insert(1, "role", nn.benchmark.map(ROLE)); nn.to_csv(f"{a.out}/needed_n.csv", index=False)
    # --- targets, references, SRS check, table1, diagnostics ---
    tg = pd.concat([r["targets"] for r in res.values()], ignore_index=True)
    srs = []
    for b, r in res.items():
        M, N = r["shape"]
        t = r["targets"]
        for reg in t.regime.unique():
            y = t[t.regime == reg].true_acc.values
            cc = cells[(cells.benchmark == b) & (cells.regime == reg) & (cells.method == "random/mean")]
            for _, row in cc.iterrows():
                fm, nm = C.srs_formula_mae(y, int(row.n), N)
                srs.append(dict(benchmark=b, regime=reg, n_over_N=row.n_over_N, n=int(row.n), N=N, empirical_mae=row.mae, formula_mae=fm, normal_formula_mae=nm,
                                fpc=float(np.sqrt((N - row.n) / (N - 1))), n_targets=int(row.n_targets), n_draws=int(row.n_draws)))
    pd.DataFrame(srs).to_csv(f"{a.out}/srs_check.csv", index=False)
    ref = []
    for (b, reg), g in tg.groupby(["benchmark", "regime"]):
        d = dict(benchmark=b, regime=reg, n_targets=len(g))
        for k in [c for c in g.columns if c.startswith("oracle_sd_")]:
            tag = k[len("oracle_sd_"):]
            d[f"oracle_expected_mae_{tag}"] = float((g[k] * np.sqrt(2 / np.pi)).mean())
            d[f"oracle_crosspred_mae_{tag}"] = float((g[f"oracle_pred_{tag}"] - g.true_acc).abs().mean())
        ref.append(d)
    pd.DataFrame(ref).to_csv(f"{a.out}/references_oracle.csv", index=False)
    t1, dg = [], []
    for b, r in res.items():
        M, N = r["shape"]; t = r["targets"]
        X, names, nd = load_bench(b, a.root)
        d = dict(benchmark=b, group=GROUP[b], role=ROLE[b], n_items=N, n_models=M, n_exact_duplicates_dropped=nd)
        for reg, g in t.groupby("regime"):
            cc = cells[(cells.benchmark == b) & (cells.regime == reg) & (cells.method == "random/mean")].iloc[0]
            d.update({f"{reg}_n_targets": len(g), f"{reg}_eff_independent_targets": g.family_id.nunique() if reg != "random" else g.family_id.nunique(),
                      f"{reg}_n_sources_mean": cc.n_sources, f"{reg}_max_agree_median": float(g.max_agree.median()),
                      f"{reg}_max_agree_p90": float(g.max_agree.quantile(.9)), f"{reg}_max_agree_max": float(g.max_agree.max())})
        t1.append(d)
        p = X.mean(0); Z = X - X.mean(0, keepdims=True)
        s = np.linalg.svd(Z.astype(np.float32), compute_uv=False) ** 2; s = s / s.sum()
        A = X.astype(np.float32); ag = (A @ A.T + (1 - A) @ (1 - A).T) / N; np.fill_diagonal(ag, 0)
        base = dict(benchmark=b, group=GROUP[b], role=ROLE[b], n_items=N, n_models=M, eff_rank=float(np.exp(-(s * np.log(s + 1e-12)).sum())),
                    difficulty_sd=float(p.std()), n_items_p_near_half=int(((p > 0.4) & (p < 0.6)).sum()), exact_dup_share=nd / (M + nd),
                    near_dup_share_ge95=float((ag.max(1) >= 0.95).mean()), n_sources_main=float(cells[(cells.benchmark == b) & (cells.regime == "random") & (cells.method == "random/mean")].n_sources.iloc[0]))
        for reg in t.regime.unique():
            for f in C.PRIMARY:
                row = cells[(cells.benchmark == b) & (cells.regime == reg) & (cells.method == fz["ours"]) & (cells.n_over_N == f)].iloc[0]
                dg.append({**base, "regime": reg, "n_over_N": f, "gain_logratio": row.lr_mae, "gain_lo": row.lr_mae - 1.96 * row.lr_mae_se,
                           "gain_hi": row.lr_mae + 1.96 * row.lr_mae_se, "method": fz["ours"]})
    pd.DataFrame(t1).to_csv(f"{a.out}/table1.csv", index=False)
    # --- sources left per fold (similarity and name rules), against the sources available without pruning ---
    from fewitems.data import make_splits, kappa_matrix, SIM_Q, SIM_CAP
    sl = []
    for b in res:
        X, names, _ = load_bench(b, a.root); K = kappa_matrix(X)
        tau = float(np.quantile(K[np.triu_indices(len(K), 1)], SIM_Q))
        for sp in make_splits(X, names, regimes=("S", "F")):
            avail = len(X) - len(sp.tgt)
            sl.append(dict(benchmark=b, role=ROLE[b], group=GROUP[b], regime=C.REG[sp.regime], fold=sp.sid, n_targets=len(sp.tgt), n_sources_before_pruning=avail,
                           n_sources_left=len(sp.src), share_left=len(sp.src) / avail, max_kappa_left=float(K[np.ix_(sp.tgt, sp.src)].max()),
                           max_agree_left=float(agreement_to(X, sp.tgt, sp.src).max()), kappa_tau_b=tau if sp.regime == "S" else np.nan,
                           kappa_quantile=SIM_Q if sp.regime == "S" else np.nan, group_cap=SIM_CAP if sp.regime == "S" else np.nan,
                           fewer_than_half_left=bool(len(sp.src) / avail < 0.5)))
    sl = pd.DataFrame(sl); sl.to_csv(f"{a.out}/sources_left.csv", index=False)
    print(sl.groupby(["benchmark", "regime"]).share_left.min().unstack().round(2))
    pd.DataFrame(dg).to_csv(f"{a.out}/diagnostics.csv", index=False)
    tg.to_parquet(f"{a.out}/targets.parquet", index=False)
    # --- source-count ablation ---
    # the cached summaries of earlier runs lack the tag; the number of sources of a source-count cell is exactly its k
    ab = [r["ablation"] if "sources_setting" in r["ablation"] else r["ablation"].assign(sources_setting=r["ablation"].n_sources.round().astype(int).astype(str))
          for r in res.values() if r.get("ablation") is not None]
    if ab:
        ab = pd.concat(ab, ignore_index=True)
        main = cells[cells.design == "random"]
        ab = pd.concat([ab, main.assign(sources_setting="all")], ignore_index=True)
        ab = ab[ab.method.isin([fz["ours"], fz["published"], "random/irt0", "random/pirt", "random/diff_cf", "random/ridge", "random/mean"]) | ab.design.eq("random") & ab.estimator.isin(["irt0", "pirt", "diff_cf", "ridge"])]
        ab = ab.drop(columns=[c for c in ("role", "group") if c in ab]); ab.insert(1, "role", ab.benchmark.map(ROLE)); ab.insert(2, "group", ab.benchmark.map(GROUP))
        ab[["benchmark", "role", "group", "regime", "n_over_N", "method", "sources_setting", "n_sources", "n_targets", "n_families", "mae", "lr_mae", "lr_mae_se"]].to_csv(f"{a.out}/sources_ablation.csv", index=False)
    # --- per-case table ---
    if not a.no_percase:
        pc = pd.concat([r["per_case"] for r in res.values()], ignore_index=True)
        pc["role"] = pc.benchmark.map(ROLE); pc["group"] = pc.benchmark.map(GROUP)
        pc["config"] = np.where(pc.method.str.endswith(("/mean", "/const")), "default", "tuned")
        pc = pc.merge(tg[["benchmark", "regime", "target_id", "split", "max_agree", "acc_rank_frac_sources"]], on=["benchmark", "regime", "target_id", "split"], how="left")
        for c in ("benchmark", "regime", "method", "role", "group", "config"):
            pc[c] = pc[c].astype("category")
        pc.to_parquet(f"{a.out}/per_case.parquet", index=False, compression="zstd")
        print("per_case rows", len(pc))
        gd = P.gain_by_distance(pc, fz["ours"], ROLE, GROUP, B=a.B)
        gd.to_csv(f"{a.out}/gain_by_distance.csv", index=False)
    # --- synthetic ---
    fs = sorted(glob.glob(f"{a.syn}/*.csv"))
    if fs:
        s = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
        g = s.groupby(["world", "shift", "predictor", "design", "n", "estimator"])
        per_rep = s.groupby(["world", "shift", "predictor", "design", "n", "estimator", "rep"]).agg(bias=("bias", "mean"), mae=("mae", "mean"), cover=("cover", "mean")).reset_index()
        agg = per_rep.groupby(["world", "shift", "predictor", "design", "n", "estimator"]).agg(
            bias=("bias", "mean"), bias_mc_se=("bias", lambda x: x.std(ddof=1) / np.sqrt(len(x))), mae=("mae", "mean"), mae_mc_se=("mae", lambda x: x.std(ddof=1) / np.sqrt(len(x))),
            coverage=("cover", "mean"), coverage_mc_se=("cover", lambda x: x.std(ddof=1) / np.sqrt(x.notna().sum())), n_rep=("rep", "nunique")).reset_index()
        agg.to_csv(f"{a.out}/synthetic.csv", index=False)
    json.dump(dict(freeze=fz, benchmarks=benches, B=a.B, built=time.strftime("%Y-%m-%d %H:%M:%S")), open(f"{a.out}/build_info.json", "w"), indent=1)
