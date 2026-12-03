"""Pooled headline of every method against the random mean, and of every ablation arm against the random mean and against the
default arm (analysis request #7; same pooling as 44_m_endpoint.py: mean over a suite's benchmarks and over n in {50, 100} of
0.5 log(MSE_a / MSE_b), joint bootstrap over test-model names, B = 500, unit = (split, model)).
  python -I code/scripts/47_headline_all.py RESULTS_DIR OUT_DIR
RESULTS_DIR has summary/units.parquet-style `units.parquet`, best_baseline.parquet.  Writes OUT_DIR/{headline_all,headline_all_per_benchmark}.csv
  table = 'methods'   method (variant main; confirm_* for family2) vs random_mean
  table = 'ablation'  arm variant (abl_*) of the same method vs random_mean (main) and vs the same method in the default arm (main)
model_only has no item sample (n = 0): it is paired with the random mean at each n."""
import sys, os, importlib.util
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("m44", os.path.join(HERE, "44_m_endpoint.py")); m44 = importlib.util.module_from_spec(spec); spec.loader.exec_module(m44)
B = 500
HEAD_N = (50, 100)
OPENLLM = m44.OPENLLM
METHODS = ["model_only", "reg_random", "aipw_published", "strat_prop", "strat_neyman", "anchor", "irt_anchor", "metabench", "best_baseline",
           "plugin_n", "aipw_crossfit", "plugin_n1", "twophase_uniform", "twophase_neyman_shared_a0.2", "twophase_neyman_adaptive_a0.2", "oracle_pi_a0.2",
           "sel_s1_plugin", "sel_s2_plugin", "sel_s3_plugin", "sel_s1_aipw", "sel_s2_aipw", "sel_s3_aipw", "se_anchor_plugin", "se_anchor_aipw", "se_metabench_plugin", "se_metabench_aipw"]
ABL_METHODS = ["plugin_n", "aipw_crossfit", "plugin_n1", "twophase_uniform", "twophase_neyman_shared_a0.2", "twophase_neyman_adaptive_a0.2", "oracle_pi_a0.2"]
ABL_VARIANTS = ["abl_n1_0.25", "abl_n1_0.75", "abl_strat", "abl_dopt", "abl_ridge", "abl_lr", "abl_src"]
PROTOS = ["topk", "family", "family2", "bp_extrap", "random"]


def suite_of(b): return "openllm" if b in OPENLLM else "helm"


def series(U, best, b, proto, method, variant=None):
    """units (indexed by split_id, model) of a method in a benchmark/protocol; `variant` overrides the default variant"""
    if variant is not None:
        s = U[(U.benchmark == b) & (U.protocol == proto) & (U.variant == variant) & (U.method == method)]
        return s if len(s) else None
    if method.startswith(("sel_", "se_")):               # arm S: variants sel / sel_existing (confirm_* on family2)
        v = ("confirm_" if proto == "family2" else "") + ("sel" if method.startswith("sel_") else "sel_existing")
        s = U[(U.benchmark == b) & (U.protocol == proto) & (U.variant == v) & (U.method == method)]
        return s if len(s) else None
    s = m44.get_series(U, best, b, proto, method)
    return s if s is not None and len(s) else None


def pair_n(a, r, n, a_n=None):
    a = a[a.n == (n if a_n is None else a_n)].set_index(["split_id", "model"]); r = r[r.n == n].set_index(["split_id", "model"])
    j = a.index.intersection(r.index)
    return a.loc[j], r.loc[j]


def build(U, best, proto, a_of, r_of, benches, nid):
    """tabs[(b, n)] = (ids, se_a, se_r) for one comparison; a_of(b), r_of(b) give the two series"""
    tabs = {}
    for b in benches:
        a, r = a_of(b), r_of(b)
        if a is None or r is None: continue
        for n in (25, 50, 100, 200):
            x, y = pair_n(a, r, n, a_n=0 if a.method.iloc[0] == "model_only" else None)
            if len(x) == 0: continue
            tabs[(b, n)] = (np.array([nid[m] for m in x.index.get_level_values(1)]), x.se.to_numpy(), y.se.to_numpy())
    return tabs


def head_rows(tabs, nid, rng, meta, per_rows):
    out = []
    for (b, n), (ids, sa, sb) in tabs.items():
        idx = rng.integers(0, len(ids), size=(B, len(ids)))
        rr = np.sqrt(sa[idx].mean(1) / sb[idx].mean(1))
        per_rows.append(dict(meta, benchmark=b, suite=suite_of(b), n=n, units=len(ids), rmse_a=float(np.sqrt(sa.mean())), rmse_b=float(np.sqrt(sb.mean())),
                             ratio=float(np.sqrt(sa.mean() / sb.mean())), lo=np.percentile(rr, 2.5), hi=np.percentile(rr, 97.5), se_logratio=float(np.std(np.log(rr), ddof=1))))
    for suite in ("openllm", "helm"):
        sel = {k: v for k, v in tabs.items() if suite_of(k[0]) == suite}
        if not sel: continue
        for label, ns in [("pooled", HEAD_N)] + [(f"n={n}", (n,)) for n in (25, 50, 100, 200)]:
            tt = [v for k, v in sel.items() if k[1] in ns]
            if not tt: continue
            e, lo, hi, se = m44.jb(tt, nid, rng, m44.stat_fun)
            pb = []
            for b in {k[0] for k in sel}:
                xs = [(v[1].mean(), v[2].mean()) for k, v in sel.items() if k[0] == b and k[1] in ns]
                if xs: pb.append(np.exp(np.mean([0.5 * np.log(x / y) for x, y in xs])))
            out.append(dict(meta, suite=suite, pooling=label, benchmarks=len(pb), geomean_rmse_ratio=e, lo=lo, hi=hi, se_logratio=se,
                            min_detectable_ratio=float(np.exp(-2.8 * se)), bench_ratio_min=min(pb), bench_ratio_max=max(pb), benchmarks_worse=int(sum(x > 1 for x in pb))))
    return out


def main(res, out):
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(0)
    U = pd.read_parquet(f"{res}/units.parquet"); best = pd.read_parquet(f"{res}/best_baseline.parquet")
    head, per = [], []
    for proto in PROTOS:
        benches = sorted(U[U.protocol == proto].benchmark.unique())
        names = sorted(U[U.protocol == proto].model.unique()); nid = {x: i for i, x in enumerate(names)}
        rand = {b: series(U, best, b, proto, "random_mean") for b in benches}
        cache = {}
        def get(b, m, v=None):
            k = (b, m, v)
            if k not in cache: cache[k] = series(U, best, b, proto, m, v)
            return cache[k]
        for m in METHODS:
            tabs = build(U, best, proto, lambda b: get(b, m), lambda b: rand[b], benches, nid)
            if tabs: head += head_rows(tabs, nid, rng, dict(table="methods", protocol=proto, method=m, variant="default", reference="random_mean"), per)
        if proto not in ("topk", "family"): continue
        for v in ABL_VARIANTS:
            for m in ABL_METHODS:
                a_of = lambda b: get(b, m, v)
                for ref, r_of in (("random_mean", lambda b: rand[b]), ("default", lambda b: get(b, m, "main" if proto != "family2" else "confirm_main"))):
                    tabs = build(U, best, proto, a_of, r_of, benches, nid)
                    if tabs: head += head_rows(tabs, nid, rng, dict(table="ablation", protocol=proto, method=m, variant=v, reference=ref), per)
        print(proto, "done", flush=True)
    pd.DataFrame(head).to_csv(f"{out}/headline_all.csv", index=False)
    pd.DataFrame(per).to_csv(f"{out}/headline_all_per_benchmark.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
