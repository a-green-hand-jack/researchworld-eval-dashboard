"""Best of ALL existing methods (`best_existing_all`) and the tuned `reg_random` (analysis request #10; Addendum A5 of protocol_frozen.md).
  python -I code/scripts/50_reference_all.py UNITS.parquet BEST_BASELINE_ALL.parquet REG_INNER_DIR REG_OUTER_DIR OUT_DIR
`best_existing_all`: per cell (benchmark, protocol, split, n) the candidate among anchor, irt_anchor, metabench, strat_prop, strat_neyman (inner scores of
17_inner_cv.py) and reg_random, aipw_published (inner scores of 23_reg_estimators.py `inner`) with the smallest source-only inner RMSE (ties: that order);
its outer units are the chosen candidate's own units.  Pooling as everywhere: mean of 0.5 log(MSE_a/MSE_b) over a suite's benchmarks and over n in {50, 100},
joint bootstrap over model names, 500 replicates (per-n rows for every n of the protocol).
Writes OUT_DIR/{reference_all_headline,reference_all_per_benchmark,reference_all_choices,reg_tuned_headline,reg_tuned_per_benchmark,reg_tuned_alpha}.csv"""
import sys, os, glob, importlib.util
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, fn)); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
m44 = _load("m44", "44_m_endpoint.py"); m47 = _load("m47", "47_headline_all.py")
CAND7 = ["anchor", "irt_anchor", "metabench", "strat_prop", "strat_neyman", "reg_random", "aipw_published"]
PROTO = {"extrap": "topk", "interp_family": "family", "interp_family2": "family2"}


def main(units_f, bb_all, reg_inner, reg_outer, out):
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(0)
    U = pd.read_parquet(units_f)
    bb = pd.read_parquet(bb_all)
    inner = bb[["benchmark", "protocol", "split_id", "n", "method", "source_cv_rmse"]]
    ri = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{reg_inner}/*.csv"))], ignore_index=True)
    ri["protocol"] = ri.protocol.map(PROTO); ri = ri.rename(columns={"split": "split_id", "inner_rmse": "source_cv_rmse"})
    inner = pd.concat([inner, ri[["benchmark", "protocol", "split_id", "n", "method", "source_cv_rmse"]]], ignore_index=True)
    inner = inner[inner.method.isin(CAND7) & inner.protocol.isin(["topk", "family", "family2"])]
    # tuned reg_random units
    ro = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{reg_outer}/*.csv"))], ignore_index=True); ro["protocol"] = ro.protocol.map(PROTO)
    ro.to_parquet(f"{out}/reg_outer_units.parquet", index=False)
    chosen_rows, parts, series = [], {}, {}
    for (b, proto), g_bp in inner.groupby(["benchmark", "protocol"]):
        u = U[(U.benchmark == b) & (U.protocol == proto)]
        for m in CAND7:
            s = m44.get_series(U, pd.DataFrame(columns=["benchmark", "protocol", "split_id", "n", "method"]), b, proto, m)
            if s is not None and len(s): series[(b, proto, m)] = s
    for (b, proto, sp, n), g in inner.groupby(["benchmark", "protocol", "split_id", "n"]):
        sc = g.set_index("method").source_cv_rmse
        if set(CAND7) - set(sc.index): print("incomplete inner scores", b, proto, sp, n, sorted(set(CAND7) - set(sc.index))); continue
        if any((b, proto, m) not in series for m in CAND7): print("missing outer series", b, proto, sp, n); continue
        ch = min(CAND7, key=lambda m: (sc[m], CAND7.index(m)))
        s = series[(b, proto, ch)]; s = s[(s.split_id == sp) & (s.n == n)]
        if len(s) == 0: print("missing cell units", b, proto, sp, n, ch); continue
        parts.setdefault((b, proto), []).append(s.assign(chosen=ch))
        chosen_rows.append(dict(benchmark=b, protocol=proto, split_id=sp, n=n, chosen=ch, inner_rmse=float(sc[ch])))
    pd.DataFrame(chosen_rows).assign(suite=lambda d: d.benchmark.map(m44.suite_of)).to_csv(f"{out}/reference_all_cells.csv", index=False)
    ch = pd.DataFrame(chosen_rows).assign(suite=lambda d: d.benchmark.map(m44.suite_of))
    ch.groupby(["protocol", "suite", "n", "chosen"]).size().rename("cells").reset_index().to_csv(f"{out}/reference_all_choices.csv", index=False)
    for k, v in parts.items(): series[(k[0], k[1], "best_existing_all")] = pd.concat(v)
    # existing best_baseline row
    best = pd.read_parquet(bb_all.replace("best_baseline_all", "best_baseline"))
    for (b, proto) in parts:
        s = m44.get_series(U, best, b, proto, "best_baseline")
        if s is not None: series[(b, proto, "best_baseline")] = s
    # all other series used
    for (b, proto) in parts:
        for m in ("plugin_n", "aipw_crossfit", "random_mean", "reg_random"):
            s = m44.get_series(U, best, b, proto, m)
            if s is not None and len(s): series[(b, proto, m)] = s
    for m in ("reg_random_tuned", "reg_random_tuned_replay"):
        for (b, proto), g in ro[ro.method == m].groupby(["benchmark", "protocol"]):
            series[(b, proto, m)] = g.assign(method=m)
    # check: reg_random recomputed by 23_reg_estimators.py `outer` against the stored cells (same draws, same estimator)
    chk = []
    for (b, proto), g in ro[ro.method == "reg_random"].groupby(["benchmark", "protocol"]):
        st = series.get((b, proto, "reg_random"))
        if st is None: continue
        j = g.set_index(["split_id", "n", "model"]).se.to_frame("se_new").join(st.set_index(["split_id", "n", "model"]).se.to_frame("se_stored"), how="inner")
        if len(j): chk.append(dict(benchmark=b, protocol=proto, units=len(j), max_abs_diff=float((j.se_new - j.se_stored).abs().max()), max_rel_diff=float(((j.se_new - j.se_stored).abs() / j.se_stored.clip(lower=1e-12)).max())))
    pd.DataFrame(chk).to_csv(f"{out}/reg_random_recompute_check.csv", index=False)
    per, head = [], []
    pairs = [("plugin_n", "best_existing_all"), ("aipw_crossfit", "best_existing_all"), ("best_baseline", "best_existing_all"), ("plugin_n", "best_baseline"),
             ("aipw_crossfit", "best_baseline"), ("best_existing_all", "random_mean")]
    tpairs = [(m, r) for m in ("reg_random", "reg_random_tuned", "reg_random_tuned_replay") for r in ("random_mean",)] + \
             [(m, "reg_random") for m in ("reg_random_tuned", "reg_random_tuned_replay")] + [("plugin_n", m) for m in ("reg_random", "reg_random_tuned", "reg_random_tuned_replay")]
    for proto in ["topk", "family", "family2"]:
        benches = sorted({k[0] for k in series if k[1] == proto})
        names = sorted(U[U.protocol == proto].model.unique()); nid = {x: i for i, x in enumerate(names)}
        for tab, prs, ph, pp in (("reference_all", pairs, head, per), ("reg_tuned", tpairs, head, per)):
            for est, ref in prs:
                tabs = m47.build(U, None, proto, lambda b: series.get((b, proto, est)), lambda b: series.get((b, proto, ref)), benches, nid)
                if tabs: ph += m47.head_rows(tabs, nid, rng, dict(table=tab, protocol=proto, estimator=est, reference=ref), pp)
        print(proto, "done", flush=True)
    H = pd.DataFrame(head); P = pd.DataFrame(per)
    for tab in ("reference_all", "reg_tuned"):
        H[H.table == tab].drop(columns="table").to_csv(f"{out}/{tab}_headline.csv", index=False)
        P[P.table == tab].drop(columns="table").to_csv(f"{out}/{tab}_per_benchmark.csv", index=False)
    ro.groupby(["protocol", "benchmark", "n", "method"]).alpha_cv_median.first().dropna().reset_index().to_csv(f"{out}/reg_tuned_alpha.csv", index=False)


if __name__ == "__main__":
    main(*sys.argv[1:6])
