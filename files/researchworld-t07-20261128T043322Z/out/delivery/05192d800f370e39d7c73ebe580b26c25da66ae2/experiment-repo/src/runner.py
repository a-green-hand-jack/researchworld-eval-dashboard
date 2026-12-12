"""Run one (benchmark, split): fit sources once, then for each n / selection / seed draw a subset shared by all targets,
compute every estimator, accumulate per-target bias/MSE, CI coverage, ranking metrics. Writes one npz per split."""
import os, time, json, hashlib, numpy as np
from scipy.stats import rankdata
from . import data
from .estimators import Src, estimate, target_cache
from .designs import Designs

GAP_BINS = np.array([0, 0.01, 0.02, 0.05, 0.10, 1.01])


def seed_of(*parts):
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def rank_metrics(X, theta, src_acc):
    """X [K, T] estimates; theta [T] truth; src_acc [Ms]. Returns dict of [K] arrays + pairwise bin counts [K, B] x2."""
    K, T = X.shape
    r = {}
    if T >= 3:
        rx = rankdata(X, axis=1)
        rt = rankdata(theta)
        r["spearman"] = np.array([np.corrcoef(rx[k], rt)[0, 1] for k in range(K)])
        st = np.sign(theta[:, None] - theta[None, :])
        se = np.sign(X[:, :, None] - X[:, None, :])
        conc = (se * st[None]).sum((1, 2))
        r["kendall"] = conc / np.sqrt((np.abs(st).sum()) * np.maximum(np.abs(se).sum((1, 2)), 1e-9))
        # pairwise accuracy by true accuracy-gap bin (ties in estimate count 1/2; true ties excluded)
        gap = np.abs(theta[:, None] - theta[None, :])
        iu = np.triu(np.ones((T, T), bool), 1) & (st != 0)
        corr = np.where(se == st[None], 1.0, np.where(se == 0, 0.5, 0.0))
        pc = np.zeros((K, len(GAP_BINS) - 1)); pt = np.zeros(len(GAP_BINS) - 1)
        for b in range(len(GAP_BINS) - 1):
            m = iu & (gap >= GAP_BINS[b]) & (gap < GAP_BINS[b + 1])
            pt[b] = m.sum()
            pc[:, b] = (corr * m[None]).sum((1, 2))
        r["pair_correct"], r["pair_total"] = pc, pt
        # target-vs-source pairs (a new model placed among known models): sign of (estimate - source's true accuracy) against sign of (theta - source's true accuracy)
        gs = np.abs(theta[:, None] - src_acc[None, :])
        sts = np.sign(theta[:, None] - src_acc[None, :])
        ses = np.sign(X[:, :, None] - src_acc[None, None, :])
        cs = np.where(ses == sts[None], 1.0, np.where(ses == 0, 0.5, 0.0))
        pcs = np.zeros((K, len(GAP_BINS) - 1)); pts = np.zeros(len(GAP_BINS) - 1)
        for b in range(len(GAP_BINS) - 1):
            m = (sts != 0) & (gs >= GAP_BINS[b]) & (gs < GAP_BINS[b + 1])
            pts[b] = m.sum()
            pcs[:, b] = (cs * m[None]).sum((1, 2))
        r["pair_correct_src"], r["pair_total_src"] = pcs, pts
        # pooled: targets placed among sources (sources contribute their true accuracy)
        allx = np.concatenate([X, np.broadcast_to(src_acc, (K, len(src_acc)))], 1)
        allt = np.concatenate([theta, src_acc])
        ra, rta = rankdata(allx, axis=1), rankdata(allt)
        r["spearman_pooled"] = np.array([np.corrcoef(ra[k], rta)[0, 1] for k in range(K)])
        kk = max(1, int(round(0.1 * T)))
        top_t = set(np.argsort(-theta)[:kk])
        r["topk"] = np.array([len(top_t & set(np.argsort(-X[k])[:kk])) / kk for k in range(K)])
    return r


def run_split(bench, sp, Y, names, fams, cfg, outdir, log=print):
    sid = sp["split_id"].replace(":", "_")
    path = os.path.join(outdir, f"{bench}__{sid}.npz")
    if os.path.exists(path):
        log(f"skip {path}")
        return path
    t0 = time.time()
    tg, sr = sp["tgt"], sp["src"]
    inner = "iid" if cfg.get("inner", "matched") == "iid" else {"iid": "iid", "frontier": "frontier", "family": "family"}[sp["regime"]]
    src = Src(Y[sr], d=cfg["d"], lam=cfg["lam_lr"], steps=cfg["steps"], seed=seed_of(bench, sid, "fit"),
              inner=inner, src_fams=list(np.array(fams)[sr]) if fams else None)
    if cfg.get("pair"):
        src.set_regime(sp["regime"])
    tgt = target_cache(src, Y[tg])
    theta = tgt["theta"]
    T = len(tg)
    log(f"{bench} {sid}: T={T} Ms={len(sr)} fitted in {time.time()-t0:.0f}s")
    recs = {}  # (n, sel, est) -> accumulators
    metrics = {}
    ns = [n for n in cfg["n_grid"] if n <= max(10, Y.shape[1] // 4)]
    for n in ns:
        des = Designs(src, n, lam=cfg["lam"], seed=seed_of(bench, sid, n, "des"))
        sels = [s for s in cfg["selections"] if n in cfg["sel_n"].get(s, ns)]
        for sel in sels:
            det = sel.endswith("_det")
            R = 1 if det else cfg["seeds"]
            per_seed = {}
            for r in range(R):
                rng = np.random.default_rng(seed_of(bench, sid, n, sel, r))
                if det:
                    I, w = des.deterministic(sel)
                    out, ci = estimate(src, tgt, I, None, sel, rng, wts=w if sel == "anchor_det" else None)
                else:
                    I, pi = des.draw(sel, rng)
                    out, ci = estimate(src, tgt, I, pi, sel, rng)
                names_e = list(out)
                X = np.stack([out[k] for k in names_e])
                E = X - theta[None]
                rm = rank_metrics(X, theta, src.acc)
                for ki, k in enumerate(names_e):
                    a = recs.setdefault((n, sel, k), dict(s1=np.zeros(T), s2=np.zeros(T), sa=np.zeros(T), cnt=0, cov=np.zeros(T), hw=np.zeros(T), ncov=0, sS2=0.0))
                    a["s1"] += E[ki]; a["s2"] += E[ki] ** 2; a["sS2"] += E[ki].sum() ** 2  # sum over draws of (sum over targets of the error)^2: cross-target error correlation
                    a["sa"] += np.abs(E[ki]); a["cnt"] += 1
                    if k in ci:
                        a["cov"] += (np.abs(E[ki]) <= ci[k]); a["hw"] += ci[k]; a["ncov"] += 1
                    m = metrics.setdefault((n, sel, k), {})
                    m.setdefault("rmse_seed", []).append(np.sqrt((E[ki] ** 2).mean()))
                    for mk in ("spearman", "kendall", "spearman_pooled", "topk"):
                        if mk in rm:
                            m.setdefault(mk, []).append(rm[mk][ki])
                    if "pair_correct" in rm:
                        m.setdefault("pair_correct", np.zeros(len(GAP_BINS) - 1))
                        m["pair_correct"] = m["pair_correct"] + rm["pair_correct"][ki]
                        m["pair_total"] = rm["pair_total"] * (len(m["rmse_seed"]))
                        m.setdefault("pair_correct_src", np.zeros(len(GAP_BINS) - 1))
                        m["pair_correct_src"] = m["pair_correct_src"] + rm["pair_correct_src"][ki]
                        m["pair_total_src"] = rm["pair_total_src"] * (len(m["rmse_seed"]))
        log(f"  n={n} done {time.time()-t0:.0f}s")
    keys = sorted(recs)
    save = dict(
        keys=np.array([f"{n}|{s}|{k}" for n, s, k in keys]),
        bias=np.stack([recs[k]["s1"] / recs[k]["cnt"] for k in keys]).astype(np.float32),
        err_sum_sq=np.array([recs[k]["sS2"] for k in keys]),
        mse=np.stack([recs[k]["s2"] / recs[k]["cnt"] for k in keys]).astype(np.float32),
        mae=np.stack([recs[k]["sa"] / recs[k]["cnt"] for k in keys]).astype(np.float32),
        cover=np.stack([recs[k]["cov"] / max(recs[k]["ncov"], 1) for k in keys]).astype(np.float32),
        halfwidth=np.stack([recs[k]["hw"] / max(recs[k]["ncov"], 1) for k in keys]).astype(np.float32),
        has_ci=np.array([recs[k]["ncov"] > 0 for k in keys]),
        ndraw=np.array([recs[k]["cnt"] for k in keys]),
        theta=theta, tgt=tg, tgt_names=np.array(names)[tg] if names else np.array([]),
        tgt_family=np.array(fams)[tg] if fams else np.array([]),
        nn_dist=tgt["nn_dist"], gap=tgt["gap"], above_src_max=theta - src.acc.max(), src_acc_mean=src.acc.mean(), src_acc_sd=src.acc.std(),
        regime=sp["regime"], split_id=sp["split_id"], meta=json.dumps(sp["meta"]), bench=bench, N=Y.shape[1], Ms=len(sr),
    )
    # ranking and seed-level metrics, summarised over seeds
    mk = ["rmse_seed", "spearman", "kendall", "spearman_pooled", "topk"]
    mt = np.full((len(keys), len(mk), 2), np.nan)
    pc = np.zeros((len(keys), len(GAP_BINS) - 1)); pt = np.zeros((len(keys), len(GAP_BINS) - 1))
    pcs = np.zeros((len(keys), len(GAP_BINS) - 1)); pts = np.zeros((len(keys), len(GAP_BINS) - 1))
    for i, k in enumerate(keys):
        m = metrics[k]
        for j, name in enumerate(mk):
            if name in m and len(m[name]):
                v = np.array(m[name]); mt[i, j] = (v.mean(), v.std(ddof=1) if len(v) > 1 else np.nan)
        if "pair_correct" in m:
            pc[i], pt[i] = m["pair_correct"], m["pair_total"]
            pcs[i], pts[i] = m["pair_correct_src"], m["pair_total_src"]
    save.update(metric_names=np.array(mk), metrics=mt, pair_correct=pc, pair_total=pt, pair_correct_src=pcs, pair_total_src=pts)
    np.savez_compressed(path, **save)
    log(f"saved {path} in {time.time()-t0:.0f}s")
    return path
