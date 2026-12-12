"""Confirmatory analysis (PROTOCOL.md): H1, H2, H2b, H3, n_eff, bias, from results/outer and benchpred runs."""
import sys, json, os, glob
sys.path.insert(0, "src")
import numpy as np, joblib
from bpexp import data, configs, stats

B = 10000
n = 50
LOG95 = np.log(0.95)
benches = [b for b in data.BENCHMARKS if os.path.exists(f"results/outer/{b}_extrapolation_n{n}.npz")]
O, FAM = {}, {}
for b in benches:
    z = np.load(f"results/outer/{b}_extrapolation_n{n}.npz", allow_pickle=True)
    O[b] = {k: z[k] for k in z.files}
    FAM[b] = [data.family(m) for m in O[b]["models"]]
fb = stats.FamilyBootstrap(FAM, B=B, seed=1)

def ratio(b, m, denom="paired"):
    r = O[b][f"{m}/rmse"]
    if denom == "paired":
        return np.log(r / O[b]["random/rmse"])
    N = data.load(b)[0].shape[1]
    return np.log(r / configs.random_rmse_analytic(O[b]["truth"], N, n))

def bp_aipw(b):
    """benchpred AIPW as published: per-target RMSE across seeds on the (deterministic) extrapolation split."""
    for g in ("fast",):
        f = f"results/benchpred_{g}/{b}_extrapolation_n50.jbl"
        if os.path.exists(f):
            d = joblib.load(f)
            T = d["T"][0]
            est = np.stack([r["aipw"] for r in d["res"]])            # (runs, targets)
            rm = np.sqrt(((est - d["truth"][T][None]) ** 2).mean(0))
            N = data.load(b)[0].shape[1]
            return np.log(rm / configs.random_rmse_analytic(d["truth"][T], N, n)), len(d["res"])
    return None, 0

rows, res = {}, {}
for b in benches:
    r = {m: ratio(b, m) for m in ("primary", "source_only", "uniform", "prop_strat", "random")}
    Lb = {m: float(v.mean()) for m, v in r.items()}
    boots = {m: fb.mean(b, v) for m, v in r.items()}
    d21 = r["primary"] - r["uniform"]
    boots["H2"] = fb.mean(b, d21)
    rex = {m: ratio(b, m, "exact") for m in ("primary", "uniform", "source_only", "random")}
    aip, nrun = bp_aipw(b)
    if aip is not None:
        dd = rex["primary"] - aip
        boots["H2b"] = fb.mean(b, dd)
    N = data.load(b)[0].shape[1]
    truth = O[b]["truth"]
    neff = lambda m: configs.n_eff(O[b][f"{m}/rmse"] ** 2, truth, N)
    cov = lambda m: O[b][f"{m}/cov"]
    res[b] = dict(
        n_targets=len(truth), n_families=len(set(FAM[b])), N=N,
        L={m: Lb[m] for m in Lb}, L_exactdenom={m: float(v.mean()) for m, v in rex.items()},
        H1=dict(L=Lb["primary"], ci=[float(np.nanpercentile(boots["primary"], 2.5)), float(np.nanpercentile(boots["primary"], 97.5))],
                p=float((np.nansum(boots["primary"] >= 0) + 1) / (B + 1))),
        H2=dict(L=float(d21.mean()), ci=[float(np.nanpercentile(boots["H2"], 2.5)), float(np.nanpercentile(boots["H2"], 97.5))],
                p=float((np.nansum(boots["H2"] >= LOG95) + 1) / (B + 1))),
        H2b=(dict(L=float(dd.mean()), ci=[float(np.nanpercentile(boots["H2b"], 2.5)), float(np.nanpercentile(boots["H2b"], 97.5))], aipw_runs=nrun,
                  L_aipw_exact=float(aip.mean())) if aip is not None else None),
        neff_mult={m: float(np.exp(np.mean(np.log(neff(m) / n)))) for m in ("random", "primary", "source_only", "uniform", "prop_strat")},
        bias_signed={m: float(O[b][f"{m}/bias"].mean()) for m in ("primary", "source_only", "uniform", "random")},
        bias_rel_rmse={m: float(np.mean(O[b][f"{m}/bias"] / O[b][f"{m}/rmse"])) for m in ("primary", "source_only")},
        coverage={m: dict(median=float(np.median(cov(m))), mean=float(cov(m).mean()),
                          boot_p5=float(np.nanpercentile([np.median(cov(m)) if False else 0 for _ in range(1)], 5))) for m in ("primary", "source_only", "uniform", "random")},
        cfg={m: json.loads(str(O[b][f"{m}/cfg"])) for m in ("primary", "source_only", "uniform")},
        gap=dict(best_src=float(O[b]["best_src"]), tgt_min=float(truth.min()), tgt_max=float(truth.max())),
    )
    # bootstrap lower bound of the median per-target coverage (family resampling; weighted median)
    for m in ("primary", "source_only", "uniform", "random"):
        W = fb.counts[b]; c = cov(m)
        meds = []
        for i in range(0, 2000):
            w = W[i]
            if w.sum() == 0: continue
            o = np.argsort(c); cw = np.cumsum(w[o]); meds.append(c[o][np.searchsorted(cw, 0.5 * cw[-1])])
        res[b]["coverage"][m]["boot_p5"] = float(np.percentile(meds, 5))
    print(b, "L:", {m: round(v, 3) for m, v in Lb.items()}, "H1 ci", np.round(res[b]["H1"]["ci"], 3), "H2", round(res[b]["H2"]["L"], 3), np.round(res[b]["H2"]["ci"], 3),
          "cov med", {m: round(res[b]["coverage"][m]["median"], 3) for m in ("primary", "source_only")}, flush=True)

# units & Holm
unit_of = lambda b: data.UNITS.get(b, b)
units = sorted({unit_of(b) for b in benches})
def unit_boot(key, u):
    arr = []
    for b in benches:
        if unit_of(b) == u:
            arr.append(fb.mean(b, ratio(b, "primary") - (ratio(b, "uniform") if key == "H2" else 0)))
    return np.nanmean(np.stack(arr), 0), arr
H = {}
for u in units:
    for key in ("H1", "H2"):
        bs = [b for b in benches if unit_of(b) == u]
        v, _ = unit_boot(key, u)
        thr = 0.0 if key == "H1" else LOG95
        est = float(np.mean([res[b][key]["L"] for b in bs]))
        H[(u, key)] = dict(unit=u, hyp=key, benches=bs, L=est, ci=[float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))],
                           p=float((np.nansum(v >= thr) + 1) / (B + 1)))
adj = stats.holm([h["p"] for h in H.values()])
for (k, h), a in zip(H.items(), adj):
    h["p_holm"] = float(a)
# aggregate over units
agg = {}
for key in ("H1", "H2"):
    bootu = np.stack([unit_boot(key, u)[0] for u in units])
    agg[key] = dict(L=float(np.mean([H[(u, key)]["L"] for u in units])), ci=[float(np.nanpercentile(np.nanmean(bootu, 0), 2.5)), float(np.nanpercentile(np.nanmean(bootu, 0), 97.5))])
# ---- the headline pair of the Brief (rev. 4): H1, H2 on the cluster-equal-weighted quantity, Holm over these 2 ----
head = {}
bootH = {key: np.nanmean(np.stack([unit_boot(key, u)[0] for u in units]), 0) for key in ("H1", "H2")}
pH = {"H1": float((np.nansum(bootH["H1"] >= 0) + 1) / (B + 1)), "H2": float((np.nansum(bootH["H2"] >= LOG95) + 1) / (B + 1))}
adj2 = stats.holm([pH["H1"], pH["H2"]])
for key, ah in zip(("H1", "H2"), adj2):
    head[key] = dict(L=agg[key]["L"], ci=agg[key]["ci"], p=pH[key], p_holm=float(ah), ratio=float(np.exp(agg[key]["L"])),
                     ratio_ci=[float(np.exp(agg[key]["ci"][0])), float(np.exp(agg[key]["ci"][1]))])
head["H1"]["met"] = bool(head["H1"]["p_holm"] < 0.05 and head["H1"]["ci"][1] < 0)
head["H2"]["met"] = bool(head["H2"]["p_holm"] < 0.05 and head["H2"]["L"] <= LOG95)
head["H2"]["upper_bound_below_0"] = bool(head["H2"]["ci"][1] < 0)
head["n_clusters_below0"] = {k: int(sum(H[(u, k)]["L"] < 0 for u in units)) for k in ("H1", "H2")}
head["clusters"] = units
# H3 on the benchmarks: median over benchmarks of the per-benchmark median coverage, family bootstrap (joint resamples)
def wmed(c, w):
    o = np.argsort(c); cw = np.cumsum(w[o]); return c[o][np.searchsorted(cw, 0.5 * cw[-1])]
h3 = {}
for m in ("primary", "source_only", "uniform", "random"):
    meds = []
    for i in range(2000):
        vals = [wmed(O[b][f"{m}/cov"], fb.counts[b][i]) for b in benches if fb.counts[b][i].sum() > 0]
        meds.append(np.median(vals))
    h3[m] = dict(median_over_benchmarks=float(np.median([np.median(O[b][f"{m}/cov"]) for b in benches])), boot_p5=float(np.percentile(meds, 5)),
                 n_benchmarks_met=int(sum(res[b]["coverage"][m]["boot_p5"] >= 0.90 for b in benches)), n_benchmarks=len(benches))
head["H3"] = h3
json.dump(dict(per_benchmark=res, units={f"{u}|{k}": h for (u, k), h in H.items()}, aggregate=agg, headline=head, n=n, B=B), open("results/main_results.json", "w"), indent=1)
print("\nUNITS (Holm over %d tests)" % len(H))
for (u, k), h in H.items():
    print(f"{u:14s} {k} L={h['L']:+.3f} CI[{h['ci'][0]:+.3f},{h['ci'][1]:+.3f}] p={h['p']:.4f} holm={h['p_holm']:.4f}")
print("aggregate", agg); print("HEADLINE", json.dumps(head, indent=1))
