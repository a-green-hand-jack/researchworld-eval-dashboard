"""Run all designs x estimators for one benchmark: python -m fewitems.run --bench ifeval --regimes R X F"""
import argparse, hashlib, json, os, time
import numpy as np
import torch
from .data import load_bench, make_splits
from .designs import DESIGNS, draws_for, DesignCtx, draw_design
from .estimators import EST, CLASSES, all_estimates, tune, seed_of
from .irt import fit_lf

FRACS = [0.01, 0.02, 0.05, 0.10, 0.25]


def revision():
    """Code commit recorded by the launcher (scripts/launch.py writes REVISION next to the code)."""
    return open("REVISION").read().strip() if os.path.exists("REVISION") else "unknown"


def file_sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def n_grid(N):
    return sorted({min(max(10, int(round(f * N))), N // 2) for f in FRACS})


def run_split(bench, X, names, sp, out_dir, root_seed=0, iters=300, designs=DESIGNS, draw_cap=None, ns=None, nsrc=None, data_root="data/raw"):
    tag = "" if nsrc is None else f"_s{nsrc}"
    path = f"{out_dir}/{bench}_{sp.regime}{sp.sid}{tag}.npz"
    if os.path.exists(path):
        return path
    t0 = time.time()
    if nsrc is not None:  # source-count ablation: random subset of the sources, same targets
        if nsrc >= len(sp.src):
            return None
        keep = np.sort(np.random.default_rng(seed_of("nsrc", bench, sp.regime, sp.sid, nsrc)).choice(sp.src, nsrc, replace=False))
        sp = type(sp)(sp.regime, sp.sid, keep, sp.tgt)
    N = X.shape[1]
    Xs, Xt = X[sp.src], X[sp.tgt]
    ys, yt = Xs.mean(1), Xt.mean(1)
    names_s = [names[i] for i in sp.src] if names is not None else None
    hp, tinfo = tune(Xs, names_s, sp.regime, bench, sp.sid, iters=iters)
    t_tune = time.time() - t0
    models = [fit_lf(Xs, k, rasch=(c == "rasch"), iters=iters, seed=0) for c, k in CLASSES]
    ctx = DesignCtx(Xs, models[2])
    ns = ns or n_grid(N)
    DR = draws_for(sp.regime)
    D = max(DR[d] for d in designs) if draw_cap is None else draw_cap
    P = np.full((len(ns), len(designs), D, len(EST), len(sp.tgt)), np.nan, np.float32)
    SE = np.full((len(ns), len(designs), D, len(sp.tgt)), np.nan, np.float32)
    for a, n in enumerate(ns):
        for b, d in enumerate(designs):
            for r in range(min(DR[d], D)):
                sd = seed_of(root_seed, bench, sp.regime, sp.sid, n, d, r)
                rng = np.random.default_rng(sd)
                idx, w = draw_design(d, ctx, n, rng, sd % 100000)
                est = all_estimates(Xs, ys, Xt, idx, w, N, hp, models, rng)
                for e, name in enumerate(EST):
                    P[a, b, r, e] = est[name]
                SE[a, b, r] = est["_se_diff_cf"]
    # model-conditional reference: ability fitted on the target's complete row, evaluated by item-fold
    # cross-prediction (5 folds): oracle_pred = mean over folds of the model's prediction on the held-out items,
    # oracle_sd = sqrt(sum_j p_j(1-p_j))/N (irreducible binomial sd if the model were right).
    ref = {}
    from .irt import fit_theta
    rr = np.random.default_rng(seed_of("oracle", bench, sp.regime, sp.sid))
    folds = np.array_split(rr.permutation(N), 5)
    Yf = torch.as_tensor(Xt, dtype=torch.float32)
    for ci in (0, 2):
        m = models[ci]
        pred = torch.zeros(len(Xt))
        for f in folds:
            tr = np.setdiff1d(np.arange(N), f)
            th = fit_theta(m, Yf[:, tr], tr, torch.ones(len(tr)), 8.0)
            pred += torch.sigmoid(th @ m.V[f].T + m.b[f]).sum(1) / N
        th = fit_theta(m, Yf, np.arange(N), torch.ones(N), 8.0)
        p = torch.sigmoid(th @ m.V.T + m.b)
        ref[f"oracle_pred_{CLASSES[ci][0]}{CLASSES[ci][1]}"] = pred.numpy()
        ref[f"oracle_sd_{CLASSES[ci][0]}{CLASSES[ci][1]}"] = (p * (1 - p)).sum(1).sqrt().numpy() / N
    meta = dict(code_revision=revision(), data_sha256=file_sha(f"{data_root}/scores_{bench}.jbl"), nsrc=nsrc, root_seed=root_seed, iters=iters, draws={d: min(DR[d], D) for d in designs}, bench=bench, regime=sp.regime, sid=sp.sid, N=N, ns=ns, designs=list(designs), est=EST,
                hp={k: list(v) if isinstance(v, tuple) else v for k, v in hp.items()},
                tune={k: v for k, v in tinfo.items() if k != "inner_best"}, n_src=len(sp.src), n_tgt=len(sp.tgt),
                train_nll=[m.train_nll for m in models], seconds=time.time() - t0, tune_seconds=t_tune)
    os.makedirs(out_dir, exist_ok=True)
    np.savez_compressed(path, preds=P, se_diff_cf=SE, truth=yt, tgt=sp.tgt, src=sp.src, meta=json.dumps(meta), **ref,
                        src_mean=ys.mean())
    print(f"HUTIAN_DONE {bench} {sp.regime}{sp.sid}{tag} {time.time()-t0:.0f}s", flush=True)
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--regimes", nargs="+", default=["R", "X", "S", "F"])
    ap.add_argument("--sids", nargs="*", type=int, default=None)
    ap.add_argument("--root", default="data/raw")
    ap.add_argument("--out", default="results/raw")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--iters", type=int, default=300)
    ap.add_argument("--draw_cap", type=int, default=None)
    ap.add_argument("--nsrc", type=int, nargs="*", default=[None])
    ap.add_argument("--designs", nargs="*", default=DESIGNS)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    X, names, nd = load_bench(a.bench, a.root)
    for sp in make_splits(X, names, regimes=tuple(a.regimes)):
        if a.sids is None or sp.sid in a.sids:
            for k in a.nsrc:
                run_split(a.bench, X, names, sp, a.out, iters=a.iters, designs=a.designs, draw_cap=a.draw_cap, nsrc=k, data_root=a.root)
