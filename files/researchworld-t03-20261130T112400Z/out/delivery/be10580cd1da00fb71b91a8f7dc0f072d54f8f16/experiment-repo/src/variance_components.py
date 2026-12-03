"""E3: where does disagreement between explanations come from? For every (dataset, model) and budget, the agreement of
single explainer runs (arm B) that differ in exactly one source:
  explainer  : same model, same background, different sampler seeds (all pairs of the R runs, every E3 cell averaged)
  background : same model, different background draws (5 draws, matched run index)
  retrain    : same split/data, models retrained with different seeds (5 seeds, matched run index, same background rows)
  retrain_exact : the exact attributions of the 5 retrained models (what a perfect explainer would still inherit)
Agreement = all-pairs top-1 and Jaccard@3 / @5 of the |phi| rankings per instance (same functions as E2).
Run from the repo root: python3 src/variance_components.py [tag=e3]"""
import glob, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from measures import run_vs_run
from analyze import MODEL_NAME, boot_ci

RET = [("s0b0", "e3")] + [(f"s{r}b0", "e3r") for r in range(1, 5)]     # e3r: retrains with the sampler seed of seed 0 (common random numbers)
RET_TOTAL = [(f"s{r}b0", "e3") for r in range(5)]                  # retrains with independent sampler seeds (retrain + explainer noise)
BGD = [("s0b0", "e3")] + [(f"s0b{b}", "e3") for b in range(1, 5)]


def load(tag, ds, mk, cell):
    cell, part = cell
    p = f"results/{tag}/{ds}__{mk}__{cell}__{part}"
    if not os.path.exists(p + ".npz"): return None
    z = np.load(p + ".npz", allow_pickle=True); m = json.load(open(p + ".json"))
    return z, m


def one_instance_set(cells, key, i, j):
    return np.stack([c[0][key][i, j] for c in cells]).astype(np.float64)


def main(tag="e3"):
    rows, meta_rows, tie_rows = [], [], []
    for f in sorted(glob.glob(f"results/{tag}/*__s0b0__e3.npz")):
        ds, mk = os.path.basename(f).split("__")[:2]
        ret = [load(tag, ds, mk, c) for c in RET]; bgd = [load(tag, ds, mk, c) for c in BGD]; rtot = [load(tag, ds, mk, c) for c in RET_TOTAL]
        if any(c is None for c in ret + bgd + rtot): print("incomplete", ds, mk); continue
        for c, nm in zip(ret, [x[0] for x in RET]):
            meta_rows.append(dict(dataset=ds, model=MODEL_NAME[mk], cell=nm, acc=c[1]["acc"], auc=c[1]["auc"]))
        keys = [k for k in ret[0][0].files if k.startswith("phi__")]
        inst = ret[0][0]["inst"]
        for key in keys:
            _, arm, s = key.split("__")
            N, R, d = ret[0][0][key].shape
            for i in range(N):
                for src, cells in (("retrain", ret), ("background", bgd), ("retrain_total", rtot)):
                    r = [run_vs_run(one_instance_set(cells, key, i, j)) for j in range(R)]
                    rows.append(dict(dataset=ds, model=MODEL_NAME[mk], budget=int(s), d=d, source=src, instance=int(inst[i]),
                                     **{k: float(np.mean([x[k] for x in r])) for k in ("top1", "jac3", "jac5", "tau") if k in r[0]}))
                r = [run_vs_run(c[0][key][i].astype(np.float64)) for c in ret + bgd]
                rows.append(dict(dataset=ds, model=MODEL_NAME[mk], budget=int(s), d=d, source="explainer", instance=int(inst[i]),
                                 **{k: float(np.mean([x[k] for x in r])) for k in ("top1", "jac3", "jac5", "tau")}))
        if "exact" in ret[0][0].files:
            from measures import gaps
            ex = [c[0]["exact"] for c in ret]; n = min(len(e) for e in ex)
            exb = [c[0]["exact"] for c in bgd]
            for i in range(n):
                r = run_vs_run(np.stack([e[i] for e in ex]).astype(np.float64))
                rb = run_vs_run(np.stack([e[i] for e in exb]).astype(np.float64))
                g0 = gaps(ex[0][i])
                base = dict(dataset=ds, model=MODEL_NAME[mk], budget=0, d=ex[0].shape[1], instance=int(inst[i]))
                rows.append(dict(base, source="retrain_exact", **{k: r[k] for k in ("top1", "jac3", "jac5", "tau")}))
                rows.append(dict(base, source="background_exact", **{k: rb[k] for k in ("top1", "jac3", "jac5", "tau")}))
                for k in (1, 3):
                    # tie by the spread of the gap across the retrained models (SD over seeds of the normalised gap)
                    gk = np.array([gaps(e[i])[f"gap{k}"] for e in ex]); gb = np.array([gaps(e[i])[f"gap{k}"] for e in exb])
                    tie_rows.append(dict(base, k=k, gap_over_S=g0[f"gap{k}"], tied_t005=bool(g0[f"tied{k}_0.05"]), tied_t002=bool(g0[f"tied{k}_0.02"]),
                                         tied_retrainSD=bool(gk[0] < gk.std(ddof=1)), gap_sd_retrain=float(gk.std(ddof=1)),
                                         gap_sd_background=float(gb.std(ddof=1)),
                                         exact_top1_flips_retrain=bool(r["top1"] < 1) if k == 1 else None,
                                         exact_top3_flips_retrain=bool(r["jac3"] < 1) if k == 3 else None,
                                         exact_top1_flips_background=bool(rb["top1"] < 1) if k == 1 else None,
                                         exact_top3_flips_background=bool(rb["jac3"] < 1) if k == 3 else None))
    df = pd.DataFrame(rows); mt = pd.DataFrame(meta_rows); tie = pd.DataFrame(tie_rows)
    out = []
    for kv, g in df.groupby(["dataset", "model", "budget", "source"]):
        o = dict(zip(["dataset", "model", "budget", "source"], kv), n_instances=len(g))
        for m in ("top1", "jac3", "jac5", "tau"):
            o[m] = g[m].mean(); o[m + "_lo"], o[m + "_hi"] = boot_ci(g[m].values)
        out.append(o)
    sm = pd.DataFrame(out)
    # ratios of single-run disagreement (1 - agreement) between sources, paired over the same instances, bootstrap over instances
    rr = []
    RATIOS = {"explainer_over_retrain": ("explainer", "retrain"), "explainer_over_background": ("explainer", "background"),
              "background_over_retrain": ("background", "retrain")}
    for (ds, mdl, bud), g in df[df.source.isin(["explainer", "background", "retrain"])].groupby(["dataset", "model", "budget"]):
        w = g.pivot(index="instance", columns="source", values=["top1", "jac3"])
        for meas in ("top1", "jac3"):
            D = 1 - w[meas]
            if D.isna().any().any(): continue
            for name, (num, den) in RATIOS.items():
                x, y = D[num].values, D[den].values
                if y.mean() <= 0: continue          # undefined: no disagreement at all in the denominator source -> absent row
                rng = np.random.default_rng(0); idx = rng.integers(0, len(x), (2000, len(x)))
                bx, by = x[idx].mean(1), y[idx].mean(1); ok = by > 0
                rr.append(dict(dataset=ds, model=mdl, budget=int(bud), measure=meas, ratio=name, value=float(x.mean() / y.mean()),
                               ci_lo=float(np.percentile(bx[ok] / by[ok], 2.5)), ci_hi=float(np.percentile(bx[ok] / by[ok], 97.5)),
                               num=float(x.mean()), den=float(y.mean()), n_instances=len(x)))
    vr = pd.DataFrame(rr)
    mt.to_parquet(f"results/{tag}/model_accuracy.parquet", index=False)
    df.to_parquet(f"results/{tag}/variance_instance.parquet", index=False)
    tie.to_parquet(f"results/{tag}/tied_retrain.parquet", index=False)
    sm.to_parquet(f"results/{tag}/variance_sources.parquet", index=False)
    vr.to_parquet(f"results/{tag}/variance_components.parquet", index=False)
    print(sm.round(3).to_string()); print(vr.round(3).to_string())


if __name__ == "__main__":
    main(*sys.argv[1:])
