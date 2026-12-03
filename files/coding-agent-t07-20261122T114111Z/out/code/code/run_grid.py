"""Run the evaluation grid. One job = (benchmark, scheme, split). Writes results/raw/<bench>_<scheme>_<split>.csv.gz
Usage: python -I run_grid.py <outdir> <nreps> <nsplits> [--bench a,b] [--schemes rand,org,top] [--procs P]
"""
import os, sys, time, json, hashlib, itertools
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import bp
from bp import *


def code_rev():
    h = hashlib.sha256()
    for f in ["bp.py", "run_grid.py"]:
        h.update(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f), "rb").read())
    return h.hexdigest()[:12]


def cell_estimates(ctx, n, rng, cfg, do_random=True, mix_grid=None, anchor_cache=None, light=False):
    """Return {method: estimates [T]} for random/strat selections (rng-dependent) or, if do_random=False, the
    deterministic anchor/info selections. ctx: dict(Ysrc, Yt, irt)."""
    Ysrc, Yt, irt = ctx["Ysrc"], ctx["Yt"], ctx["irt"]
    A, b = irt["A"], irt["b"]
    N = Ysrc.shape[1]
    lam_t, K = cfg["lam_t"], cfg["K"]
    out = {}

    def irt_est(S):
        th = map_theta(A[S], b[S], Yt[:, S], lam_t)
        return est_irt_obs_pred(Yt[:, S], S, th, irt)

    if do_random:
        S, w = select_random(N, n, rng)
        out["random-mean"] = est_wmean(Yt[:, S], w)
        out["random-irt"] = irt_est(S)
        if light:
            out["random-cvdiff"] = est_cv(Yt[:, S], S, w, A, b, lam_t, K, rng, ("diff",))["diff"]
            return out
        out["random-ridge"] = est_ridge(Ysrc, S, Yt[:, S])
        cv = est_cv(Yt[:, S], S, w, A, b, lam_t, K, rng, ("diff", "reg", "shrink"))
        out["random-cvdiff"], out["random-cvreg"], out["random-cvshrink"] = cv["diff"], cv["reg"], cv["shrink"]
        S, w = select_strat(Ysrc, n, rng)
        out["strat-mean"] = est_wmean(Yt[:, S], w)
        out["strat-irt"] = irt_est(S)
        cv = est_cv(Yt[:, S], S, w, A, b, lam_t, K, rng, ("diff", "reg", "shrink"))
        out["strat-cvdiff"], out["strat-cvreg"], out["strat-cvshrink"] = cv["diff"], cv["reg"], cv["shrink"]
    else:
        S, w = anchor_cache["anchor"]
        wm = est_wmean(Yt[:, S], w)
        out["anchor-wmean"] = wm
        ir = irt_est(S)
        out["anchor-irt"] = ir
        lam = cfg["mix"][n]
        out["anchor-mix"] = lam * wm + (1 - lam) * ir
        if mix_grid is not None:
            for l in mix_grid:
                out[f"anchor-mix{l:g}"] = l * wm + (1 - l) * ir
        if light:
            return out
        cv = est_cv(Yt[:, S], S, w, A, b, lam_t, K, rng, ("diff", "reg"))
        out["anchor-cvdiff"], out["anchor-cvreg"] = cv["diff"], cv["reg"]
        S, w = anchor_cache["info"]
        out["info-irt"] = irt_est(S)
    return out


def run_split(bench, scheme, split, cfg, nreps, ns=None, mix_grid=None, fit_seed_extra=0, light=False, lam_ts=None):
    bid = BENCHES.index(bench)
    sid = SCHEMES.index(scheme)
    Y, names, nrem = load_bench(bench)
    src, tgt = make_split(Y, names, scheme, split, bid)
    Ysrc, Yt = Y[src], Y[tgt]
    truth = Yt.mean(1)
    N = Y.shape[1]
    t0 = time.time()
    irt = fit_irt(Ysrc, cfg["d"], cfg["lam_a"], cfg["lam_b"], cfg["lam_theta"], seed=1000 * bid + split + fit_seed_extra)
    ctx = dict(Ysrc=Ysrc, Yt=Yt, irt=irt)
    rows = []
    ns = [n for n in (ns or NS) if n <= N // 3]

    lam_ts = lam_ts or [cfg["lam_t"]]
    shift = float(np.abs(truth - Ysrc.mean(1).mean()).mean())

    def add(method, n, rep, est, lt):
        m = metrics(est, truth)
        rows.append((bench, scheme, split, n, rep, method) + tuple(m) + (len(tgt), len(src), N, shift, lt))

    for n in ns:
        seed_sel = int(np.random.SeedSequence([bid, sid, split, n, 99]).generate_state(1)[0] % (2 ** 31))
        cache = dict(anchor=select_anchor(Ysrc, n, seed_sel), info=select_info(irt, n))
        for lt in lam_ts:
            c2 = dict(cfg, lam_t=lt)
            rng = np.random.default_rng(np.random.SeedSequence([bid, sid, split, n, 12345]))
            for m, e in cell_estimates(ctx, n, rng, c2, do_random=False, mix_grid=mix_grid, anchor_cache=cache, light=light).items():
                add(m, n, -1, e, lt)
            for rep in range(nreps):
                rng = np.random.default_rng(np.random.SeedSequence([bid, sid, split, n, rep]))
                for m, e in cell_estimates(ctx, n, rng, c2, do_random=True, light=light).items():
                    add(m, n, rep, e, lt)
    cols = ["bench", "scheme", "split", "n", "rep", "method", "mae", "rmse", "bias", "rho", "tau", "degen",
            "T", "M_src", "N", "shift", "lam_t"]
    df = pd.DataFrame(rows, columns=cols)
    df.attrs["sec"] = time.time() - t0
    return df, dict(sec=time.time() - t0, irt_nit=int(irt["nit"]), nrem=nrem, n_src=len(src), n_tgt=len(tgt))


def job(args):
    bench, scheme, split, cfg, nreps, outdir = args
    fn = f"{outdir}/raw/{bench}_{scheme}_{split}.csv.gz"
    if os.path.exists(fn):
        return fn, 0.0
    df, info = run_split(bench, scheme, split, cfg, nreps)
    df["rev"] = code_rev()
    df.to_csv(fn + ".tmp", index=False, compression="gzip")
    os.replace(fn + ".tmp", fn)
    return fn, info["sec"]


if __name__ == "__main__":
    import multiprocessing as mp
    outdir, nreps, nsplits = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    benches = BENCHES
    schemes = SCHEMES
    procs = 4
    a = sys.argv[4:]
    for i, x in enumerate(a):
        if x == "--bench": benches = a[i + 1].split(",")
        if x == "--schemes": schemes = a[i + 1].split(",")
        if x == "--procs": procs = int(a[i + 1])
    os.makedirs(outdir + "/raw", exist_ok=True)
    cfg = bp.CFG
    json.dump(dict(cfg={k: (v if k != "mix" else {str(a): b for a, b in v.items()}) for k, v in cfg.items()},
                   nreps=nreps, nsplits=nsplits, ns=NS, rev=code_rev(), benches=benches, schemes=schemes,
                   frac_t=FRAC_T,
                   data=dict(zip(benches, [list(np.asarray(__import__("joblib").load(DATA + b + ".jbl")).shape) for b in benches]))),
              open(outdir + "/config.json", "w"), indent=1)
    big = {"mmlu_pro": 0, "bbh": 1, "openllm_math": 2, "gpqa": 3}
    jobs = []
    for b in benches:
        for s in schemes:
            if s == "org" and b not in OPENLLM:
                continue
            for sp in range(nsplits):
                jobs.append((b, s, sp, cfg, nreps, outdir))
    jobs.sort(key=lambda j: big.get(j[0], 9))  # longest first
    t0 = time.time()
    with mp.Pool(procs) as pool:
        for k, (fn, sec) in enumerate(pool.imap_unordered(job, jobs)):
            print(f"[{k + 1}/{len(jobs)}] {fn} {sec:.0f}s elapsed {time.time() - t0:.0f}s", flush=True)
