"""Export the cell files (npz, one per variant x benchmark x protocol x split x n) to the parquet result files read by
figure code (layout: the figure data contract) plus the diagnostics files.

  python -I code/scripts/30_export.py CELLROOT OUTDIR [COMMIT]

Writes OUTDIR/draws/benchmark=<id>/part-*.parquet (a dataset; read with pd.read_parquet("OUTDIR/draws")) and
OUTDIR/{models,gate,diag_v,decomp}.parquet, settings.json and OUTDIR/settings.json.
Columns beyond the contract (documented in results/README.md): variant, predictor, alpha, n_nominal (the cell's n; `n` is the number of items
actually run on the test model, which differs for metabench).
"""
import sys, os, glob, json, re, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import numpy as np, pandas as pd
import pyarrow as pa, pyarrow.parquet as pq
from bpred import data, splits

Z90 = 1.6448536269514722
OPENLLM = ["mmlu_pro", "bbh", "gpqa", "ifeval", "musr", "arc_challenge", "openllm_math"]
SUITE = {b: "openllm" for b in OPENLLM}
PROTO = {"extrap": "topk", "interp_family": "family", "bp_interp": "random", "interp_family2": "family2", "bp_extrap": "bp_extrap"}
NAME = {"rand_mean": "random_mean", "model_only": "model_only", "reg_learn": "reg_random", "aipw_bp": "aipw_published",
        "crossfit_n": "aipw_crossfit", "plugin_n": "plugin_n", "plugin_n1": "plugin_n1", "tp_uniform": "twophase_uniform",
        "anchor": "anchor", "irt_anchor": "irt_anchor", "metabench": "metabench",
        "strat_prop": "strat_prop", "strat_neyman": "strat_neyman",
        **{f"sel_{a}_{e}": f"sel_{a}_{e}" for a in ("s1", "s2", "s3") for e in ("plugin", "aipw")},
        **{f"se_{a}_{e}": f"se_{a}_{e}" for a in ("anchor", "metabench") for e in ("plugin", "aipw")}}
def method_name(k):
    if k in NAME: return NAME[k]
    m = re.fullmatch(r"tp_(shared|adapt|oracle)_a([0-9.]+)", k)
    if m:
        base = {"shared": "twophase_neyman_shared", "adapt": "twophase_neyman_adaptive", "oracle": "oracle_pi"}[m.group(1)]
        return f"{base}_a{m.group(2)}"
    raise KeyError(k)
SKIP = ("src", "tst", "N", "n", "pred", "n1_frac", "s1_arm", "theta", "hyper_idx")
def point_keys(z):
    return [k for k in z.files if k not in SKIP and not k.endswith(("_var", "_bslo", "_bshi", "_eb"))
            and not (k.endswith("_n") and k[:-2] in z.files) and not k.startswith(("hr_", "dg_", "info_"))]

_names = {}
def names_of(b):
    if b not in _names:
        X, nm = data.load(b); _names[b] = (X.shape[1], X.mean(1), nm)
    return _names[b]

VARIANT = {"main": ("default", "auto"), "bp_extrap": ("default", "auto"), "abl_ridge": ("default", "ridge"), "abl_lr": ("default", "lowrank"),
           "abl_n1_0.25": ("n1=0.25", "auto"), "abl_n1_0.75": ("n1=0.75", "auto"), "abl_strat": ("s1=strat", "auto"),
           "abl_dopt": ("s1=dopt", "auto"), "abl_src": ("n1=0", "none"), "baselines": ("default", "none"), "strat": ("default", "none"),
           "sel": ("default", "auto"), "sel_existing": ("default", "auto"),
           "confirm_main": ("default", "auto"), "confirm_sel": ("default", "auto"), "confirm_sel_existing": ("default", "auto"), "confirm_baselines": ("default", "none"), "confirm_strat": ("default", "none")}
NOT_DRAWS = ("ic", "confirm_ic", "ir", "s3c")      # inner-CV csv files and the S3 control cells have their own summaries (42_s3_analysis.py)
DROP = ()                                 # every method stored in the cells is exported (plugin_n1 = pilot-cost arm of claim M)
CAT = lambda: pa.dictionary(pa.int16(), pa.string())
# `benchmark` is the hive partition (directory benchmark=<id>), not a column of the files
SCHEMA = pa.schema([
    ("variant", CAT()), ("suite", CAT()), ("N", pa.int32()), ("protocol", CAT()), ("split_id", pa.int8()),
    ("method", CAT()), ("alpha", pa.float32()), ("predictor", CAT()), ("n", pa.int16()), ("n_nominal", pa.int16()), ("model", CAT()), ("draw", pa.int16()),
    ("estimate", pa.float32()), ("truth", pa.float32()), ("lo90", pa.float32()), ("hi90", pa.float32()), ("interval", CAT())])
INTERVAL_METHODS = ("random_mean", "aipw_crossfit", "twophase_uniform", "twophase_neyman_shared", "twophase_neyman_adaptive")


def split_alpha(k):
    m = re.fullmatch(r"(tp_(?:shared|adapt|oracle))_a([0-9.]+)", k)
    return (m.group(1), float(m.group(2))) if m else (k, np.nan)


def cell_rows(variant, bench, proto, split, n, z, models):
    """One long table per cell file: one row per (method, test model, draw, interval kind). A method with several interval kinds has one
    row per kind with the same estimate (`interval` in wald / bootstrap / bernstein; empty for methods without an interval).
    Bootstrap/Bernstein rows are written only for the methods the interval claim compares (INTERVAL_METHODS) and alpha = 0.2."""
    N, _, _ = names_of(bench)
    vlab, plab = VARIANT[variant]
    D, T = z[point_keys(z)[0]].shape
    truth = z["theta"].astype(np.float32)
    parts = []
    def add(k, m, alpha, nn, est, lo, hi, itv):
        Dm = est.shape[0]
        parts.append(pd.DataFrame({
            "variant": vlab, "suite": SUITE.get(bench, "helm"), "N": N, "protocol": PROTO[proto], "split_id": split, "method": m, "alpha": alpha,
            "predictor": plab, "n": nn, "n_nominal": int(z["n"]), "model": np.tile(models, Dm), "draw": np.repeat(np.arange(Dm, dtype=np.int16), T),
            "estimate": est.reshape(-1), "truth": np.tile(truth, Dm), "lo90": lo, "hi90": hi, "interval": itv}))
    for k in point_keys(z):
        base, alpha = split_alpha(k)
        m = {"tp_shared": "twophase_neyman_shared", "tp_adapt": "twophase_neyman_adaptive", "tp_oracle": "oracle_pi"}.get(base) or method_name(base)
        if m in DROP: continue
        est = z[k].astype(np.float32)
        nn = int(z[k + "_n"].mean()) if k + "_n" in z.files else int(z["n"])      # metabench realises fewer than n items
        if m == "model_only": nn = 0                                               # no item is run on the test model
        nan = np.full(est.size, np.nan, np.float32); have = False
        if k + "_var" in z.files:
            sd = np.sqrt(np.maximum(z[k + "_var"].astype(np.float64), 0))
            add(k, m, alpha, nn, est, (est - Z90 * sd).reshape(-1).astype(np.float32), (est + Z90 * sd).reshape(-1).astype(np.float32), "wald"); have = True
        extra = m in INTERVAL_METHODS and (np.isnan(alpha) or alpha == 0.2)
        if k + "_bslo" in z.files and (extra or not have):     # rescaled bootstrap of the deviations: basic interval [est - q95, est - q05]
            add(k, m, alpha, nn, est, (est - z[k + "_bshi"]).reshape(-1), (est - z[k + "_bslo"]).reshape(-1), "bootstrap"); have = True
        if k + "_eb" in z.files and extra:
            eb = z[k + "_eb"].astype(np.float32)
            add(k, m, alpha, nn, est, (est - eb).reshape(-1), (est + eb).reshape(-1), "bernstein")
        if not have:
            add(k, m, alpha, nn, est, nan, nan, "")
    return pd.concat(parts, ignore_index=True)


def main(root, out, commit="unknown"):
    os.makedirs(out, exist_ok=True)
    wr = {}
    def writer(bench, grp):       # draws/benchmark=<id>/part-<variant>-<protocol>.parquet
        k = (bench, grp)
        if k not in wr:
            os.makedirs(f"{out}/draws/benchmark={bench}", exist_ok=True)
            wr[k] = pq.ParquetWriter(f"{out}/draws/benchmark={bench}/part-{grp}.parquet", SCHEMA, compression="zstd", compression_level=9)
        return wr[k]
    models_rows, gate_rows, diag_rows, dec_rows, files = [], [], [], [], []
    seen_model_only = set()
    for variant in sorted(v for v in os.listdir(root) if v not in NOT_DRAWS):
        for f in sorted(glob.glob(f"{root}/{variant}/*/*.npz")):
            bench = f.split("/")[-2]; fn = os.path.basename(f)
            base = re.sub(r"^(bpm|sp|sel|se)_", "", fn)
            m = re.fullmatch(r"(\w+?)_s(\d+)_n(\d+)\.npz", base)
            proto, split, n = m.group(1), int(m.group(2)), int(m.group(3))
            z = np.load(f)
            N, acc, nm = names_of(bench)
            tst = z["tst"]; src = z["src"]
            models = np.array([nm[i] if nm is not None else f"m{i}" for i in tst])
            tbl = cell_rows(variant, bench, proto, split, n, z, models)
            mo = (variant, bench, proto, split)                      # model_only is a constant: keep draw 0 of the first n only
            tbl = tbl.loc[(tbl.method != "model_only") | ((tbl.draw == 0) & (mo not in seen_model_only))]
            seen_model_only.add(mo)
            writer(bench, f"{VARIANT[variant][0]}-{VARIANT[variant][1]}-{variant}-{PROTO[proto]}").write_table(pa.Table.from_pandas(tbl, schema=SCHEMA, preserve_index=False))
            files.append(dict(file=os.path.relpath(f, root), variant=variant, benchmark=bench, protocol=PROTO[proto], split=split, n=n,
                              D=int(z[point_keys(z)[0]].shape[0]), T=int(len(tst)), Ms=int(len(src)), pred=str(z["pred"]) if "pred" in z.files else "baseline"))
            if variant in ("baselines", "strat", "sel", "sel_existing", "confirm_baselines", "confirm_strat") or "hr_var_uniform" not in z.files:
                continue
            n1f = float(z["n1_frac"]); s1 = str(z["s1_arm"])
            key = dict(variant=VARIANT[variant][0], benchmark=bench, protocol=PROTO[proto], split_id=split, n=n, predictor=VARIANT[variant][1], n1_frac=n1f, s1_arm=s1)
            # gate: per-unit means over draws (draws x models arrays)
            dm = lambda k: z[k].astype(np.float64).mean(0)                    # per test model
            gate_rows.append(dict(key, ratio_src_draws=z["hr_ratio_src"][:, 0].astype(np.float64), ratio_oracle_units=dm("hr_ratio_oracle")))
            for q in sorted(int(k.split('_q')[1]) for k in z.files if k.startswith('dg_v_src_q')):
                for j, mdl in enumerate(models):
                    diag_rows.append(dict(key, difficulty_bin=q, model=mdl, v_source=float(z[f"dg_v_src_q{q}"][:, j].mean()), v_true=float(z[f"dg_r2_test_q{q}"][:, j].mean())))
            for j, mdl in enumerate(models):
                r = dict(key, model=mdl, N=N)
                for k in z.files:
                    if k.startswith("hr_var_"): r["V_" + k[7:]] = float(z[k][:, j].mean()) / N ** 2     # Poisson-form variance of theta-hat
                for k in ("tp_uniform", "tp_shared_a0.5", "tp_adapt_a0.5", "tp_oracle_a0.5", "tp_shared_a0.2", "tp_adapt_a0.2", "tp_oracle_a0.2"):
                    if k in z.files:
                        e = z[k][:, j].astype(np.float64)
                        r["empvar_" + k] = float(e.var(ddof=1)); r["mse_" + k] = float(((e - float(z["theta"][j])) ** 2).mean())
                dec_rows.append(r)
        print("exported", variant, flush=True)
    for w in wr.values(): w.close()
    # models.parquet: from the cells of any variant (src/tst are identical across variants)
    mrows = {}
    for f in sorted(f for v in os.listdir(root) if v not in NOT_DRAWS for f in glob.glob(f"{root}/{v}/*/*.npz")):
        bench = f.split("/")[-2]; base = re.sub(r"^(bpm|sp|sel|se)_", "", os.path.basename(f))
        m = re.fullmatch(r"(\w+?)_s(\d+)_n(\d+)\.npz", base); proto, split = m.group(1), int(m.group(2))
        k = (bench, PROTO[proto], split)
        if k in mrows: continue
        z = np.load(f); N, acc, nm = names_of(bench)
        grp = data.groups(nm) if nm is not None else None
        order = np.argsort(np.argsort(-acc))
        for role, idx in (("source", z["src"]), ("test", z["tst"])):
            for i in idx:
                mrows[k] = mrows.get(k, []) + [dict(benchmark=bench, protocol=PROTO[proto], split_id=split, model=nm[i] if nm is not None else f"m{i}", role=role,
                                                    family=grp[i] if grp is not None else "", score=float(acc[i]), rank=int(order[i]) + 1, n_source=int(len(z["src"])))]
    pd.DataFrame([r for v in mrows.values() for r in v]).to_parquet(f"{out}/models.parquet", index=False)
    # gate.parquet: pooled over splits/draws; bootstrap over draws (source) / over test models (oracle)
    rng = np.random.default_rng(0)
    G = pd.DataFrame([{k: v for k, v in r.items() if k not in ("ratio_src_draws", "ratio_oracle_units")} | dict(src=r["ratio_src_draws"], orc=r["ratio_oracle_units"]) for r in gate_rows])
    out_rows = []
    if len(G):
        for (variant, bench, proto, pred, n1f, s1), g in G.groupby(["variant", "benchmark", "protocol", "predictor", "n1_frac", "s1_arm"], dropna=False):
            def boot(vals_list, B=500):
                est = np.mean(np.concatenate(vals_list)); bs = []
                allv = np.concatenate(vals_list)
                for _ in range(B): bs.append(allv[rng.integers(0, len(allv), len(allv))].mean())
                return est, np.percentile(bs, 2.5), np.percentile(bs, 97.5)
            for kind, col in (("source_lomo", "src"), ("oracle", "orc")):
                per_n = {}
                for n, gn in g.groupby("n"):
                    e, lo, hi = boot(list(gn[col])); per_n[n] = e
                    out_rows.append(dict(benchmark=bench, protocol=proto, predictor=pred, kind=kind, n=int(n), n1_frac=n1f, s1_arm=s1, variant=variant, ratio=e, lo=lo, hi=hi))
                out_rows.append(dict(benchmark=bench, protocol=proto, predictor=pred, kind=kind, n=0, n1_frac=n1f, s1_arm=s1, variant=variant,
                                     ratio=float(np.mean(list(per_n.values()))), lo=np.nan, hi=np.nan))      # n=0: unweighted mean over the n grid (gate decision value)
    pd.DataFrame(out_rows).to_parquet(f"{out}/gate.parquet", index=False)
    pd.DataFrame(diag_rows).to_parquet(f"{out}/diag_v.parquet", index=False)
    pd.DataFrame(dec_rows).to_parquet(f"{out}/decomp.parquet", index=False)
    json.dump(dict(code_commit=commit, cell_files=files, z90=Z90, bootstrap_B_in_cells=200, draws_main=200,
                   note="see results/README.md and results/protocol_frozen.md"), open(f"{out}/settings.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "unknown")
