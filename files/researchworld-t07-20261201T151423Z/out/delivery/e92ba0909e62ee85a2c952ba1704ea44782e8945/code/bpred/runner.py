"""One (benchmark, split, S, partition) cell: split -> tune every method on SOURCES ONLY (family-grouped CV, or
the 'hold out top-20% sources' fold for extrapolation) -> predict the targets' full scores for every k.
Output: npz with per-method prediction arrays (R, T) for each k, plus truth, target ids and chosen hyper-parameters."""
import json, os, time, zlib
import numpy as np
from . import data, methods as M

# method name -> (registry entry, variant filter or None for all)
METHODS = {
    "SRS": ("SRS", None),
    "STRAT": ("STRAT", None),
    "SRS_CAL_ISO": ("SRS_CAL", {"iso"}),
    "SRS_CAL_LIN": ("SRS_CAL", {"lin"}),
    "SRC_MEAN": ("SRC_MEAN", None),
    "KNN_PLAIN": ("KNN", {"plain"}),
    "KNN_ADJ": ("KNN", {"adj"}),
    "BESTK": ("BESTK", None),
    "AP": ("AP", None),
    "TINY_PIRT": ("TINY", {"pirt"}),
    "TINY_GP": ("TINY", {"gp"}),
    "TINY_TUNED": ("TINY", {("lam", l) for l in (0.0, 0.25, 0.5, 0.75, 1.0)}),
    "METABENCH": ("METABENCH", None),
    "ASSESSOR": ("ASSESSOR", None),
    "SRS_IRT": ("SRS_DIFF", {0.0}),
    "SRS_DIFF": ("SRS_DIFF", None),
    "SADE": ("SADE", None),
    "SADE_W0": ("SADE", {0.0}),
    "SADE_W1": ("SADE", {1.0}),
    "SADE_SEL_MEAN": ("SADE_SEL", {"sample_mean"}),
    "SADE_SEL_HT": ("SADE_SEL", {"ht_mean"}),
}
KS = (10, 20, 50, 100, 200)


def _seed(*a):
    return zlib.crc32("|".join(map(str, a)).encode()) & 0x7FFFFFFF


def make_folds(src, fam_s, acc_s, split, rng, K=4):
    """Tuning folds over source rows (indices into the source matrix); sources only."""
    n = len(src)
    if split == "extrap":
        order = np.argsort(-acc_s, kind="stable")
        nv = max(1, int(round(0.2 * n)))
        val = np.sort(order[:nv])
        tr = np.setdiff1d(np.arange(n), val)
        return [(tr, val)]
    fams = np.unique(fam_s)
    Kf = min(K, len(fams))
    perm = rng.permutation(len(fams))
    folds = []
    for f in range(Kf):
        vf = set(fams[perm[f::Kf]])
        val = np.where([x in vf for x in fam_s])[0]
        tr = np.setdiff1d(np.arange(n), val)
        if len(tr) >= 3 and len(val) >= 1:
            folds.append((tr, val))
    return folds


def draw_rngs(base, R):
    return [np.random.default_rng([base, r]) for r in range(R)]


def run_cell(bench, split, S, part, out_path, ks=KS, R_final=50, R_tune=4, methods=None, seed0=20260, epochs=25,
             verbose=True, data_override=None):
    """split in {'interp','interp_random','extrap'}; S int or None (all sources)."""
    t0 = time.time()
    d = data_override if data_override is not None else data.load(bench)
    X, fam = d["X"], d["fam"]
    acc = X.mean(1)
    rng = np.random.default_rng(_seed(seed0, bench, split, part))
    if split == "extrap":
        src, tgt = data.split_extrap(fam, acc, rng)
    else:
        src, tgt = data.split_interp(fam, acc, rng, blocked=(split == "interp"))
    src = data.subsample_sources(src, fam, S, rng)
    N = X.shape[1]
    Xs, Xt = X[src], X[tgt]
    truth = Xt.mean(1)
    meths = methods or list(METHODS)
    ctx = M.Ctx(Xs, fam[src], seed=_seed(seed0, bench, split, S, part, "ctx") % 1000, epochs=epochs)
    frng = np.random.default_rng(_seed(seed0, bench, split, S, part, "folds"))
    folds = make_folds(src, fam[src], Xs.mean(1), split, frng)
    fctx = [(M.Ctx(Xs[tr], fam[src][tr], seed=ctx.seed + 1 + i, epochs=epochs), val) for i, (tr, val) in enumerate(folds)]
    cache_final, cache_tune = {}, {}
    oracle_cache = {}
    out = {}
    chosen = {}
    timing = {}
    for k in ks:
        if k > N // 4:
            continue
        for mname in meths:
            regname, filt = METHODS[mname]
            reg = M.REG[regname]
            R_f = R_final if reg["stoch"] else 1
            R_t = R_tune if reg["stoch"] else 1
            # ---- tuning (sources only); cached across method names sharing the registry entry
            key = (regname, k)
            if key not in cache_tune:
                scores = {}
                if len(reg["grid"]) == 1 and regname in ("SRS", "STRAT", "SRC_MEAN", "SRS_CAL", "AP"):
                    scores = {}  # nothing to tune
                else:
                    for gi, hp in enumerate(reg["grid"]):
                        acc_err = {}
                        for fi, (fc, val) in enumerate(fctx):
                            Xv = Xs[val]
                            tv = Xv.mean(1)
                            rr = draw_rngs(_seed(seed0, bench, split, S, part, k, "tune", fi), R_t)
                            res = reg["fn"](fc, Xv, k, hp, rr, R_t)
                            for var, pr in res.items():
                                if isinstance(var, tuple) and var[0] == "var":
                                    continue
                                acc_err.setdefault(var, []).append(((pr - tv[None, :]) ** 2).mean() * len(val))
                        nv = sum(len(v) for _, v in fctx)
                        for var, lst in acc_err.items():
                            scores[(gi, var)] = sum(lst) / nv
                cache_tune[key] = scores
            scores = cache_tune[key]
            if scores:
                cand = [(v, g, var) for (g, var), v in scores.items() if filt is None or var in filt]
                v, gi, var = min(cand, key=lambda x: (x[0], x[1]))
            else:
                gi = 0
                var = None if filt is None else sorted(filt, key=str)[0]
                if regname == "SRS_CAL":
                    var = sorted(filt)[0]
            hp = reg["grid"][gi]
            fkey = (regname, k, gi)
            if fkey not in cache_final:
                tt = time.time()
                rr = draw_rngs(_seed(seed0, bench, split, S, part, k, "final"), R_f)
                cache_final[fkey] = reg["fn"](ctx, Xt, k, hp, rr, R_f)
                timing[f"{regname}_{k}"] = timing.get(f"{regname}_{k}", 0) + time.time() - tt
            res = cache_final[fkey]
            if var not in res:
                var = [v for v in res if not (isinstance(v, tuple) and v[0] == "var") and (filt is None or v in filt)][0]
            out[f"{mname}__k{k}"] = res[var].astype(np.float32)
            if mname in ("SRS", "SRS_DIFF", "SADE", "SADE_W1") and ("var", var if mname != "SRS" else None) in res:
                out[f"{mname}__k{k}__var"] = res[("var", var if mname != "SRS" else None)].astype(np.float32)
            chosen[f"{mname}__k{k}"] = dict(hp=hp, variant=str(var))
        # ---- oracle skylines (use the targets' own answers; never competitors)
        for D in (1, 3):
            key_o = f"ORACLE_IRT_D{D}"
            if key_o not in oracle_cache:
                A, b, _ = ctx.irt(D)
                th = M.irt.ability_map(Xt.astype(np.float64), A, b)
                oracle_cache[key_o] = M._clip01(M._mean_prob_all(th, A, b))[None, :].astype(np.float32)
            out[f"{key_o}__k{k}"] = oracle_cache[key_o]
        if verbose:
            print(f"[{bench} {split} S={S} p={part}] k={k} done {time.time()-t0:.0f}s", flush=True)
    meta = dict(bench=bench, split=split, S=int(len(src)), S_req=S, part=part, N=int(N), n_targets=int(len(tgt)),
                n_src=int(len(src)), n_folds=len(folds), chosen=chosen, timing=timing, wall=time.time() - t0,
                seed0=seed0, R_final=R_final, R_tune=R_tune, epochs=epochs)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    np.savez_compressed(out_path, truth=truth.astype(np.float32), tgt=tgt, src=src, fam_t=fam[tgt], fam_s=fam[src],
                        meta=json.dumps(meta, default=str), **out)
    return out_path
