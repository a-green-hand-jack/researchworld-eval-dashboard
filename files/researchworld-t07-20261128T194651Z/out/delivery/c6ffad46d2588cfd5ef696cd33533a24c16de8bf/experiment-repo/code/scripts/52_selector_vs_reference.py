"""Arm R selector against `best_existing_all` (analysis request #11; Addendum A6 of protocol_frozen.md).  A re-aggregation of stored cells and stored inner scores; nothing is re-run.
  python -I code/scripts/52_selector_vs_reference.py UNITS.parquet BEST_BASELINE_ALL.parquet IR_DIR REG_INNER_DIR OUT_DIR
Per cell (benchmark, protocol, split, n) three source-only choices by the smallest inner RMSE (ties: list order):
  selector      the ten candidates of 46_selector.py (arm R);
  selector12    those ten plus reg_random and aipw_published (inner scores of 23_reg_estimators.py `inner`);
  best_existing_all   anchor, irt_anchor, metabench, strat_prop, strat_neyman, reg_random, aipw_published (as 50_reference_all.py).
The outer score of a choice is the chosen candidate's own outer units.  Pooling and joint model bootstrap as everywhere (47_headline_all.py: mean over a suite's
benchmarks and over n in {50, 100} of 0.5 log(MSE_a/MSE_b), 500 replicates, resampling test-model names jointly).  The pairs selector/best_baseline and
selector/random_mean, best_existing_all/random_mean are recomputed as a check against results/arm_r and results/summary (same point estimates).
Writes OUT_DIR/{selector_vs_reference_headline,selector_vs_reference_per_benchmark,selector_vs_reference_choices}.csv"""
import sys, os, glob, importlib.util
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, fn)); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
m44 = _load("m44", "44_m_endpoint.py"); m46 = _load("m46", "46_selector.py"); m47 = _load("m47", "47_headline_all.py")
CANDS10 = m46.CANDS
REG = ["reg_random", "aipw_published"]
CANDS12 = CANDS10 + REG
CAND7 = ["anchor", "irt_anchor", "metabench", "strat_prop", "strat_neyman", "reg_random", "aipw_published"]
PROTO = m46.PROTO
HEAD_N = (50, 100)


def main(units_f, bb_all, ir_dir, reg_inner, out):
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(0)
    U = pd.read_parquet(units_f)
    U = U[U.n.isin(HEAD_N) & U.protocol.isin(["topk", "family", "family2"])]
    bb = pd.read_parquet(bb_all); bb = bb[bb.protocol.isin(["topk", "family", "family2"]) & bb.n.isin(HEAD_N)]
    cols = ["benchmark", "protocol", "split_id", "n", "method", "source_cv_rmse"]
    parts = [bb[cols]]
    for d, ms in ((ir_dir, CANDS10), (reg_inner, REG)):
        x = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{d}/*.csv"))], ignore_index=True)
        x["protocol"] = x.protocol.map(PROTO); x = x.rename(columns={"split": "split_id", "inner_rmse": "source_cv_rmse"})
        parts.append(x[x.method.isin(ms)][cols])
    inner = pd.concat(parts, ignore_index=True)
    inner = inner[inner.n.isin(HEAD_N) & inner.protocol.notna() & (inner.method.isin(CANDS12) | inner.method.isin(CAND7))].drop_duplicates(["benchmark", "protocol", "split_id", "n", "method"])
    series, chosen, sel = {}, [], {}
    for (b, proto), u in U.groupby(["benchmark", "protocol"]):
        for m in set(CANDS12) | set(CAND7):
            s = u[(u.variant == m46.variant_of(m, proto)) & (u.method == m)]
            if len(s): series[(b, proto, m)] = s
    for (b, proto, sp, n), g in inner.groupby(["benchmark", "protocol", "split_id", "n"]):
        sc = g.set_index("method").source_cv_rmse
        if set(CANDS12) - set(sc.index): print("incomplete inner", b, proto, sp, n, sorted(set(CANDS12) - set(sc.index))); continue
        if any((b, proto, m) not in series for m in CANDS12): print("missing outer series", b, proto); continue
        row = dict(benchmark=b, protocol=proto, split_id=sp, n=n)
        outs = {}
        for name, cs in (("selector", CANDS10), ("selector12", CANDS12), ("best_existing_all", CAND7)):
            ch = min(cs, key=lambda m: (sc[m], cs.index(m)))
            s = series[(b, proto, ch)]; s = s[(s.split_id == sp) & (s.n == n)]
            if len(s) == 0: break
            outs[name] = s.assign(chosen=ch); row[name] = ch
        if len(outs) < 3: print("missing cell units", b, proto, sp, n); continue
        for name, s in outs.items(): sel.setdefault((b, proto, name), []).append(s)
        chosen.append(row)
    for k, v in sel.items(): series[k] = pd.concat(v)
    best = pd.read_parquet(bb_all.replace("best_baseline_all", "best_baseline")); best = best[best.n.isin(HEAD_N)]
    for (b, proto) in {(k[0], k[1]) for k in sel}:
        s = m44.get_series(U, best, b, proto, "best_baseline")
        if s is not None: series[(b, proto, "best_baseline")] = s
    C = pd.DataFrame(chosen).assign(suite=lambda d: d.benchmark.map(m44.suite_of))
    ch = pd.concat([C.groupby(["protocol", "suite", name]).size().rename("cells").reset_index().rename(columns={name: "chosen"}).assign(rule=name)
                    for name in ("selector", "selector12", "best_existing_all")])
    ch.to_csv(f"{out}/selector_vs_reference_choices.csv", index=False)
    pairs = [("selector", "best_existing_all"), ("selector12", "best_existing_all"), ("selector12", "selector"), ("selector12", "random_mean"), ("selector12", "best_baseline"),
             ("selector", "best_baseline"), ("selector", "random_mean"), ("best_existing_all", "random_mean"), ("best_baseline", "best_existing_all")]
    head, per = [], []
    for proto in ["topk", "family", "family2"]:
        benches = sorted({k[0] for k in sel if k[1] == proto})
        names = sorted(U[U.protocol == proto].model.unique()); nid = {x: i for i, x in enumerate(names)}
        for est, ref in pairs:
            tabs = m47.build(U, None, proto, lambda b: series.get((b, proto, est)), lambda b: series.get((b, proto, ref)), benches, nid)
            if tabs: head += m47.head_rows(tabs, nid, rng, dict(protocol=proto, estimator=est, reference=ref), per)
    H = pd.DataFrame(head); H = H[H.pooling.isin(["pooled", "n=50", "n=100"])]
    H.to_csv(f"{out}/selector_vs_reference_headline.csv", index=False)
    pd.DataFrame(per).to_csv(f"{out}/selector_vs_reference_per_benchmark.csv", index=False)


if __name__ == "__main__":
    main(*sys.argv[1:6])
