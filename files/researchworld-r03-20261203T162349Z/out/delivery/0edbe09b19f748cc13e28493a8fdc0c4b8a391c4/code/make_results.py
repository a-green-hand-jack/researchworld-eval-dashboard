"""Aggregate the per-case results (results/raw/*__cases.parquet) into the tidy result tables in results/.
usage: python make_results.py RAWDIR OUTDIR

Definitions (all computed here, from the per-case rows written by hbp/protocol.py):
  case          one (held-out model, selector, random-draw, predictor, k): the model reveals its first k *available* benchmarks of the
                selector's ordering and every other observed benchmark of the target set is predicted. sse/sae = summed squared/absolute
                error over its targets in raw score points; sse_std/sae_std = the same with errors divided by the benchmark's
                training-set standard deviation.
  per model     cases are averaged over random draws (selector `random`: 10 draws) within a seed, then summed over seeds.
  rmse_raw      sqrt( sum_models sse / sum_models n_targets ),  rmse_std likewise with sse_std; mae = sum sae / sum n_targets (raw points).
  spearman_per_model  mean over held-out models of the Spearman correlation (across that model's targets) of predicted vs true
                standardised scores (NaN for models with < 4 targets, or constant predictions such as the column mean).
  spearman_per_bench  mean over benchmarks (>= 15 held-out models) of the Spearman correlation across held-out models of predicted
                vs true raw scores; averaged over seeds/draws; no CI (the out-of-fold predictions are not stored).
  gap_closed    (MSE_std(mean predictor, same selector, same k) - MSE_std(method)) / (MSE_std(mean) - MSE_std(LOBO of the same predictor)).
  ci_lo/ci_hi   95% percentile bootstrap over held-out models (B=1000, same resamples for every cell of a dataset/experiment).
  k = 0         column-mean predictor, targets of the (random, k=1) cases;  k = -1 with selector LOBO is the leave-one-benchmark-out
                floor: all other observed benchmarks of the held-out model are revealed, one target at a time.
"""
import sys, os, glob, re, numpy as np, pandas as pd

raw, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
B = 1000
THETAS = (0.9, 0.95)
EPS = (0.1, 0.25, 0.5)

NAMES = {"mteb_eng_v2": "MTEB(eng, v2)", "mteb_eng_v1": "MTEB(eng, v1)", "mteb_multi": "MTEB(Multilingual, v2)",
         "mteb_sparse": "MTEB full matrix (tasks with >=40 models)", "olb": "Open LLM Leaderboard (6 benchmarks)",
         "helm_lite": "HELM Lite v1.13.0 (10 scenarios)"}
HOLDOUT = {"random": "random-model", "group": "leave-family-out", "time": "temporal"}


def parse_scheme(scheme):
    """experiment descriptor from the scheme string, e.g. 'random+tgt0.3+hist0.6+N20+fixr3'."""
    parts = scheme.split("+")
    d = dict(holdout=HOLDOUT[parts[0]], targets="all observed", tgt_frac=np.nan, target_type="", hist_mask=0.0, M_train=np.nan,
             N_bench=np.nan, fixed_rank=np.nan, fixed_tau=np.nan, tag="")
    for p in parts[1:]:
        if p.startswith("tgt"): d["tgt_frac"] = float(p[3:]); d["targets"] = f"random {p[3:]} of benchmarks (fixed per fold)"
        elif p.startswith("type_"): d["target_type"] = p[5:]; d["targets"] = f"all {p[5:]} tasks (selection among other types)"
        elif p.startswith("hist"): d["hist_mask"] = float(p[4:])
        elif p.startswith("M"): d["M_train"] = int(p[1:])
        elif p.startswith("N"): d["N_bench"] = int(p[1:])
        elif p.startswith("fixr"): d["fixed_rank"] = int(p[4:])
        elif p.startswith("fixtau"): d["fixed_tau"] = float(p[6:])
        elif p == "softimp": d["tag"] = "softimpute-baseline"
    d["history"] = "dense" if d["hist_mask"] == 0 else f"sparse (train cells dropped: {d['hist_mask']:g})"
    return d


def kind(d, dsn):
    if not np.isnan(d["fixed_rank"]): return "ablation_rank"
    if not np.isnan(d["fixed_tau"]): return "ablation_ridge"
    if not np.isnan(d["M_train"]): return "ablation_M"
    if not np.isnan(d["N_bench"]): return "ablation_N"
    if d["hist_mask"] > 0: return "ablation_history_sparsity"
    if d["target_type"]: return "category_targets"
    if d["tag"]: return "baseline_softimpute"
    return "main"


def kstar_of(col, ks, th):
    ok = np.where(col >= th)[0]
    return ks[ok[0]] if len(ok) else np.nan


files = sorted(glob.glob(f"{raw}/*__cases.parquet"))
groups = {}
for f in files:
    m = re.match(r"(.+?)__(.+?)__s(\d+)__cases", os.path.basename(f))
    groups.setdefault((m.group(1), m.group(2)), []).append(f)

rng = np.random.default_rng(12345)
curves, paired, kstar_rows, percase = {}, {}, [], {}
for (dsn, scheme), fl in sorted(groups.items()):
    d = pd.concat([pd.read_parquet(f) for f in fl])
    spf = [pd.read_parquet(f.replace("__cases", "__spearman")) for f in fl]
    sp = pd.concat(spf).groupby(["sel", "pred", "k"]).spearman.mean().reset_index()
    desc = parse_scheme(scheme)
    if dsn == "mteb_sparse": desc["history"] = "sparse (observed cells only, as released; nothing dropped)"
    nseeds = d.seed.nunique()
    # per-case file (complete): every row of every seed
    percase.setdefault(dsn, []).append(d.assign(experiment=scheme))
    d["rho_model"] = d["rho_model"].astype(float)
    g = d.groupby(["seed", "model_idx", "sel", "pred", "k"]).agg(
        sse=("sse", "mean"), sse_std=("sse_std", "mean"), sae=("sae", "mean"), sae_std=("sae_std", "mean"), n=("n_tgt", "mean"),
        rho=("rho_model", "mean")).reset_index()
    g["rho_ok"] = g.rho.notna().astype(float); g["rho"] = g.rho.fillna(0.0)
    g = g.groupby(["model_idx", "sel", "pred", "k"]).agg(
        sse=("sse", "sum"), sse_std=("sse_std", "sum"), sae=("sae", "sum"), sae_std=("sae_std", "sum"), n=("n", "sum"),
        rho=("rho", "sum"), rho_n=("rho_ok", "sum")).reset_index()
    models = np.sort(g.model_idx.unique()); mi = {m: i for i, m in enumerate(models)}
    cfg = g[["sel", "pred", "k"]].drop_duplicates().reset_index(drop=True)
    ci = {tuple(r): i for i, r in enumerate(cfg.itertuples(index=False))}
    shp = (len(cfg), len(models))
    A = {c: np.zeros(shp) for c in ["sse", "sse_std", "sae", "sae_std", "n", "rho", "rho_n"]}
    ix = np.array([ci[(a, b, c)] for a, b, c in zip(g.sel, g.pred, g.k)]); jx = g.model_idx.map(mi).values
    for c in A: A[c][ix, jx] = g[c].values
    Wb = rng.multinomial(len(models), np.ones(len(models)) / len(models), size=B).T.astype(float)    # models x B
    W1 = np.ones((len(models), 1))
    def ratio(num, den, w=W1):
        return (A[num] @ w) / np.maximum(A[den] @ w, 1e-12)
    def rho_stat(w):   # mean over models of per-model mean rho (models with at least one defined rho)
        pm = A["rho"] / np.maximum(A["rho_n"], 1)
        ok = (A["rho_n"] > 0).astype(float)
        return (pm * ok) @ w / np.maximum(ok @ w, 1e-12), (ok @ w) > 0
    stats = {}   # metric -> (point [cfg], boot [cfg x B])
    stats["rmse_raw"] = (np.sqrt(ratio("sse", "n")[:, 0]), np.sqrt(ratio("sse", "n", Wb)))
    stats["rmse_std"] = (np.sqrt(ratio("sse_std", "n")[:, 0]), np.sqrt(ratio("sse_std", "n", Wb)))
    stats["mae"] = (ratio("sae", "n")[:, 0], ratio("sae", "n", Wb))
    stats["mae_std"] = (ratio("sae_std", "n")[:, 0], ratio("sae_std", "n", Wb))
    rp, rpok = rho_stat(W1); rb, _ = rho_stat(Wb)
    stats["spearman_per_model"] = (np.where(rpok[:, 0], rp[:, 0], np.nan), rb)
    mse_std = stats["rmse_std"][0] ** 2; mse_std_b = stats["rmse_std"][1] ** 2
    # gap closed
    mean_ix = np.array([ci.get((s, "mean", k), -1) for s, k in zip(cfg.sel, cfg.k)])
    lobo_ix = np.array([ci.get(("LOBO", p, -1), -1) if s != "LOBO" else -1 for s, p in zip(cfg.sel, cfg.pred)])
    gc = np.full(len(cfg), np.nan); gcb = np.full((len(cfg), B), np.nan)
    for i in range(len(cfg)):
        m, l = mean_ix[i], lobo_ix[i]
        if m < 0 or l < 0 or cfg.pred[i] == "mean" or cfg.k[i] <= 0: continue
        gc[i] = (mse_std[m] - mse_std[i]) / max(mse_std[m] - mse_std[l], 1e-9)
        gcb[i] = (mse_std_b[m] - mse_std_b[i]) / np.maximum(mse_std_b[m] - mse_std_b[l], 1e-9)
    stats["gap_closed"] = (gc, gcb)
    n_models = (A["n"] > 0).sum(1); n_tg = A["n"].sum(1) / nseeds
    rows = []
    for metric, (pt, bt) in stats.items():
        lo = np.nanpercentile(bt, 2.5, axis=1); hi = np.nanpercentile(bt, 97.5, axis=1)
        for i in range(len(cfg)):
            if np.isnan(pt[i]): continue
            rows.append((cfg.sel[i], cfg.pred[i], int(cfg.k[i]), metric, pt[i], lo[i], hi[i], int(n_models[i]), float(n_tg[i])))
    c = pd.DataFrame(rows, columns=["selector", "predictor", "k", "metric", "value", "ci_lo", "ci_hi", "n_heldout_models", "n_targets_total"])
    # per-benchmark spearman (no CI)
    sp = sp[sp.pred != "mean"]     # constant predictor: rank correlation undefined
    spr = sp.rename(columns={"sel": "selector", "pred": "predictor"}).assign(metric="spearman_per_bench", value=lambda x: x.spearman,
                                                                           ci_lo=np.nan, ci_hi=np.nan, n_heldout_models=len(models), n_targets_total=np.nan)
    c = pd.concat([c, spr[c.columns]])
    # explicit k = 0 rows: column-mean predictor on the (random, k = 1) cases
    r1 = c[(c.selector == "random") & (c.predictor == "mean") & (c.k == min(c[c.k > 0].k)) & c.metric.isin(["rmse_raw", "rmse_std", "mae", "mae_std"])].copy()
    r1["selector"] = "none"; r1["k"] = 0
    c = pd.concat([c, r1])
    c["experiment"] = scheme; c["dataset"] = dsn; c["n_seeds"] = nseeds
    for kk, v in desc.items(): c[kk] = v
    c["experiment_kind"] = kind(desc, dsn)
    curves.setdefault(dsn, []).append(c)
    # paired gaps: same targets only (fixed target set); on the models both configurations cover
    if "tgt" in scheme or desc["target_type"]:
        pairs = []
        sels = sorted({s for (s, _, _) in ci if s != "LOBO"}); preds_ = sorted({p for (_, p, _) in ci if p != "LOBO"})
        ks = sorted({k for (_, _, k) in ci if k > 0})
        for k in ks:
            for p in preds_:
                if ("random", p, k) not in ci: continue
                for s in sels:
                    if s != "random" and (s, p, k) in ci: pairs.append(((s, p, k), ("random", p, k), "selector"))
            for s in sels:
                for p in preds_:
                    if p in ("fa",): continue
                    if (s, "fa", k) in ci and (s, p, k) in ci: pairs.append(((s, "fa", k), (s, p, k), "predictor"))
        for a_, b_, what in pairs:
            ia, ib = ci[a_], ci[b_]
            both = ((A["n"][ia] > 0) & (A["n"][ib] > 0)).astype(float)
            if both.sum() < 5: continue
            w1 = both[:, None]; wb = Wb * both[:, None]
            ma = (A["sse_std"][ia] @ w1) / (A["n"][ia] @ w1); mb = (A["sse_std"][ib] @ w1) / (A["n"][ib] @ w1)
            mab = (A["sse_std"][ia] @ wb) / np.maximum(A["n"][ia] @ wb, 1e-12); mbb = (A["sse_std"][ib] @ wb) / np.maximum(A["n"][ib] @ wb, 1e-12)
            for metric, pt, bt in (("mse_std_diff", ma[0] - mb[0], mab - mbb), ("rmse_std_diff", np.sqrt(ma[0]) - np.sqrt(mb[0]), np.sqrt(mab) - np.sqrt(mbb)),
                                   ("mse_std_ratio", ma[0] / mb[0], mab / np.maximum(mbb, 1e-12))):
                pairs_row = dict(dataset=dsn, experiment=scheme, comparison=what, method_a=f"{a_[0]}|{a_[1]}", method_b=f"{b_[0]}|{b_[1]}", k=a_[2],
                                 metric=metric, gap=pt, ci_lo=np.percentile(bt, 2.5), ci_hi=np.percentile(bt, 97.5),
                                 significant=bool(np.percentile(bt, 2.5) > (1 if "ratio" in metric else 0) or np.percentile(bt, 97.5) < (1 if "ratio" in metric else 0)),
                                 n_heldout_models=int(both.sum()))
                paired.setdefault(dsn, []).append(pairs_row)
    # k*: smallest k closing theta of the gap, and smallest k within (1+eps) of the LOBO floor (MSE_std)
    ks = sorted({k for (_, _, k) in ci if k > 0})
    for sel in sorted({s for (s, _, _) in ci if s != "LOBO"}):
        for pred in sorted({p for (s, p, _) in ci if s == sel and p != "mean"}):
            lo = ci.get(("LOBO", pred, -1))
            if lo is None: continue
            G = np.full((len(ks), B + 1), np.nan); E = np.full((len(ks), B + 1), np.nan)
            for a, k in enumerate(ks):
                i, m = ci.get((sel, pred, k)), ci.get((sel, "mean", k))
                if i is None or m is None: continue
                G[a, 0] = (mse_std[m] - mse_std[i]) / max(mse_std[m] - mse_std[lo], 1e-9)
                G[a, 1:] = (mse_std_b[m] - mse_std_b[i]) / np.maximum(mse_std_b[m] - mse_std_b[lo], 1e-9)
                E[a, 0] = mse_std[i] / mse_std[lo]; E[a, 1:] = mse_std_b[i] / mse_std_b[lo]
            for crit, th_list, M_ in (("gap_closed>=theta", THETAS, G), ("MSE<=(1+eps)*LOBO", EPS, E)):
                for th in th_list:
                    sign = (lambda col: col >= th) if crit.startswith("gap") else (lambda col: col <= 1 + th)
                    def kst(col):
                        ok = np.where(sign(col) & ~np.isnan(col))[0]
                        return ks[ok[0]] if len(ok) else np.nan
                    pt = kst(M_[:, 0]); bs = np.array([kst(M_[:, b]) for b in range(1, B + 1)])
                    kstar_rows.append((dsn, scheme, desc["holdout"], desc["history"], sel, pred, crit, th, pt,
                                       np.nanpercentile(bs, 2.5) if np.isfinite(bs).any() else np.nan,
                                       np.nanpercentile(bs, 97.5) if np.isfinite(bs).any() else np.nan, float(np.isnan(bs).mean()), max(ks)))
    print(dsn, scheme, len(models), "models", nseeds, "seeds", flush=True)

# ------------------------------------------------------------------ write
desc_rows = []
for dsn, lst in curves.items():
    c = pd.concat(lst)
    main = c[c.experiment_kind.isin(["main", "category_targets", "ablation_history_sparsity", "baseline_softimpute"])]
    abl = c[c.experiment_kind.str.startswith("ablation") & (c.experiment_kind != "ablation_history_sparsity")]
    cols = ["dataset", "experiment", "experiment_kind", "holdout", "history", "targets", "tgt_frac", "target_type", "hist_mask", "selector", "predictor", "k",
            "metric", "value", "ci_lo", "ci_hi", "n_heldout_models", "n_targets_total", "n_seeds"]
    main[cols].to_csv(f"{out}/curves_{dsn}.csv", index=False)
    if len(abl):
        abl[cols + ["M_train", "N_bench", "fixed_rank", "fixed_tau"]].to_csv(f"{out}/ablations_{dsn}.csv", index=False)
for dsn, lst in paired.items():
    pd.DataFrame(lst).to_csv(f"{out}/paired_gap_{dsn}.csv", index=False)
pd.DataFrame(kstar_rows, columns=["dataset", "experiment", "holdout", "history", "selector", "predictor", "criterion", "threshold", "k_star", "ci_lo", "ci_hi",
                                  "frac_boot_never_reached", "k_max_evaluated"]).to_csv(f"{out}/kstar.csv", index=False)
exps = pd.concat([pd.concat(l) for l in curves.values()]).groupby(["dataset", "experiment", "experiment_kind", "holdout", "history", "targets"]).agg(
    n_seeds=("n_seeds", "first"), n_heldout_models=("n_heldout_models", "max")).reset_index()
exps.to_csv(f"{out}/experiments.csv", index=False)      # one row per experiment: what was run, on how many seeds
os.makedirs(f"{out}/per_case", exist_ok=True)
for dsn, lst in percase.items():
    pd.concat(lst).to_parquet(f"{out}/per_case/per_case_{dsn}.parquet", index=False, compression="zstd")
print("tables written")
