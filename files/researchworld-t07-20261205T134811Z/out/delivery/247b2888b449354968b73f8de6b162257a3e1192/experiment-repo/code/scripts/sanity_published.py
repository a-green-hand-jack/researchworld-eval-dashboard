"""Internal sanity check for the re-implemented published methods (Brief: Protocol). Random regime, n = 100 items, development
benchmarks, 5 folds x 5 subset draws, hyper-parameters (a) at the defaults of each method's paper (documented below) and (b) tuned on
the sources like every other method. A method must beat the plain mean of n random items; a method that does not is reported as failing.
python code/scripts/sanity_published.py --bench ifeval --out results/sanity_raw     (one benchmark; then --summarise)
python code/scripts/sanity_published.py --summarise results/sanity_raw --out results/sanity_published.csv

Defaults (re-implementations 'in the spirit of', no benchpred cross-check):
  anchor_points   (Vivek et al. 2023): n anchors = n, clusters of the source correctness vectors, weights = cluster sizes; no other
                  hyper-parameter (the 16 principal coordinates of the source columns replace the raw vectors);
  tinybench_style (Polo et al. 2024): anchor items + 2PL IRT with d = 15 dimensions, p-IRT (lambda = n/N), prior scale 1;
  metabench_style (Kipnis et al. 2024): items by IRT information of a fitted 2PL (d = 4 here: the factor-analytic dimension of the paper
                  is replaced by the logistic latent-factor model), plain IRT prediction (lambda = 0);
  assessor_ridge  (spirit of Pacchiardi et al. 2024): ridge regression from the sample outcomes to the full score, ridge strength 1.0.
"""
import argparse, glob, json, os, sys
import numpy as np, pandas as pd, torch
import os as _os; sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
from fewitems.data import load_bench, make_splits
from fewitems.designs import DesignCtx, draw_design
from fewitems.estimators import EST, CLASSES, all_estimates, seed_of
from fewitems.irt import fit_lf
from fewitems.run import run_split

NS = 100
DRAWS = 5
METHODS = {"anchor_points": ("anchor", "mean"), "tinybench_style": ("anchor", "pirt"), "metabench_style": ("info", "irt0"),
           "assessor_ridge": ("random", "ridge")}


def default_hp():
    # models list = CLASSES + [lf with d = 15]; indices: 2 -> lf4, 4 -> lf15
    return {"ridge": 1.0, "knn": 5, "irt0": (2, 1.0), "pirt": (4, 1.0), "diff_cf": (4, 1.0), "irt_lamhat": (4, 1.0, "n/N")}


def run(bench, out, root, iters=300, sids=None):
    X, names, _ = load_bench(bench, root)
    N = X.shape[1]
    os.makedirs(out, exist_ok=True)
    for sp in make_splits(X, names, regimes=("R",)):
        if sids is not None and sp.sid not in sids:
            continue
        path = run_split(bench, X, names, sp, out, ns=[NS], draw_cap=DRAWS, iters=iters, data_root=root)  # tuned versions
        Xs, Xt = X[sp.src], X[sp.tgt]; ys = Xs.mean(1); yt = Xt.mean(1)
        models = [fit_lf(Xs, k, rasch=(c == "rasch"), iters=iters, seed=0) for c, k in CLASSES] + [fit_lf(Xs, 15, iters=iters, seed=0)]
        ctx = DesignCtx(Xs, models[2])
        hp = default_hp()
        res = {}
        for m, (d, e) in METHODS.items():
            res[m] = np.zeros((DRAWS if d != "info" else 1, len(sp.tgt)))
        for d in ("anchor", "info", "random"):
            for r in range(DRAWS if d != "info" else 1):
                sd = seed_of(0, bench, sp.regime, sp.sid, NS, d, r)
                rng = np.random.default_rng(sd)
                idx, w = draw_design(d, ctx, NS, rng, sd % 100000)
                est = all_estimates(Xs, ys, Xt, idx, w, N, hp, models, rng)
                for m, (dd, e) in METHODS.items():
                    if dd == d:
                        res[m][r] = est[e]
        np.savez_compressed(path.replace(".npz", "_default.npz"), truth=yt, tgt=sp.tgt, **{m: v for m, v in res.items()})


def summarise(src, out, B=500):
    rows = []
    rng = np.random.default_rng(0)
    for bench in sorted({os.path.basename(f).split("_")[0] for f in glob.glob(f"{src}/*_R?.npz")}):
        files = sorted(glob.glob(f"{src}/{bench}_R?.npz"))
        E = {}  # name -> list over splits of (D, T) errors
        for f in files:
            z = np.load(f); zd = np.load(f.replace(".npz", "_default.npz")); meta = json.loads(str(z["meta"]))
            y = z["truth"]; P = z["preds"]; di = meta["designs"].index
            def add(k, a):
                E.setdefault(k, []).append(a - y)
            add("random_mean", P[0, di("random"), :DRAWS, EST.index("mean")])
            for m, (d, e) in METHODS.items():
                D = meta["draws"][d]
                add(f"{m}|tuned", P[0, di(d), :D, EST.index(e)])
                add(f"{m}|default", zd[m])
        T = [len(e[0]) for e in E["random_mean"]]
        tgt_w = np.concatenate([np.full(t, 1.0) for t in T])

        def mae(k):
            return np.concatenate([np.abs(a).mean(0) for a in E[k]])  # per-target MAE averaged over draws
        base = mae("random_mean")
        for k in E:
            if k == "random_mean":
                continue
            v = mae(k)
            lr = np.log(v.mean() / base.mean())
            bs = []
            for _ in range(B):
                i = rng.integers(0, len(v), len(v)); bs.append(np.log(v[i].mean() / base[i].mean()))
            m, ver = k.split("|")
            rows.append(dict(benchmark=bench, method=m, version=ver, design_estimator="/".join(METHODS[m]), n=NS, n_targets=len(v),
                             mae=float(v.mean()), mae_random_mean=float(base.mean()), log_ratio=float(lr), lo=float(np.percentile(bs, 2.5)),
                             hi=float(np.percentile(bs, 97.5)), beats_random=bool(lr < 0),
                             resampling="targets (not families) within the benchmark; 5 folds x 5 draws averaged per target"))
    d = pd.DataFrame(rows)
    d.to_csv(out, index=False)
    print(d.round(3).to_string())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench"); ap.add_argument("--out", required=True); ap.add_argument("--root", default="data/raw")
    ap.add_argument("--summarise", default=None); ap.add_argument("--sids", type=int, nargs="*", default=None); ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    if a.summarise:
        summarise(a.summarise, a.out)
    else:
        run(a.bench, a.out, a.root, sids=a.sids)
