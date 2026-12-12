"""K10 (second stage, exploratory): replay the held-out splits of the stored cubes for the stratified, latent and random designs at the three primary budgets and store, per draw and
target, the ingredients of a target-side PPI++ estimator of the benchmark accuracy: ybar (weighted sample mean), fN (model-predicted mean over all N items), rcf (weighted mean of the
cross-fitted residuals), and the weighted covariance cov(y, f_cf) and variance var(f_cf) of the cross-fitted predictions on the target's own n answers. Nothing is tuned here.
The replay uses the hyper-parameters and the seeds of the cube (the sources-only tuning of the frozen method), the same item draws and the same cross-fitting folds, and asserts that
it reproduces the stored `mean`, `irt0` and `pirt` predictions of the cube. The code of fewitems is not changed (the cross-fitted residuals are read through a wrapper of `irt_pieces`).
python code/scripts/k10_replay.py --bench gpqa --regimes R X S F [--cubes results/raw] [--out results/k10_raw] [--threads 1]"""
import argparse, json, os, sys, time
import numpy as np, torch
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from fewitems import estimators as E, irt as I
from fewitems.data import load_bench, make_splits
from fewitems.designs import DesignCtx, draw_design, draws_for
from fewitems.irt import fit_lf, _sig
from fewitems.run import n_grid

ap = argparse.ArgumentParser()
ap.add_argument("--bench", required=True); ap.add_argument("--regimes", nargs="+", default=["R", "X", "S", "F"]); ap.add_argument("--sids", nargs="*", type=int, default=None); ap.add_argument("--tol", type=float, default=1e-3)
ap.add_argument("--cubes", default="results/raw"); ap.add_argument("--root", default="data/raw"); ap.add_argument("--out", default="results/k10_raw")
ap.add_argument("--threads", type=int, default=1); ap.add_argument("--designs", nargs="+", default=["random", "strat", "latent"])
ap.add_argument("--fracs", nargs="+", type=float, default=[0.02, 0.05, 0.10])
a = ap.parse_args()
torch.set_num_threads(a.threads)
KEEP = {}


def pieces_with_res(m, Y, idx, w, prior_scale, K=5, rng=None):
    """irt_pieces of the engine (same fits, same folds, same random draws) that also returns the cross-fitted residual matrix."""
    n = len(idx)
    c = torch.as_tensor(w * n, dtype=torch.float32); wt = torch.as_tensor(w, dtype=torch.float32); Yt = torch.as_tensor(Y, dtype=torch.float32)
    th = I.fit_theta(m, Yt, idx, c, prior_scale)
    fN = I.pred_all(m, th)
    p_in = _sig(th @ m.V[idx].T + m.b[idx])
    rnaive = ((Yt - p_in) * wt).sum(1)
    perm = rng.permutation(n); folds = np.array_split(perm, K)
    res = torch.zeros_like(Yt)
    for f in folds:
        tr = np.setdiff1d(np.arange(n), f)
        thf = I.fit_theta(m, Yt[:, tr], idx[tr], c[tr] / c[tr].mean(), prior_scale)
        pf = _sig(thf @ m.V[idx[f]].T + m.b[idx[f]])
        res[:, f] = Yt[:, f] - pf
    rcf = (res * wt).sum(1); ybar = (Yt * wt).sum(1)
    rvar = (((res - rcf[:, None]) ** 2) * wt).sum(1) * n / max(n - 1, 1)
    KEEP["last"] = dict(res=res.numpy(), Y=Yt.numpy(), w=np.asarray(w, float))
    return dict(fN=fN.numpy(), ybar=ybar.numpy(), rcf=rcf.numpy(), rnaive=rnaive.numpy(), rvar=rvar.numpy())


X, names, _ = load_bench(a.bench, a.root)
os.makedirs(a.out, exist_ok=True)
for sp in make_splits(X, names, regimes=tuple(a.regimes)):
    if a.sids is not None and sp.sid not in a.sids:
        continue
    cube = f"{a.cubes}/{a.bench}_{sp.regime}{sp.sid}.npz"; path = f"{a.out}/{a.bench}_{sp.regime}{sp.sid}.npz"
    if os.path.exists(path):
        continue
    t0 = time.time(); z = np.load(cube); meta = json.loads(str(z["meta"]))
    assert (z["tgt"] == sp.tgt).all() and (z["src"] == sp.src).all()
    hp = {k: (tuple(v) if isinstance(v, list) else v) for k, v in meta["hp"].items()}
    N = X.shape[1]; Xs, Xt = X[sp.src], X[sp.tgt]; ys = Xs.mean(1)
    need = sorted({hp["irt0"][0], hp["pirt"][0], 2})
    models = {ci: fit_lf(Xs, E.CLASSES[ci][1], rasch=(E.CLASSES[ci][0] == "rasch"), iters=meta["iters"], seed=0) for ci in need}
    ctx = DesignCtx(Xs, models[2]); DR = draws_for(sp.regime)
    ns = [min(max(10, int(round(f * N))), N // 2) for f in a.fracs]
    assert all(n in meta["ns"] for n in ns)
    D = max(DR[d] for d in a.designs)
    shape = (len(ns), len(a.designs), D, len(sp.tgt))
    out = {k: np.full(shape, np.nan, np.float32) for k in ("ybar", "fN", "rcf", "cov", "varf", "mean_cube", "pirt_cube")}
    maxdiff = dict(mean=0.0, irt0=0.0, pirt=0.0)
    for ai, n in enumerate(ns):
        ai_c = meta["ns"].index(n)
        for di, d in enumerate(a.designs):
            dc = meta["designs"].index(d)
            for r in range(DR[d]):
                sd = E.seed_of(meta["root_seed"], a.bench, sp.regime, sp.sid, n, d, r)
                rng = np.random.default_rng(sd)
                idx, w = draw_design(d, ctx, n, rng, sd % 100000)
                cache = {}
                def pieces(ci, pr):
                    if (ci, pr) not in cache:
                        cache[(ci, pr)] = pieces_with_res(models[ci], Xt[:, idx].astype(np.float32), idx, w, pr, rng=np.random.default_rng(rng.integers(1 << 30)))
                        cache[(ci, pr)]["_keep"] = KEEP["last"]
                    return cache[(ci, pr)]
                q0 = pieces(*hp["irt0"]); qp = pieces(*hp["pirt"])
                ybar = qp["ybar"]; fN = qp["fN"]; rcf = qp["rcf"]
                pirt = fN + (n / N) * rcf
                kp = qp["_keep"]; res, Y, ww = kp["res"], kp["Y"], kp["w"]
                f = Y - res
                fbar = (f * ww).sum(1); ybar_w = (Y * ww).sum(1)
                cov = ((Y - ybar_w[:, None]) * (f - fbar[:, None]) * ww).sum(1); varf = (((f - fbar[:, None]) ** 2) * ww).sum(1)
                for k, arr in (("ybar", ybar), ("fN", fN), ("rcf", rcf), ("cov", cov), ("varf", varf)):
                    out[k][ai, di, r] = arr
                cube_P = z["preds"][ai_c, dc, r]
                out["mean_cube"][ai, di, r] = cube_P[meta["est"].index("mean")]; out["pirt_cube"][ai, di, r] = cube_P[meta["est"].index("pirt")]
                maxdiff["mean"] = max(maxdiff["mean"], float(np.abs(ybar - cube_P[meta["est"].index("mean")]).max()))
                maxdiff["irt0"] = max(maxdiff["irt0"], float(np.abs(q0["fN"] - cube_P[meta["est"].index("irt0")]).max()))
                maxdiff["pirt"] = max(maxdiff["pirt"], float(np.abs(pirt - cube_P[meta["est"].index("pirt")]).max()))
    assert max(maxdiff.values()) < a.tol, ("replay does not reproduce the cube", maxdiff)
    m2 = dict(bench=a.bench, regime=sp.regime, sid=sp.sid, designs=a.designs, ns=ns, fracs=a.fracs, N=N, draws={d: DR[d] for d in a.designs}, replay_max_abs_diff=maxdiff,
              cube_code_revision=meta["code_revision"], root_seed=meta["root_seed"], iters=meta["iters"], hp={k: (list(v) if isinstance(v, tuple) else v) for k, v in meta["hp"].items()},
              code_revision=open("REVISION").read().strip() if os.path.exists("REVISION") else "unknown", seconds=time.time() - t0)
    np.savez_compressed(path, tgt=sp.tgt, truth=z["truth"], meta=json.dumps(m2), **out)
    print(f"HUTIAN_DONE {a.bench} {sp.regime}{sp.sid} {time.time()-t0:.0f}s replay max|diff| {maxdiff}", flush=True)
