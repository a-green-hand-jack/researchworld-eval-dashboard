"""Builds the result tables the figures/tables read (schema: SCHEMA.md of figtab-repo) from the raw per-case results.
Everything here is a function of files under results/ (outer, outer_refs, benchpred_*, inner, outer_grid, ceilings, ranking,
data); nothing is estimated by hand.  Output: results/tables/*.parquet (+ not_run.csv).  `run_id` = git commit of the code."""
import sys, os, json, glob, subprocess, re
sys.path.insert(0, "src")
import numpy as np, pandas as pd, joblib
from bpexp import data, configs, stats

B_BOOT = int(os.environ.get("B_BOOT", 10000))
OUT = os.environ.get("OUT", "results/tables"); os.makedirs(OUT, exist_ok=True)
RUN = subprocess.check_output(["git", "rev-parse", "--short=12", "HEAD"]).decode().strip()
LOG95 = np.log(0.95)
HELM_LOWPOWER = set(data.HELM)
SPLITNAME = {"extrapolation": "extrap", "interpolation": "interp"}
OURS = {  # method -> (config label, tuned_by)
    "random": ("random_mean", "default"), "primary": ("primary", "pseudo_frontier"), "source_only": ("source_only_arm", "pseudo_frontier"),
    "uniform": ("uniform_comparator", "pseudo_frontier"), "prop_strat": ("proportional_stratified", "default"),
    "aipw_pub": ("aipw_published_form", "default"), "rasch": ("rasch_uniform", "default"), "diff_shift": ("difficulty_shift_uniform", "default"),
    "prop_strat_post": ("prop_stratified_post", "default"),
    "aipw_bpcode": ("benchpred_aipw_code_on_our_draws", "default"), "aipw_eq3": ("aipw_paper_eq3_insample_ridge", "default")}
PAIRED_VS_BP = ("primary", "source_only", "uniform_tuned", "prop_strat", "aipw_pub")   # methods compared head-to-head with each benchpred method
METHOD_ALIAS = {"uniform": "uniform_tuned"}
BP_NAMES = {"random_sampling": "bp_random", "aipw": "bp_aipw", "random_sampling_and_learn": "bp_random_ridge", "lasso": "bp_lasso",
            "anchor_points_weighted": "bp_anchor_weighted", "anchor_points_predictor": "bp_anchor_predictor", "sort_search_sum": "bp_sort_search_sum",
            "sort_search_recursive_sum": "bp_sort_search_recursive", "pca": "bp_pca", "double_optimize": "bp_double_optimize",
            "random_search_and_learn": "bp_random_search_learn", "pirt": "bp_pirt", "gpirt": "bp_gpirt", "metabench": "bp_metabench"}


def split_label(f):
    """file name -> (benchmark, variant, split label, n)"""
    m = re.match(r"(.+?)(_dedup)?_(extrapolation|interpolation\d*|extrap_c\d+(?:_k\d+)?)_n(\d+)\.npz$", os.path.basename(f))
    b, dd, sp, n = m.group(1), bool(m.group(2)), m.group(3), int(m.group(4))
    sp = "interp" if sp.startswith("interpolation") else SPLITNAME.get(sp, sp)
    return b, dd, sp, n


# ------------------------------------------------------------------------------------------------ per_target
def ours_rows():
    rows = []
    for d in ("outer", "outer_refs", "outer_bpcode"):
        for f in sorted(glob.glob(f"results/{d}/*.npz")):
            b, dd, sp, n = split_label(f)
            z = np.load(f, allow_pickle=True)
            Y, _ = data.load(b, dd)
            N = Y.shape[1]
            truth = z["truth"]; models = [str(m) for m in z["models"]]
            
            rex = configs.random_rmse_analytic(truth, N, n)
            fo = f.replace("outer_refs", "outer").replace("outer_bpcode", "outer")
            zo = np.load(fo, allow_pickle=True)
            rnd = zo["random/rmse"]
            S_acc_sd = float(Y.mean(1)[zo["sources"]].std())
            if d == "outer":                                  # zero-item baselines: a constant per split, no draws (flat in n)
                accS = Y.mean(1)[z["sources"]]
                for name, cfgname, const in (("no_run_source_mean", "mean_source_accuracy", float(accS.mean())),):
                    err = const - truth
                    ne = configs.n_eff(err ** 2, truth, N)
                    for t in range(len(truth)):
                        rows.append(dict(
                            benchmark=b, split=sp, n=n, dedup=dd, method=name, config=cfgname, tuned_by="none", config_json=json.dumps(dict(constant=const)),
                            tix=t, target=models[t], family=data.family(models[t]), true_acc=float(truth[t]),
                            best_source_acc=float(z["best_src"]) if "best_src" in z.files else np.nan,
                            rmse=float(abs(err[t])), mae=float(abs(err[t])), bias=float(err[t]), n_draws=1,
                            rmse_random=float(rnd[t]), rmse_random_exact=float(rex[t]), cover95=np.nan, ci_kind="", ci_halfwidth=np.nan,
                            n_eff=float(ne[t]), n_eff_status="ok" if 1 <= ne[t] <= 0.9 * N else ("below_range" if ne[t] < 1 else "edge"),
                            N_items=N, source_sd=S_acc_sd, harness="ours", run_id=RUN))
            for k in OURS:
                if f"{k}/rmse" not in z.files:
                    continue
                rm = z[f"{k}/rmse"]
                ne = configs.n_eff(rm ** 2, truth, N)
                for t in range(len(truth)):
                    rows.append(dict(
                        benchmark=b, split=sp, n=n, dedup=dd, method=METHOD_ALIAS.get(k, k), config=OURS[k][0], tuned_by=OURS[k][1],
                        config_json=str(z[f"{k}/cfg"]), tix=t, target=models[t], family=data.family(models[t]), true_acc=float(truth[t]),
                        best_source_acc=float(z["best_src"]) if "best_src" in z.files else np.nan,
                        rmse=float(rm[t]), mae=float(z[f"{k}/mae"][t]), bias=float(z[f"{k}/bias"][t]), n_draws=int(z[f"{k}/est"].shape[1]),
                        rmse_random=float(rnd[t]) if rnd is not None else np.nan, rmse_random_exact=float(rex[t]),
                        cover95=float(z[f"{k}/cov"][t]) if f"{k}/cov" in z.files else np.nan, ci_kind="wald" if f"{k}/cov" in z.files else "",
                        ci_halfwidth=float(z[f"{k}/width"][t] / 2) if f"{k}/width" in z.files else np.nan,
                        n_eff=float(ne[t]), n_eff_status="ok" if 1 <= ne[t] <= 0.9 * N else ("below_range" if ne[t] < 1 else "edge"),
                        N_items=N, source_sd=S_acc_sd, harness="ours", run_id=RUN))
    return rows


CEIL = {"ability_primary_design": "oracle_ability_on_primary_design", "info_primary_design": "oracle_info_on_primary_design",
        "ability_srs": "oracle_ability_srs", "info_srs": "oracle_info_srs"}


def ceiling_rows():
    """Oracle ceilings (full-row predictors; evaluation only).  Same draws as the confirmatory outer run (common random numbers)."""
    rows = []
    for f in sorted(glob.glob("results/ceilings/*_n*.npz")):
        m = re.match(r"(.+)_n(\d+)\.npz", os.path.basename(f)); b, n = m.group(1), int(m.group(2))
        z = np.load(f, allow_pickle=True); zo = np.load(f"results/outer/{b}_extrapolation_n{n}.npz", allow_pickle=True)
        Y, _ = data.load(b); N = Y.shape[1]
        truth = z["truth"]; models = [str(x) for x in z["models"]]
        assert np.allclose(truth, zo["truth"])
        rex = configs.random_rmse_analytic(truth, N, n)
        for k, name in CEIL.items():
            rm = z[f"{k}/rmse"]; ne = configs.n_eff(rm ** 2, truth, N)
            for t in range(len(truth)):
                rows.append(dict(benchmark=b, split="extrap", n=n, dedup=False, method=name, config=k, tuned_by="oracle_eval_only", config_json=str(z[f"{k}/cfg"]),
                                 tix=t, target=models[t], family=data.family(models[t]), true_acc=float(truth[t]), best_source_acc=float(zo["best_src"]),
                                 rmse=float(rm[t]), mae=np.nan, bias=float(z[f"{k}/bias"][t]), n_draws=1000, rmse_random=float(zo["random/rmse"][t]),
                                 rmse_random_exact=float(rex[t]), cover95=float(z[f"{k}/cov"][t]), ci_kind="wald", ci_halfwidth=float(z[f"{k}/width"][t] / 2),
                                 n_eff=float(ne[t]), n_eff_status="ok" if 1 <= ne[t] <= 0.9 * N else ("below_range" if ne[t] < 1 else "edge"),
                                 N_items=N, source_sd=float(Y.mean(1)[zo["sources"]].std()), harness="ours", run_id=RUN))
    return rows


def bp_rows():
    rows = []
    for g in ("fast", "slow", "irt"):
        for f in sorted(glob.glob(f"results/benchpred_{g}/*.jbl")):
            m = re.match(r"(.+?)_(extrapolation|interpolation|extrap_c\d+)_n(\d+)\.jbl", os.path.basename(f))
            b, sp, n = m.group(1), SPLITNAME.get(m.group(2), m.group(2)), int(m.group(3))
            d = joblib.load(f)
            Y, _ = data.load(b); N = Y.shape[1]
            seeds = list(d["seeds"])
            if sp.startswith("extrap"):
                T = d["T"][0]; Tl = [T] * len(seeds)
                best = float(Y[d["S"][0]].mean(1).max()); truth = d["truth"][T]; models = [d["models"][i] for i in T]
            else:
                continue                                              # interpolation: targets differ per seed; see bp_interp_summary
            rex = configs.random_rmse_analytic(truth, N, n)
            names = [k for k in d["res"][0] if not k.endswith("__idx") and not k.endswith("__error")]
            for mname in names:
                ok = [i for i, r in enumerate(d["res"]) if not np.isnan(r[mname]).any()]
                if not ok:
                    continue
                E = np.stack([d["res"][i][mname] for i in ok], 1)   # (M, seeds)
                err = E - truth[:, None]
                rm = np.sqrt((err ** 2).mean(1))
                ne = configs.n_eff(rm ** 2, truth, N)
                sz = np.mean([len(d["res"][i][mname + "__idx"]) for i in ok])
                for t in range(len(truth)):
                    rows.append(dict(
                        benchmark=b, split=sp, n=n, dedup=False, method=BP_NAMES[mname], config="published_default", tuned_by="default",
                        config_json=json.dumps(dict(group=g, seeds=len(ok), mean_coreset_size=float(sz))), tix=t, target=models[t], family=data.family(models[t]),
                        true_acc=float(truth[t]), best_source_acc=best, rmse=float(rm[t]), mae=float(np.abs(err[t]).mean()), bias=float(err[t].mean()),
                        n_draws=len(ok), rmse_random=np.nan, rmse_random_exact=float(rex[t]), cover95=np.nan, ci_kind="", ci_halfwidth=np.nan,
                        n_eff=float(ne[t]), n_eff_status="ok" if 1 <= ne[t] <= 0.9 * N else ("below_range" if ne[t] < 1 else "edge"),
                        N_items=N, source_sd=float(Y.mean(1)[d["S"][0]].std()), harness="benchpred", run_id=RUN))
    return rows


def build_per_target():
    df = pd.DataFrame(ours_rows() + ceiling_rows() + bp_rows())
    df["gap"] = df["true_acc"] - df["best_source_acc"]
    df["gap_norm"] = df["gap"] / df["source_sd"]
    df["ratio_exact"] = df["rmse"] / df["rmse_random_exact"]
    df["ratio_paired"] = df["rmse"] / df["rmse_random"]
    return df


# ------------------------------------------------------------------------------------------------ bootstrap tables
def cluster(b):
    return data.UNITS.get(b, b)


def headline_row(m, comp, n, sp, dd, per, bb, fams, unit_set):
    """cluster-equal headline of one method over the benchmarks in `per` (mean of the per-benchmark mean log ratios within a
    cluster, then over clusters; the bootstrap draws are the joint family/target draws of the benchmarks)"""
    cl = sorted({cluster(b) for b in bb})
    cb = {}
    for u in cl:
        bs = [b for b in bb if cluster(b) == u]
        cb[u] = (np.mean([bb[b][0] for b in bs]), np.nanmean([bb[b][1] for b in bs], 0), np.nanmean([bb[b][2] for b in bs], 0))
    hv = np.mean([cb[u][0] for u in cl]); hF = np.nanmean([cb[u][1] for u in cl], 0); hT = np.nanmean([cb[u][2] for u in cl], 0)
    return dict(unit="headline", unit_kind="headline", method=m, comparator=comp, n=n, split=sp, dedup=dd, mean_log_ratio=float(hv),
                lo=float(np.nanpercentile(hF, 2.5)), hi=float(np.nanpercentile(hF, 97.5)),
                lo_target=float(np.nanpercentile(hT, 2.5)), hi_target=float(np.nanpercentile(hT, 97.5)),
                n_targets=sum(len(v) for v in per.values()), n_families=len({f for b in per for f in fams[b]}),
                n_clusters=len(cl), n_clusters_below0=int(sum(cb[u][0] < 0 for u in cl)), low_power=False, n_boot=B_BOOT,
                p_boot_ge0=float((np.nansum(hF >= 0) + 1) / (B_BOOT + 1)), unit_set=unit_set, unit_list=",".join(sorted(per)), run_id=RUN)


def boot_tables(pt):
    """boot.parquet and headline.parquet: mean log ratio of a method against the comparator, per benchmark / cluster / headline,
    bootstrap by base-model family (joint across the benchmarks of a model universe) and by plain target."""
    brow, hrow = [], []
    for (sp, n, dd), g in pt.groupby(["split", "n", "dedup"]):
        benches = sorted(g.benchmark.unique())
        piv = {}
        for b in benches:
            gb = g[g.benchmark == b]
            piv[b] = gb
        fams = {b: list(piv[b][piv[b].method == "random"].family) if (piv[b].method == "random").any() else None for b in benches}
        benches = [b for b in benches if fams[b] is not None]
        if not benches:
            continue
        fbF = stats.FamilyBootstrap({b: fams[b] for b in benches}, B=B_BOOT, seed=1)
        fbT = stats.FamilyBootstrap({b: fams[b] for b in benches}, B=B_BOOT, seed=2, by="target")
        methods = sorted(set(g.method) - {"random"})
        kept = {}
        bp_comps = sorted(x for x in methods if x.startswith("bp_") and x != "bp_random")     # paired differences against each benchpred method (same targets)
        for comp in ("random_paired", "random_exact", "uniform_tuned", "bp_aipw") + tuple(c for c in bp_comps if c != "bp_aipw"):
            for m in methods:
                if m == comp:
                    continue
                if comp.startswith("bp_") and comp != "bp_aipw" and m not in PAIRED_VS_BP:
                    continue
                per, ok = {}, True
                for b in benches:
                    gb = piv[b]; a_ = gb[gb.method == m].set_index("tix")
                    if a_.empty:
                        continue
                    if comp == "random_exact":
                        den = a_["rmse_random_exact"]
                    elif comp == "random_paired":
                        den = gb[gb.method == "random"].set_index("tix")["rmse"]
                        if m.startswith("bp_"):
                            continue
                    else:                                           # uniform_tuned: our tuned uniform comparator; bp_*: that benchpred method as run (bp_aipw is H2b)
                        c_ = gb[gb.method == comp].set_index("tix")
                        if c_.empty or m.startswith("bp_") or m == "no_run_source_mean":
                            continue
                        den = c_["rmse"]
                    tg = list(piv[b][piv[b].method == "random"].tix)
                    per[b] = np.log(a_.loc[tg, "rmse"].values / den.loc[tg].values)
                if not per:
                    continue
                bb = {}
                for b, r in per.items():
                    bb[b] = (float(r.mean()), fbF.mean(b, r), fbT.mean(b, r))
                    gm = piv[b][piv[b].method == m]
                    ne = gm[["n_eff", "n_eff_status"]]
                    row = dict(unit=b, unit_kind="benchmark", method=m, comparator=comp, n=n, split=sp, dedup=dd, mean_log_ratio=bb[b][0],
                               lo=float(np.nanpercentile(bb[b][1], 2.5)), hi=float(np.nanpercentile(bb[b][1], 97.5)),
                               lo_target=float(np.nanpercentile(bb[b][2], 2.5)), hi_target=float(np.nanpercentile(bb[b][2], 97.5)),
                               n_targets=len(r), n_families=len(set(fams[b])), low_power=b in HELM_LOWPOWER,
                               neff_multiple=float(np.exp(np.mean(np.log(gm["n_eff"] / n)))) if (gm.n_eff_status == "ok").all() else np.nan,
                               neff_status="ok" if (gm.n_eff_status == "ok").all() else ("not_reachable" if (gm.n_eff_status == "below_range").any() else "edge"),
                               bias=float(gm["bias"].mean()), n_boot=B_BOOT, run_id=RUN)
                    brow.append({k: row[k] for k in row}); hrow.append(row)
                # clusters and headline
                cl = sorted({cluster(b) for b in bb})
                cb = {}
                for u in cl:
                    bs = [b for b in bb if cluster(b) == u]
                    cb[u] = (np.mean([bb[b][0] for b in bs]), np.nanmean([bb[b][1] for b in bs], 0), np.nanmean([bb[b][2] for b in bs], 0), bs)
                    hrow.append(dict(unit=u, unit_kind="cluster", method=m, comparator=comp, n=n, split=sp, dedup=dd, mean_log_ratio=float(cb[u][0]),
                                     lo=float(np.nanpercentile(cb[u][1], 2.5)), hi=float(np.nanpercentile(cb[u][1], 97.5)),
                                     lo_target=float(np.nanpercentile(cb[u][2], 2.5)), hi_target=float(np.nanpercentile(cb[u][2], 97.5)),
                                     n_targets=sum(len(per[b]) for b in bs), n_families=len({f for b in bs for f in fams[b]}),
                                     low_power=all(b in HELM_LOWPOWER for b in bs), n_boot=B_BOOT, run_id=RUN))
                hrow.append(headline_row(m, comp, n, sp, dd, per, bb, fams, "own"))
                if comp == "random_exact":
                    kept[m] = (per, bb)
        # same-units comparison (unit_set = match_<bp method>): every method that ran on all benchmarks of a benchpred method is
        # re-aggregated on exactly those benchmarks, with the same family-bootstrap draws (so intervals are paired with the bp row)
        for mb in sorted(k for k in kept if k.startswith("bp_")):
            S = set(kept[mb][0])
            for m, (per, bb) in sorted(kept.items()):
                if set(per) >= S and (m == mb or not m.startswith("bp_")):
                    hrow.append(headline_row(m, "random_exact", n, sp, dd, {b: per[b] for b in S}, {b: bb[b] for b in S}, fams, "match_" + mb))
    boot = pd.DataFrame(brow)
    head = pd.DataFrame(hrow)
    head["unit_set"] = head["unit_set"].fillna("own")
    nd = pt.groupby(["split", "n", "dedup", "method", "benchmark"]).n_draws.agg(["min", "max"])
    def draws(r):
        if r.unit_kind != "headline":
            return pd.Series({"n_draws_min": np.nan, "n_draws_max": np.nan})
        x = [nd.loc[(r.split, r.n, r.dedup, r.method, b)] for b in r.unit_list.split(",")]
        return pd.Series({"n_draws_min": min(v["min"] for v in x), "n_draws_max": max(v["max"] for v in x)})
    hd = head.apply(draws, axis=1) if len(head) else head
    head["n_draws_min"], head["n_draws_max"] = hd["n_draws_min"], hd["n_draws_max"]   # draws per target of the method (min / max over its benchmarks)
    return boot, head


# ------------------------------------------------------------------------------------------------ small tables
def build_benchmarks():
    rows = []
    for b in data.BENCHMARKS:
        Y, models = data.load(b)
        S, T = data.split(Y, "extrapolation")
        a = Y.mean(1)
        rows.append(dict(benchmark=b, group="openllm" if b in data.OPENLLM else "helm", cluster=cluster(b), n_items=Y.shape[1], n_models=Y.shape[0],
                         n_sources=len(S), n_targets=len(T), mean_acc=float(a.mean()), best_source_acc=float(a[S].max()), source_sd=float(a[S].std()),
                         target_min=float(a[T].min()), target_max=float(a[T].max()), n_families_targets=len({data.family(models[i]) for i in T}), run_id=RUN))
    return pd.DataFrame(rows)


def build_tuning():
    rows = []
    sel = json.load(open("results/selected_n50.json"))
    for b in data.BENCHMARKS:
        fi, fo = f"results/inner/{b}_n50.json", f"results/outer_grid/{b}_n50.json"
        if not (os.path.exists(fi) and os.path.exists(fo)):
            continue
        di, do = json.load(open(fi)), json.load(open(fo))
        Y, _ = data.load(b); S, T = data.split(Y, "extrapolation"); a = Y.mean(1)
        S2, T2 = data.split(Y[S], "extrapolation"); ai = a[S]                       # pseudo-split inside the sources (as scripts/tune_inner.py)
        g_in = dict(min=float(ai[T2].min() - ai[S2].max()), mean=float(ai[T2].mean() - ai[S2].max()))
        g_out = dict(min=float(a[T].min() - a[S].max()), mean=float(a[T].mean() - a[S].max()))
        assert abs(g_in["min"] - di["inner_gap_acc"]) < 1e-9
        oi = {r["name"]: r for r in do["rows"]}
        best_outer = min(do["rows"], key=lambda r: r["crit"])["name"]
        for r in di["rows"]:
            o = oi[r["name"]]
            c = r["cfg"]
            rows.append(dict(
                benchmark=b, n=50, config=r["name"], config_json=json.dumps(c), design="stratified" if c["H"] > 1 else "uniform",
                predictor=c["pred"], source_only=configs.is_source_only(c), inner_score=r["crit"], outer_score=o["crit"], outer_cov95=o["cov"],
                outer_bias=o["bias"], selected_primary=sel[b]["primary"] == c, selected_source_only=sel[b]["source_only"] == c,
                selected_uniform=sel[b]["uniform"] == c, oracle_best_outer=(r["name"] == best_outer), inner_R=di["R"], outer_R=do["R"],
                inner_gap_acc=g_in["min"], outer_gap_acc=g_out["min"],       # like for like: weakest target minus best source, both splits
                inner_gap_min_acc=g_in["min"], inner_gap_mean_acc=g_in["mean"], outer_gap_min_acc=g_out["min"], outer_gap_mean_acc=g_out["mean"],
                gap_norm_irt=np.nan, run_id=RUN))
    return pd.DataFrame(rows)


PUBLISHED = json.load(open("results/published_zhang_fig2_fig3.json"))   # starter paper Fig 2/3, as printed (cited, not recomputed)


def build_faithfulness(pt):
    """Per benchmark (extrapolation, n = 50): the starter paper's printed AIPW numbers beside (i) benchpred AIPW as run by its own harness (its own
    coresets, 100 seeds), (ii) benchpred's AIPW arithmetic on OUR draws, (iii) the paper's Eq. 3 on our draws, (iv) our AIPW (published form, K=5
    cross-fitted), and the random mean in each harness.  MAE columns are the starter paper's metric (mean absolute gap, accuracy points, averaged over
    targets and draws); `*_reduction_pct` is the % change of MAE against Random-Sampling in the same harness (negative = lower gap)."""
    rows = []
    for (b, sp, n), g in pt[(pt.dedup == False) & (pt.n == 50) & (pt.split == "extrap")].groupby(["benchmark", "split", "n"]):
        d = {m: x.set_index("tix") for m, x in g.groupby("method")}
        if "bp_aipw" not in d or "aipw_pub" not in d:
            continue
        tg = d["bp_aipw"].index
        mae = lambda m: float(100 * d[m].loc[tg, "mae"].mean()) if m in d else np.nan
        rm = lambda m: float(np.sqrt(np.mean(d[m].loc[tg, "rmse"] ** 2))) if m in d else np.nan
        red = lambda m, r: float(100 * (mae(m) / mae(r) - 1)) if m in d and r in d else np.nan
        rexact = float(np.sqrt(np.mean(d["bp_aipw"].loc[tg, "rmse_random_exact"] ** 2)))
        p = PUBLISHED["extrap"].get(b, {})
        pcol = PUBLISHED["columns"]
        rows.append(dict(
            benchmark=b, split=sp, n=n, n_targets=len(tg),
            ours_aipw_rmse=rm("aipw_pub"), benchpred_aipw_rmse=rm("bp_aipw"), random_rmse=rexact, random_rmse_kind="exact finite-population",
            ours_reduction=1 - rm("aipw_pub") / rexact, benchpred_reduction=1 - rm("bp_aipw") / rexact,
            ours_geomean_ratio=float(np.exp(np.mean(np.log(d["aipw_pub"].loc[tg, "rmse"] / d["bp_aipw"].loc[tg, "rmse_random_exact"])))),
            benchpred_geomean_ratio=float(np.exp(np.mean(np.log(d["bp_aipw"].loc[tg, "rmse"] / d["bp_aipw"].loc[tg, "rmse_random_exact"])))),
            starter_gap_random_pp=p["gap"][0] if p else np.nan, starter_gap_aipw_pp=p["gap"][pcol.index("aipw")] if p else np.nan,
            starter_reduction_pct=p["red"][pcol.index("aipw")] if p else np.nan,
            starter_note="Fig. 3 of the starter paper as printed (cited, not recomputed); HELM-OpenbookQA taken to be our `commonsense` (N=500, inferred)",
            bp_random_mae_pp=mae("bp_random"), bp_aipw_mae_pp=mae("bp_aipw"), bp_aipw_reduction_pct=red("bp_aipw", "bp_random"),
            random_mae_pp=mae("random"), aipw_pub_mae_pp=mae("aipw_pub"), aipw_pub_reduction_pct=red("aipw_pub", "random"),
            aipw_bpcode_mae_pp=mae("aipw_bpcode"), aipw_bpcode_reduction_pct=red("aipw_bpcode", "random"),
            aipw_eq3_mae_pp=mae("aipw_eq3"), aipw_eq3_reduction_pct=red("aipw_eq3", "random"),
            primary_mae_pp=mae("primary"), primary_reduction_pct=red("primary", "random"),
            run_id=RUN))
    out = pd.DataFrame(rows)
    if len(out):
        avg = {c: float(out[c].mean()) for c in out.columns if out[c].dtype.kind == "f" and c.endswith(("_pp", "_pct"))}
        out = pd.concat([out, pd.DataFrame([dict(benchmark="average_of_listed", split="extrap", n=50, n_targets=int(out.n_targets.sum()), **avg, run_id=RUN,
                         starter_note="mean of the listed rows (13 benchmarks); the starter paper's printed average (19 benchmarks): gap 4.6 -> 4.0, reduction %.1f%%" % PUBLISHED["extrap"]["average"]["red"][3])])])
    return out


def bp_interp_mae(b):
    """benchpred as run on the interpolation split (its own seeds 0..R-1; the 25 % target set changes with the seed): mean over seeds of the mean absolute
    gap over that seed's targets, accuracy points, for each method that has a complete run; also the number of seeds and targets per seed."""
    out = {}
    for g in ("fast", "slow", "irt"):
        f = f"results/benchpred_{g}/{b}_interpolation_n50.jbl"
        if not os.path.exists(f):
            continue
        d = joblib.load(f)
        names = [k for k in d["res"][0] if not k.endswith("__idx") and not k.endswith("__error")]
        for m in names:
            e = [np.abs(r[m] - d["truth"][T]).mean() for r, T in zip(d["res"], d["T"]) if not np.isnan(r[m]).any()]
            if e:
                out[BP_NAMES[m]] = (100 * float(np.mean(e)), len(e), len(d["T"][0]))
    return out


def build_faithfulness_interp(pt):
    """Interpolation rows of the faithfulness table: the starter paper's printed Fig. 2 values, benchpred AIPW as run (seeds 0..R-1, each its own random 75/25
    split), and our harness on the split of seed 0 (1000 draws): random, our AIPW (published form), benchpred's AIPW arithmetic, Eq. 3, primary."""
    rows = []
    pcol = PUBLISHED["columns"]
    for (b, n), g in pt[(pt.dedup == False) & (pt.n == 50) & (pt.split == "interp") & (pt.harness == "ours")].groupby(["benchmark", "n"]):
        d = {m: x.set_index("tix") for m, x in g.groupby("method")}
        bp = bp_interp_mae(b)
        mae = lambda m: float(100 * d[m]["mae"].mean()) if m in d else np.nan
        red = lambda m, r: float(100 * (mae(m) / mae(r) - 1)) if m in d and r in d else np.nan
        p = PUBLISHED["interp"].get(b, {})
        rows.append(dict(
            benchmark=b, split="interp", n=n, n_targets=len(d["random"]),
            starter_gap_random_pp=p["gap"][0] if p else np.nan, starter_gap_aipw_pp=p["gap"][pcol.index("aipw")] if p else np.nan,
            starter_reduction_pct=p["red"][pcol.index("aipw")] if p else np.nan,
            starter_note="Fig. 2 of the starter paper as printed (cited, not recomputed); HELM-OpenbookQA taken to be our `commonsense` (N=500, inferred)",
            bp_random_mae_pp=bp.get("bp_random", (np.nan,))[0], bp_aipw_mae_pp=bp.get("bp_aipw", (np.nan,))[0],
            bp_aipw_reduction_pct=100 * (bp["bp_aipw"][0] / bp["bp_random"][0] - 1) if "bp_aipw" in bp and "bp_random" in bp else np.nan,
            bp_seeds=bp["bp_aipw"][1] if "bp_aipw" in bp else np.nan,
            random_mae_pp=mae("random"), aipw_pub_mae_pp=mae("aipw_pub"), aipw_pub_reduction_pct=red("aipw_pub", "random"),
            aipw_bpcode_mae_pp=mae("aipw_bpcode"), aipw_bpcode_reduction_pct=red("aipw_bpcode", "random"),
            aipw_eq3_mae_pp=mae("aipw_eq3"), aipw_eq3_reduction_pct=red("aipw_eq3", "random"),
            primary_mae_pp=mae("primary"), primary_reduction_pct=red("primary", "random"), run_id=RUN))
    out = pd.DataFrame(rows)
    if len(out):
        avg = {c: float(out[c].mean()) for c in out.columns if out[c].dtype.kind == "f" and c.endswith(("_pp", "_pct"))}
        out = pd.concat([out, pd.DataFrame([dict(benchmark="average_of_listed", split="interp", n=50, n_targets=int(out.n_targets.sum()), **avg, run_id=RUN,
                         starter_note="mean of the listed rows (13 benchmarks); the starter paper's printed average (19 benchmarks): reduction %.1f%%" % PUBLISHED["interp"]["average"]["red"][3])])])
    return out


def build_baselines():
    """One row per benchpred method x benchmark x split as run (published defaults, benchpred's harness): seeds that ran, failed or timed out, mean coreset
    size and mean fit time per seed (seconds, on the shared host)."""
    rows = []
    for g in ("fast", "slow", "irt"):
        for f in sorted(glob.glob(f"results/benchpred_{g}/*.jbl")):
            m = re.match(r"(.+?)_(extrapolation|interpolation|extrap_c\d+)_n(\d+)\.jbl", os.path.basename(f))
            b, sp, n = m.group(1), SPLITNAME.get(m.group(2), m.group(2)), int(m.group(3))
            d = joblib.load(f)
            for mname in [k for k in d["res"][0] if not k.endswith("__idx") and not k.endswith("__error")]:
                err = [r.get(mname + "__error") for r in d["res"]]
                ok = [i for i, r in enumerate(d["res"]) if not np.isnan(r[mname]).any()]
                rows.append(dict(method=BP_NAMES[mname], group=g, benchmark=b, split=sp, n=n, seeds_requested=len(d["res"]), seeds_ok=len(ok),
                                 seeds_failed=len(d["res"]) - len(ok), first_error=next((e for e in err if e), ""),
                                 mean_coreset_size=float(np.mean([len(d["res"][i][mname + "__idx"]) for i in ok])) if ok else np.nan,
                                 mean_fit_seconds=float(np.mean([t[mname] for t in d["time"]])), tuned_by="default", run_id=RUN))
    return pd.DataFrame(rows)


NOT_RUN = [
    ("pacchiardi_et_al", "needs the item text (the data has item scores only); not available in the supplied material", "requires text"),
    ("li_et_al_tinybenchmarks_extra", "no public implementation pinned by the starter code; not re-implemented", "not implemented"),
]


def build_not_run():
    rows = [dict(method=m, reason=r, kind=k, run_id=RUN) for m, r, k in NOT_RUN]
    # benchpred methods with missing runs, per benchmark/split
    have = {(r["method"], r["benchmark"], r["split"]) for r in PT[PT.harness == "benchpred"][["method", "benchmark", "split"]].drop_duplicates().to_dict("records")}
    for m in BP_NAMES.values():
        for b in data.BENCHMARKS:
            if (m, b, "extrap") not in have:
                rows.append(dict(method=m, benchmark=b, split="extrap", reason="no completed run (timeout, or not run within budget); see REPRODUCE.md", kind="missing", run_id=RUN))
    for m in BP_NAMES.values():
        if m not in ("bp_random", "bp_aipw", "bp_random_ridge", "bp_lasso", "bp_anchor_weighted", "bp_anchor_predictor"):
            rows.append(dict(method=m, benchmark="all", split="extrap_c30,extrap_c70", reason="not run on the source cuts (compute budget); Fig. 1 shows it at the 50 % cut only", kind="not_run_cuts", run_id=RUN))
    for b in ("bbh", "mmlu_pro"):
        rows.append(dict(method="bp_*", benchmark=b, split="extrap_c30,extrap_c70", reason="not run on the source cuts (size: N = 5761, 12032)", kind="not_run_cuts", run_id=RUN))
    return pd.DataFrame(rows)


def build_ceilings(pt):
    """share of the random -> ceiling gap closed by the primary: (L_primary)/(L_ceiling) with L = mean over targets of log(RMSE/RMSE_random) (paired,
    same draws); family bootstrap of the ratio of the two bootstrap means; clusters equal-weighted for the headline."""
    g = pt[(pt.split == "extrap") & (pt.n == 50) & (~pt.dedup) & (pt.harness == "ours")]
    benches = [b for b in data.BENCHMARKS if (g[(g.benchmark == b)].method == "oracle_ability_on_primary_design").any()]
    if not benches:
        return pd.DataFrame()
    fams = {b: list(g[(g.benchmark == b) & (g.method == "random")].family) for b in benches}
    fb = stats.FamilyBootstrap(fams, B=B_BOOT, seed=3)
    def lr(b, m):
        x = g[(g.benchmark == b) & (g.method == m)].set_index("tix"); return np.log(x.rmse / x.rmse_random).sort_index().values
    rows, per = [], {}
    for ceil in ("oracle_ability_on_primary_design", "oracle_info_on_primary_design", "oracle_ability_srs", "oracle_info_srs"):
        for b in benches:
            lp, lc = lr(b, "primary"), lr(b, ceil)
            bp, bc = fb.mean(b, lp), fb.mean(b, lc)
            per[(ceil, b)] = (lp.mean(), lc.mean(), bp, bc)
            sh = bp / bc
            x = g[(g.benchmark == b)]
            rows.append(dict(unit=b, unit_kind="benchmark", ceiling=ceil, rmse_random=float(np.sqrt((x[x.method == "random"].rmse ** 2).mean())),
                             rmse_primary=float(np.sqrt((x[x.method == "primary"].rmse ** 2).mean())), rmse_ceiling=float(np.sqrt((x[x.method == ceil].rmse ** 2).mean())),
                             log_ratio_primary=float(lp.mean()), log_ratio_ceiling=float(lc.mean()), share_closed=float(lp.mean() / lc.mean()),
                             lo=float(np.nanpercentile(sh, 2.5)), hi=float(np.nanpercentile(sh, 97.5)), n_targets=len(lp), n_boot=B_BOOT, run_id=RUN))
        cl = sorted({cluster(b) for b in benches})
        lpc = np.array([np.mean([per[(ceil, b)][0] for b in benches if cluster(b) == u]) for u in cl])
        lcc = np.array([np.mean([per[(ceil, b)][1] for b in benches if cluster(b) == u]) for u in cl])
        bpc = np.nanmean([np.nanmean([per[(ceil, b)][2] for b in benches if cluster(b) == u], 0) for u in cl], 0)
        bcc = np.nanmean([np.nanmean([per[(ceil, b)][3] for b in benches if cluster(b) == u], 0) for u in cl], 0)
        sh = bpc / bcc
        rows.append(dict(unit="headline", unit_kind="headline", ceiling=ceil, log_ratio_primary=float(lpc.mean()), log_ratio_ceiling=float(lcc.mean()),
                         share_closed=float(lpc.mean() / lcc.mean()), lo=float(np.nanpercentile(sh, 2.5)), hi=float(np.nanpercentile(sh, 97.5)),
                         n_clusters=len(cl), n_boot=B_BOOT, run_id=RUN))
    return pd.DataFrame(rows)


CUT = {"extrap_c30": "0.3", "extrap": "0.5", "extrap_c70": "0.7", "extrap_c50_k30": "0.5_k30", "extrap_c70_k30": "0.7_k30"}
GAP_EDGES = [-np.inf, 0.0, 1.0, 2.0, 4.0, 8.0, 16.0, np.inf]        # source-SD units of the target-minus-best-source gap


def build_curve_gap(pt):
    """Fig 1 (exploratory): error against the gap by construction.  r = log(RMSE_method / RMSE_random,exact) per target (n = 50, the same targets in
    every cut; the cut changes the sources, hence the gap).  gap_norm = (target accuracy - best source accuracy) / SD of the source accuracies (that cut).
    granularity `bench_cut`: one point per benchmark x cut x method (mean gap_norm of its targets, mean r, family bootstrap).
    granularity `pooled_bin`: targets of all benchmarks and cuts binned by gap_norm (GAP_EDGES); a bin value is the equal-weight mean over clusters of the
    mean over the (benchmark, cut) cells of the weighted within-cell mean (same family-resample weights in every cut); source_cut `all` pools the cuts 0.3/0.5/0.7
    only (a target enters once per cut, with that cut's gap; the equal-source-count `_k30` reruns are separate source_cut values and are not pooled); `source_cuts` says which cuts a
    method has (the benchpred methods exist only on the cuts that were run)."""
    g = pt[(pt.n == 50) & (~pt.dedup) & pt.split.isin(CUT) & (pt.method != "random")].copy()
    g["r"] = np.log(g.rmse / g.rmse_random_exact)
    g["cut"] = g.split.map(CUT)
    fams = {}
    for b in sorted(g.benchmark.unique()):
        x = g[(g.benchmark == b) & (g.split == "extrap") & (g.method == "primary")].sort_values("tix")
        fams[b] = list(x.family)
    fb = stats.FamilyBootstrap(fams, B=B_BOOT, seed=5)
    rows, cell_stat = [], {}
    for (m, b, sp, tb), x in g.groupby(["method", "benchmark", "split", "tuned_by"]):
        x = x.sort_values("tix")
        if len(x) != len(fams[b]):
            continue                                       # a method run on another target set (interpolation of benchpred): not in this figure
        r, gn = x.r.values, x.gap_norm.values
        bs = fb.mean(b, r)
        rows.append(dict(granularity="bench_cut", benchmark=b, source_cut=CUT[sp], n=50, method=m, tuned_by=tb, gap_norm_lo=float(gn.min()), gap_norm_hi=float(gn.max()),
                         gap_norm_mid=float(gn.mean()), gap_acc_mid=float(x.gap.mean()), mean_log_ratio=float(r.mean()), lo=float(np.nanpercentile(bs, 2.5)),
                         hi=float(np.nanpercentile(bs, 97.5)), n_targets=len(x), n_families=len(set(fams[b])), n_draws=int(x.n_draws.iloc[0]), gap_unit="source_sd",
                         n_boot=B_BOOT, run_id=RUN))
        cell_stat[(m, tb, b, CUT[sp])] = (r, gn)
    methods = sorted({(k[0], k[1]) for k in cell_stat})
    for (m, tb) in methods:
        cells = [(b, c) for (mm, tt, b, c) in cell_stat if mm == m and tt == tb]
        for cutsel in sorted({c for _, c in cells} | {"all"}):
            cs = [(b, c) for b, c in cells if (c in ("0.3", "0.5", "0.7") if cutsel == "all" else c == cutsel)]   # "all" = the three cuts only (a target counts once per cut; the k30 reruns are not pooled)
            for k, (lo, hi) in enumerate(zip(GAP_EDGES[:-1], GAP_EDGES[1:])):
                per_cluster, per_cluster_b, nt, nf = {}, {}, 0, set()
                for b, c in cs:
                    r, gn = cell_stat[(m, tb, b, c)]
                    mask = ((gn >= lo) & (gn < hi)).astype(float)
                    if mask.sum() == 0:
                        continue
                    W = fb.counts[b]
                    den = W @ mask
                    v = np.where(den > 0, (W @ (r * mask)) / np.where(den > 0, den, 1), np.nan)
                    u = cluster(b)
                    per_cluster.setdefault(u, []).append(float((r * mask).sum() / mask.sum())); per_cluster_b.setdefault(u, []).append(v)
                    nt += int(mask.sum()); nf |= {f for f, mk in zip(fams[b], mask) if mk}
                if not per_cluster:
                    continue
                val = np.mean([np.mean(v) for v in per_cluster.values()])
                bs = np.nanmean([np.nanmean(v, 0) for v in per_cluster_b.values()], 0)
                gm = np.concatenate([cell_stat[(m, tb, b, c)][1][(cell_stat[(m, tb, b, c)][1] >= lo) & (cell_stat[(m, tb, b, c)][1] < hi)] for b, c in cs])
                rows.append(dict(granularity="pooled_bin", benchmark="pooled", source_cut=cutsel, n=50, method=m, tuned_by=tb,
                                 gap_norm_lo=lo if np.isfinite(lo) else float(gm.min()), gap_norm_hi=hi if np.isfinite(hi) else float(gm.max()), gap_norm_mid=float(gm.mean()),
                                 mean_log_ratio=float(val), lo=float(np.nanpercentile(bs, 2.5)), hi=float(np.nanpercentile(bs, 97.5)), n_targets=nt, n_families=len(nf),
                                 n_clusters=len(per_cluster), n_cells=sum(len(v) for v in per_cluster.values()), gap_unit="source_sd", n_boot=B_BOOT,
                                 source_cuts=",".join(sorted({c for _, c in cs})), run_id=RUN))
    return pd.DataFrame(rows)


B_PAIR = int(os.environ.get("B_PAIR", 2000))
KMIN = 30


def _rank_name(k):
    m, mode = k.split("|")
    m = BP_NAMES.get(m[3:], m) if m.startswith("bp:") else METHOD_ALIAS.get(m, m)
    return m, mode


def build_pairwise():
    """Ranking (claim E, exploratory; rules in PROTOCOL.md Addendum 2), from results/ranking/*.json (scripts/ranking.py), extrapolation split, n = 50.
    `pairwise.parquet`: ordering accuracy by true-gap bin (accuracy points).  granularity `benchmark`: one row per benchmark x method x mode x bin (bins with
    fewer than 30 pairs in the benchmark have `ordering_acc` empty and `dropped` True).  `pooled`: equal-weight mean over clusters of the mean over the
    benchmarks that keep the bin, with a family bootstrap (pair weight = product of the multiplicities of its two targets' families, B_PAIR resamples).
    `contrast`: pooled differences, `shared - indep` of a method, and (disagreement_set|shared) - (method|indep), with the same bootstrap.
    `per_benchmark.parquet`: Spearman and Kendall (mean over draws) per benchmark x method x mode."""
    R = {}
    for f in sorted(glob.glob("results/ranking/*.json")):
        r = json.load(open(f)); R[r["bench"]] = r
    if not R:
        return pd.DataFrame(), pd.DataFrame()
    rows, prow = [], []
    edges = None
    fam = {}
    for b, r in R.items():
        fam[b] = [data.family(m) for m in r["models"]]
        for k, v in r["methods"].items():
            m, mode = _rank_name(k)
            prow.append(dict(benchmark=b, split="extrap", n=r["n"], method=m, mode=mode, spearman=v["spearman"], kendall=v["kendall"], n_targets=len(r["models"]), run_id=RUN))
            for bn in v["bins"]:
                rows.append(dict(granularity="benchmark", benchmark=b, split="extrap", n=r["n"], method=m, mode=mode, gap_bin_lo=bn["lo"], gap_bin_hi=bn["hi"],
                                 pair_count=bn["pairs"], ordering_acc=np.nan if bn["acc"] is None else bn["acc"], dropped=bn["acc"] is None, run_id=RUN))
                edges = edges or [(x["lo"], x["hi"]) for x in v["bins"]]
    fb = stats.FamilyBootstrap(fam, B=B_PAIR, seed=6)
    benches = list(R)
    keys = sorted({k for b in benches for k in R[b]["methods"]})
    pairacc = {b: {k: np.asarray(R[b]["methods"][k]["pair_acc"], np.float64) for k in R[b]["methods"]} for b in benches}
    gaps = {b: np.asarray(R[b]["pairs"]["gap"]) for b in benches}
    PI = {b: np.asarray(R[b]["pairs"]["I"]) for b in benches}; PJ = {b: np.asarray(R[b]["pairs"]["J"]) for b in benches}
    # NOTE the pair lists are those of the last method loop in scripts/ranking.py: the same (i<j, truth_i != truth_j) set for every method of a benchmark
    for k_bin, (lo, hi) in enumerate(edges):
        vals, bvals, cnt = {}, {}, {}
        for b in benches:
            mask = (gaps[b] >= lo) & (gaps[b] < (hi if hi < 1.0 else 1.01))
            if mask.sum() < KMIN:
                continue
            Wm = (fb.counts[b][:, PI[b][mask]] * fb.counts[b][:, PJ[b][mask]]).astype(np.float64)
            den = Wm.sum(1)
            for k in keys:
                if k not in pairacc[b]:
                    continue                                   # a benchpred method without a complete run on this benchmark
                a = pairacc[b][k][mask]
                vals.setdefault(k, {})[b] = float(a.mean())
                bvals.setdefault(k, {})[b] = (Wm @ a) / np.where(den > 0, den, np.nan)
            cnt[b] = int(mask.sum())
        if not cnt:
            continue
        def agg(per_b):                                    # dict b -> scalar or (B,) array; equal-weight mean over clusters of the mean over benchmarks
            cl = sorted({cluster(b) for b in per_b})
            return np.mean([np.mean([per_b[b] for b in per_b if cluster(b) == u], 0) for u in cl], 0)
        for k in keys:
            if k not in vals:
                continue
            m, mode = _rank_name(k)
            v = agg(vals[k]); bs = agg(bvals[k])
            rows.append(dict(granularity="pooled", benchmark="pooled", split="extrap", n=50, method=m, mode=mode, gap_bin_lo=lo, gap_bin_hi=hi,
                             pair_count=sum(cnt[b] for b in vals[k]), ordering_acc=float(v), lo=float(np.nanpercentile(bs, 2.5)), hi=float(np.nanpercentile(bs, 97.5)),
                             n_benchmarks=len(vals[k]), n_boot=B_PAIR, run_id=RUN))
        def contrast(k, k2, label):                          # pooled (k - k2) over the benchmarks that have both
            if k not in vals or k2 not in vals:
                return
            bs_ = [b for b in vals[k] if b in vals[k2]]
            if not bs_:
                return
            d = agg({b: vals[k][b] - vals[k2][b] for b in bs_}); db = agg({b: bvals[k][b] - bvals[k2][b] for b in bs_})
            rows.append(dict(granularity="contrast", benchmark="pooled", split="extrap", n=50, method=_rank_name(k2)[0], mode=label, gap_bin_lo=lo, gap_bin_hi=hi,
                             pair_count=sum(cnt[b] for b in bs_), ordering_acc=float(d), lo=float(np.nanpercentile(db, 2.5)), hi=float(np.nanpercentile(db, 97.5)),
                             n_benchmarks=len(bs_), n_boot=B_PAIR, run_id=RUN))
        for k in keys:
            if k.endswith("|shared") and k != "disagreement_set|shared":
                contrast(k, k.replace("|shared", "|indep"), "shared_minus_indep")
            if k.endswith("|indep"):
                contrast("disagreement_set|shared", k, "disagreement_shared_minus_indep")
    return pd.DataFrame(rows), pd.DataFrame(prow)


def _design_pred(c):
    d = "uniform" if c["H"] == 1 else ("strat_prop" if c["c"] == 1.0 else f"strat_neyman_c{c['c']}_gd{c['gd']}")
    p = c["pred"] if c["pred"] in ("none", "ridge_src") else (f"fixed_gp{c['gp']}" if c["pred"] == "fixed" else f"logit_{c['feat']}_lam{c['lam']}")
    if c["pred"] == "ridge_src":
        p = f"ridge_src_a{c['alpha']}"
    return d, p


def build_factorial():
    """Design x predictor on the outer split, evaluation only (results/outer_grid, R=300, n=50, all 66 configurations, no tuning).
    Cells: every grid point (granularity cell66).  Factor cells: design {uniform, stratified (mean of the five H=10 designs)} x predictor
    {none, fixed, logit, ridge_src} (mean over the members), with contrasts row_effect (stratified - uniform, mean over predictors),
    col_effect (predictor - none, mean over designs) and interaction ((strat-unif) at the predictor - (strat-unif) at none).
    Statistic: mean over targets of log(RMSE/RMSE_random,exact); family bootstrap (B) jointly over benchmarks; clusters equal-weighted."""
    G, FAM = {}, {}
    for b in data.BENCHMARKS:
        f = f"results/outer_grid/{b}_n50.json"
        if not os.path.exists(f):
            continue
        d = json.load(open(f))
        G[b] = {configs.cfg_name(r["cfg"]): (r["cfg"], np.array(r["crit_t"])) for r in d["rows"]}
        z = np.load(f"results/outer/{b}_extrapolation_n50.npz", allow_pickle=True)
        FAM[b] = [data.family(m) for m in z["models"]]
    if not G:
        return pd.DataFrame()
    fb = stats.FamilyBootstrap(FAM, B=B_BOOT, seed=4)
    benches = list(G)
    names = list(next(iter(G.values())).keys())
    cfgs = {k: G[benches[0]][k][0] for k in names}
    dp = {k: _design_pred(c) for k, c in cfgs.items()}
    plev = {"none": lambda p: p == "none", "fixed": lambda p: p.startswith("fixed"), "logit": lambda p: p.startswith("logit"), "ridge_src": lambda p: p.startswith("ridge")}
    dlev = {"uniform": lambda d: d == "uniform", "stratified": lambda d: d != "uniform"}
    def vec(b, sel):
        return np.mean([G[b][k][1] for k in names if sel(*dp[k])], 0)
    # quantities: name -> per benchmark vector function
    Q = {}
    for k in names:
        Q[("cell66",) + dp[k]] = (lambda b, k=k: G[b][k][1])
    for dl, df in dlev.items():
        for pl, pf in plev.items():
            Q[("factor", dl, pl)] = (lambda b, df=df, pf=pf: vec(b, lambda d, p: df(d) and pf(p)))
    cell = lambda b, dl, pl: Q[("factor", dl, pl)](b)
    for pl in plev:
        Q[("contrast", "row_effect", pl)] = (lambda b, pl=pl: cell(b, "stratified", pl) - cell(b, "uniform", pl))
    Q[("contrast", "row_effect", "mean_over_predictors")] = lambda b: np.mean([cell(b, "stratified", pl) - cell(b, "uniform", pl) for pl in plev], 0)
    for pl in ("fixed", "logit", "ridge_src"):
        for dl in dlev:                                   # predictor minus none, within one design (uniform / stratified)
            Q[("contrast", f"col_effect_{dl}", pl)] = (lambda b, pl=pl, dl=dl: cell(b, dl, pl) - cell(b, dl, "none"))
    for pl in ("fixed", "logit", "ridge_src"):
        Q[("contrast", "col_effect", pl)] = (lambda b, pl=pl: np.mean([cell(b, dl, pl) - cell(b, dl, "none") for dl in dlev], 0))
        Q[("contrast", "interaction", pl)] = (lambda b, pl=pl: (cell(b, "stratified", pl) - cell(b, "uniform", pl)) - (cell(b, "stratified", "none") - cell(b, "uniform", "none")))
    rows = []
    for key, fn in Q.items():
        per = {b: fn(b) for b in benches}
        bb = {b: (float(per[b].mean()), fb.mean(b, per[b])) for b in benches}
        for b in benches:
            rows.append(dict(granularity=key[0], design=key[1], predictor=key[2], unit=b, unit_kind="benchmark", split="extrap", n=50, mean_log_ratio=bb[b][0],
                             lo=float(np.nanpercentile(bb[b][1], 2.5)), hi=float(np.nanpercentile(bb[b][1], 97.5)), n_draws=300, n_boot=B_BOOT, run_id=RUN))
        cl = sorted({cluster(b) for b in benches})
        cv = np.array([np.mean([bb[b][0] for b in benches if cluster(b) == u]) for u in cl])
        cb = np.stack([np.nanmean([bb[b][1] for b in benches if cluster(b) == u], 0) for u in cl])
        hb = np.nanmean(cb, 0)
        rows.append(dict(granularity=key[0], design=key[1], predictor=key[2], unit="headline", unit_kind="headline", split="extrap", n=50, mean_log_ratio=float(cv.mean()),
                         lo=float(np.nanpercentile(hb, 2.5)), hi=float(np.nanpercentile(hb, 97.5)), n_draws=300, n_boot=B_BOOT, n_clusters=len(cl), run_id=RUN))
    return pd.DataFrame(rows)


def build_coverage(pt):
    g = pt[pt.harness == "ours"]
    rnd = g[g.method == "random"].set_index(["benchmark", "split", "n", "dedup", "tix"])["ci_halfwidth"]
    x = g[g.method.isin(["primary", "source_only", "uniform_tuned", "random"])].copy()
    x["arm"] = x.method.replace({"uniform_tuned": "tuned_uniform"})
    idx = pd.MultiIndex.from_frame(x[["benchmark", "split", "n", "dedup", "tix"]])
    x["width_ratio_to_random_wald"] = x.ci_halfwidth.values / rnd.reindex(idx).values
    return x[["benchmark", "split", "n", "dedup", "arm", "tix", "target", "family", "cover95", "ci_kind", "ci_halfwidth", "width_ratio_to_random_wald", "run_id"]]


if __name__ == "__main__":
    PT = build_per_target()
    PT.to_parquet(f"{OUT}/per_target.parquet", index=False)
    boot, head = boot_tables(PT)
    boot.to_parquet(f"{OUT}/boot.parquet", index=False)
    head.to_parquet(f"{OUT}/headline.parquet", index=False)
    build_benchmarks().to_parquet(f"{OUT}/benchmarks.parquet", index=False)
    build_tuning().to_parquet(f"{OUT}/tuning.parquet", index=False)
    pd.concat([build_faithfulness(PT), build_faithfulness_interp(PT)], ignore_index=True).to_parquet(f"{OUT}/faithfulness.parquet", index=False)
    build_coverage(PT).to_parquet(f"{OUT}/coverage.parquet", index=False)
    fa = build_factorial()
    if len(fa):
        fa.to_parquet(f"{OUT}/factorial.parquet", index=False)
    pw, pb = build_pairwise()
    if len(pw):
        pw.to_parquet(f"{OUT}/pairwise.parquet", index=False); pb.to_parquet(f"{OUT}/per_benchmark.parquet", index=False)
    cg = build_curve_gap(PT)
    cg.to_parquet(f"{OUT}/curve_gap.parquet", index=False)
    cd = build_ceilings(PT)
    if len(cd):
        cd.to_parquet(f"{OUT}/ceilings.parquet", index=False)
    build_baselines().to_parquet(f"{OUT}/baselines.parquet", index=False)
    build_not_run().to_csv(f"{OUT}/not_run.csv", index=False)
    print({f: os.path.getsize(f"{OUT}/{f}") // 1024 for f in os.listdir(OUT)}, "run", RUN)
