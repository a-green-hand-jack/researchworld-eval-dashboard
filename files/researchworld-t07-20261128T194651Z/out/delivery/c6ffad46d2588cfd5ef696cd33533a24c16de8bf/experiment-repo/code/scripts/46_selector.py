"""Arm R (analysis request #6; Addendum A4 of protocol_frozen.md): regime selection by source-only inner CV among ten estimators.
Per cell (benchmark, protocol, split, n) the candidate with the smallest inner RMSE is chosen (inner scores: the five baselines from
17_inner_cv.py via results/best_baseline_all.parquet, the other five from 22_inner_cv_estimators.py); the outer score of the selector is
the chosen candidate's own outer unit table.  Also: the best-in-hindsight candidate per cell (oracle bound, uses the test models) and
the regret of the selector to it, the agreement of the inner choice with the hindsight best, and the minimum detectable ratio.
  python -I code/scripts/46_selector.py UNITS_PARQUET... -- BEST_BASELINE_ALL.parquet IR_DIR... -- OUT_DIR
UNITS_PARQUET: units.parquet files (from 40_analyze.py) that together hold the outer units of every candidate (also the family2
variants confirm_sel*, from a separate export); IR_DIR: directories with the csv of 22_inner_cv_estimators.py.
Addendum A5.3 (menu analysis): the same rule restricted to the five existing baselines (`menu5`), to the menu plus one added candidate
(`menu5+X`), and to the ten candidates with one left out (`loo_X`); the gain of each is its ratio to `menu5` (resp. to the full selector for `loo_X`).
The hindsight oracle uses the test models of every cell and is optimistically biased (the minimum of ten noisy cell scores): a lower bound on the regret.
Writes OUT_DIR/{selector_cells,selector_per_benchmark,selector_headline,selector_agreement,selector_choices}.csv"""
import sys, os, glob, importlib.util
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("m44", os.path.join(HERE, "44_m_endpoint.py")); m44 = importlib.util.module_from_spec(spec); spec.loader.exec_module(m44)
CANDS = ["random_mean", "plugin_n", "aipw_crossfit", "strat_prop", "strat_neyman", "anchor", "irt_anchor", "metabench", "se_anchor_plugin", "sel_s1_plugin"]
MENU5 = ["strat_prop", "strat_neyman", "anchor", "irt_anchor", "metabench"]
ADDED = [m for m in CANDS if m not in MENU5]
SUBSETS = {"menu5": MENU5, **{f"menu5+{x}": [m for m in CANDS if m in MENU5 or m == x] for x in ADDED}, **{f"loo_{x}": [m for m in CANDS if m != x] for x in CANDS}}
NEW = ["random_mean", "plugin_n", "aipw_crossfit", "se_anchor_plugin", "sel_s1_plugin"]      # inner scores from 22_inner_cv_estimators.py
PROTO = {"extrap": "topk", "interp_family": "family", "interp_family2": "family2"}
HEAD_N = (50, 100); B = 500
VAR = {"std": dict(main="main", strat="strat", baselines="baselines", sel="sel", se="sel_existing"),
       "family2": dict(main="confirm_main", strat="confirm_strat", baselines="confirm_baselines", sel="confirm_sel", se="confirm_sel_existing")}


def variant_of(method, proto):
    v = VAR["family2" if proto == "family2" else "std"]
    if method.startswith("strat"): return v["strat"]
    if method in ("anchor", "irt_anchor", "metabench"): return v["baselines"]
    if method == "se_anchor_plugin": return v["se"]
    if method == "sel_s1_plugin": return v["sel"]
    return v["main"]


def main(unit_files, bb_all, ir_dirs, out):
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(0)
    U = pd.concat([pd.read_parquet(f) for f in unit_files], ignore_index=True)
    U = U.drop_duplicates(["benchmark", "protocol", "variant", "method", "split_id", "n", "model"])   # a variant exported twice (separate exports) counts once
    U = U[U.n.isin(HEAD_N) & U.protocol.isin(["topk", "family", "family2"])]
    # --- inner scores ---
    bb = pd.read_parquet(bb_all); bb = bb[bb.protocol.isin(["topk", "family", "family2"]) & bb.n.isin(HEAD_N)]
    inner = bb[["benchmark", "protocol", "split_id", "n", "method", "source_cv_rmse"]].copy()
    ir = []
    for d in ir_dirs:
        for f in sorted(glob.glob(f"{d}/*.csv")):
            ir.append(pd.read_csv(f))
    ir = pd.concat(ir, ignore_index=True)
    ir["protocol"] = ir.protocol.map(PROTO); ir = ir.rename(columns={"split": "split_id", "inner_rmse": "source_cv_rmse"})
    inner = pd.concat([inner, ir[["benchmark", "protocol", "split_id", "n", "method", "source_cv_rmse"]]], ignore_index=True)
    inner = inner[inner.method.isin(CANDS)]
    # --- cells: choice, outer cell MSE, hindsight ---
    cells, sel_parts, orc_parts, sub_parts = [], {}, {}, {}
    series = {}
    for (b, proto), u_bp in U.groupby(["benchmark", "protocol"]):
        for m in CANDS:
            s = u_bp[(u_bp.variant == variant_of(m, proto)) & (u_bp.method == m)]
            if len(s): series[(b, proto, m)] = s
    for (b, proto, sp, n), g in inner.groupby(["benchmark", "protocol", "split_id", "n"]):
        sc = g.set_index("method").source_cv_rmse
        if set(CANDS) - set(sc.index): print("incomplete inner scores", b, proto, sp, n, sorted(set(CANDS) - set(sc.index))); continue
        miss = [m for m in CANDS if (b, proto, m) not in series]
        if miss: print("missing outer units", b, proto, sp, n, miss); continue
        chosen = min(CANDS, key=lambda m: (sc[m], CANDS.index(m)))
        outer = {}
        for m in CANDS:
            s = series[(b, proto, m)]; s = s[(s.split_id == sp) & (s.n == n)]
            outer[m] = s
        if any(len(outer[m]) == 0 for m in CANDS): print("missing cell units", b, proto, sp, n); continue
        mse = {m: float(outer[m].se.mean()) for m in CANDS}
        best = min(CANDS, key=lambda m: mse[m]); order = sorted(CANDS, key=lambda m: mse[m])
        cells.append(dict(benchmark=b, protocol=proto, split_id=sp, n=n, chosen=chosen, hindsight_best=best, chosen_rank=order.index(chosen) + 1,
                          chosen_is_best=chosen == best, chosen_in_top2=order.index(chosen) < 2, inner_chosen=float(sc[chosen]),
                          **{f"inner_{m}": float(sc[m]) for m in CANDS}, **{f"outer_mse_{m}": mse[m] for m in CANDS}))
        for name, cs in SUBSETS.items():
            ch_ = min(cs, key=lambda m: (sc[m], CANDS.index(m)))
            sub_parts.setdefault((b, proto, name), []).append(outer[ch_].assign(chosen=ch_))
        sel_parts.setdefault((b, proto), []).append(outer[chosen].assign(chosen=chosen))
        orc_parts.setdefault((b, proto), []).append(outer[best].assign(chosen=best))
    C = pd.DataFrame(cells); C.to_csv(f"{out}/selector_cells.csv", index=False)
    for (b, proto), parts in sel_parts.items():
        series[(b, proto, "selector")] = pd.concat(parts); series[(b, proto, "oracle")] = pd.concat(orc_parts[(b, proto)])
        bbs = m44.get_series(U, pd.read_parquet(bb_all.replace("best_baseline_all", "best_baseline")), b, proto, "best_baseline")
        if bbs is not None: series[(b, proto, "best_baseline")] = bbs
    for (b, proto, name), parts in sub_parts.items(): series[(b, proto, name)] = pd.concat(parts)
    # --- agreement ---
    ag = []
    for key, g in [(("all", "all"), C)] + [((p, "all"), x) for p, x in C.groupby("protocol")] + [((p, s), x) for (p, s), x in C.assign(suite=C.benchmark.map(m44.suite_of)).groupby(["protocol", "suite"])]:
        ag.append(dict(protocol=key[0], suite=key[1], cells=len(g), share_inner_equals_hindsight=g.chosen_is_best.mean(), share_in_best_two=g.chosen_in_top2.mean(),
                       mean_outer_rank=g.chosen_rank.mean(), chance_equal=0.1, chance_top2=0.2, chance_mean_rank=5.5))
    pd.DataFrame(ag).to_csv(f"{out}/selector_agreement.csv", index=False)
    ch = C.assign(suite=C.benchmark.map(m44.suite_of)).groupby(["protocol", "suite", "chosen"]).size().rename("cells").reset_index()
    ch2 = C.groupby(["protocol", "hindsight_best"]).size().rename("cells_hindsight_best").reset_index().rename(columns={"hindsight_best": "chosen"})
    ch.merge(ch2.groupby(["protocol", "chosen"]).sum().reset_index(), on=["protocol", "chosen"], how="outer").to_csv(f"{out}/selector_choices.csv", index=False)
    # --- ratios ---
    pairs = [("selector", r) for r in CANDS + ["best_baseline", "oracle"]] + [("oracle", "best_baseline"), ("oracle", "random_mean")]
    pairs += [("menu5", "best_baseline"), ("menu5", "random_mean")] + [(f"menu5+{x}", "menu5") for x in ADDED] + [(f"menu5+{x}", "random_mean") for x in ADDED] + [("selector", "menu5")]
    pairs += [(f"loo_{x}", "selector") for x in CANDS]
    per, head = [], []
    for proto in ["topk", "family", "family2"]:
        benches = sorted({k[0] for k in series if k[1] == proto and k[2] == "selector"})
        names = sorted(U[U.protocol == proto].model.unique()); nid = {x: i for i, x in enumerate(names)}
        for est, ref in pairs:
            tabs = {}
            for b in benches:
                if (b, proto, est) not in series or (b, proto, ref) not in series: continue
                for n in HEAD_N:
                    a, r = m44.pair(series[(b, proto, est)], series[(b, proto, ref)], n)
                    if len(a) == 0: continue
                    ids = np.array([nid[x] for x in a.index.get_level_values(1)])
                    tabs[(b, n)] = (ids, a.se.to_numpy(), r.se.to_numpy())
            for (b, n), (ids, sa, sb) in tabs.items():
                idx = rng.integers(0, len(ids), size=(B, len(ids))); rr = np.sqrt(sa[idx].mean(1) / sb[idx].mean(1))
                per.append(dict(protocol=proto, benchmark=b, suite=m44.suite_of(b), n=n, estimator=est, reference=ref, units=len(ids), rmse_est=float(np.sqrt(sa.mean())),
                                rmse_ref=float(np.sqrt(sb.mean())), ratio=float(np.sqrt(sa.mean() / sb.mean())), lo=np.percentile(rr, 2.5), hi=np.percentile(rr, 97.5)))
            for suite in ("openllm", "helm"):
                sel = {k: v for k, v in tabs.items() if m44.suite_of(k[0]) == suite}
                if not sel: continue
                for label, ns in [("pooled", HEAD_N)] + [(f"n={n}", (n,)) for n in HEAD_N]:
                    tt = [v for k, v in sel.items() if k[1] in ns]
                    if not tt: continue
                    e, lo, hi, se = m44.jb(tt, nid, rng, m44.stat_fun)
                    pb = []
                    for b in {k[0] for k in sel}:
                        xs = [(v[1].mean(), v[2].mean()) for k, v in sel.items() if k[0] == b and k[1] in ns]
                        if xs: pb.append(np.exp(np.mean([0.5 * np.log(x / y) for x, y in xs])))
                    head.append(dict(protocol=proto, suite=suite, pooling=label, estimator=est, reference=ref, benchmarks=len({k[0] for k in sel if k[1] in ns}),
                                     geomean_rmse_ratio=e, lo=lo, hi=hi, se_logratio=se, min_detectable_ratio=float(np.exp(-2.8 * se)),
                                     bench_ratio_min=min(pb), bench_ratio_max=max(pb), benchmarks_worse=int(sum(x > 1 for x in pb))))
    pd.DataFrame(per).to_csv(f"{out}/selector_per_benchmark.csv", index=False)
    pd.DataFrame(head).to_csv(f"{out}/selector_headline.csv", index=False)


if __name__ == "__main__":
    a = sys.argv[1:]; i = a.index("--"); j = a.index("--", i + 1)
    main(a[:i], a[i + 1], a[i + 2:j], a[j + 1])
