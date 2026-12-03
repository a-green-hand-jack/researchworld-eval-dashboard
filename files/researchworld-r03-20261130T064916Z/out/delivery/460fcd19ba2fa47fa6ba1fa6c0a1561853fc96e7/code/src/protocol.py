"""Evaluation protocol: one split = (history models, test models); everything is fit on history only.
Errors are in history-standardised raw units (history mean 0, sd 1 per benchmark) unless noted."""
import numpy as np, pandas as pd, time
from scipy.stats import norm
from infer import *
import bsel

CHEAP = {"fa_tcv", "fa_r1", "fa_r2", "fa_r3", "fa_r5", "fa_r8", "fa_r12", "fa_r16", "fa_r24", "mfa", "mean", "onefactor", "ridge", "knn", "fa", "ppca", "fa_rank", "fa_logit", "fa_fixed"}


def make_methods(names, Xh, Xh_fill, seed, rank_hint=None):
    out = {}
    for n in names:
        if n == "mean": out[n] = MeanBaseline().prepare(Xh)
        elif n == "onefactor": out[n] = OneFactor().prepare(Xh_fill)
        elif n == "ridge": out[n] = Ridge().prepare(Xh, Xh_fill)
        elif n == "knn": out[n] = KNN().prepare(Xh, Xh_fill)
        elif n == "softimpute": out[n] = SoftImpute(seed=seed).prepare(Xh)
        elif n == "trees": out[n] = Trees(seed=seed).prepare(Xh, Xh_fill)
        elif n == "fa": out[n] = FAInfer(seed=seed, name="fa").prepare(Xh)
        elif n == "mfa": out[n] = MFAInfer(out["fa"].r_, seed=seed).prepare(Xh)
        elif n == "ppca": out[n] = FAInfer(iso=True, seed=seed, name="ppca").prepare(Xh)
        elif n == "fa_tcv": out[n] = FATaskCV(seed=seed).prepare(Xh)
        elif n.startswith("fa_r"): out[n] = FAInfer(r=int(n[4:]), seed=seed, name=n).prepare(Xh)
        else: raise ValueError(n)
    return out


def metrics(pred, true, T, hist_std, raw_sd):
    """per-test-model metrics over targets T.  pred/true in raw-standardised units (n,N)."""
    e = pred[:, T] - true[:, T]
    mse = (e ** 2).mean(1)
    mse_raw = ((e * raw_sd[T]) ** 2).mean(1)
    mae = np.abs(e).mean(1)
    # pairwise accuracy against history models: does the prediction order the new model correctly vs each history model?
    H = hist_std[:, T]                                    # (M,T)
    dp = np.sign(pred[:, None, T] - H[None]); dt = np.sign(true[:, None, T] - H[None])   # (n,M,T)
    pw = (dp == dt).mean((1, 2))
    # profile correlation across targets (within model)
    pc = np.array([np.corrcoef(pred[i, T], true[i, T])[0, 1] if np.std(pred[i, T]) > 0 else np.nan for i in range(len(pred))])
    return mse, mse_raw, mae, pw, pc


def run_split(Braw, hist_idx, test_idx, selectors, methods, kgrid, n_draw=(30, 5), kind="none", seed=0,
              cost=None, cover=None, cand=None, targets=None, scope=None, extra_ctx=None, split_id=0, block="A"):
    """Return (rows DataFrame at test-model level, calib DataFrame at split level, info dict)."""
    t0 = time.time()
    rng = np.random.default_rng(seed)
    N = Braw.shape[1]
    pre = Preproc(kind).fit(Braw[hist_idx])
    Xh = pre.forward(Braw[hist_idx]); Xt = pre.forward(Braw[test_idx])
    hist_std = pre.std_raw(Braw[hist_idx]); true_std = pre.std_raw(Braw[test_idx]); raw_sd = pre.raw_s
    Xh_fill = Xh
    M = make_methods(methods, Xh, Xh_fill, seed)
    fa_obj = M["fa"] if "fa" in M else FAInfer(seed=seed).prepare(Xh)
    ctx = dict(Xh=Xh, fa=fa_obj.fa, rng=rng, cover=np.ones(N) if cover is None else cover, raw_var=np.nanvar(Braw[hist_idx], 0),
               cost=np.ones(N) if cost is None else cost, cand=cand, targets=targets, Xtest=Xt)
    if extra_ctx: ctx.update(extra_ctx)
    rows, calib = [], []
    kmax = max(kgrid)
    nd_cheap, nd_exp = n_draw
    sets = {}
    for sname in selectors:
        if sname == "random":
            continue
        f = bsel.SELECTORS.get(sname) or getattr(bsel, sname, None)
        if sname in ("kmedoids",) or sname.startswith("kmed"):
            sets[sname] = {k: list(f(ctx, k)) for k in kgrid}
        else:
            if sname == "oracle":
                full = bsel.oracle_sel(ctx, min(kmax, 20)); sets[sname] = {k: full[:k] for k in kgrid if k <= 20}
            else:
                full = list(f(ctx, kmax)); sets[sname] = {k: full[:k] for k in kgrid}
    def evaluate(S, mname, T):
        S = list(S)
        P = M[mname].predict(Xt[:, S], S)
        Praw = pre.inverse(P)
        return Praw, metrics(Praw, true_std, T, hist_std, raw_sd)
    for sname in selectors:
        for k in kgrid:
            if sname == "random":
                draws = [list(rng.choice(N if cand is None else cand, k, replace=False)) for _ in range(nd_cheap)]
            else:
                if k not in sets[sname]: continue
                draws = [sets[sname][k]]
            for mname in methods:
                sc = (scope or {}).get(mname)
                if sc and ((sc.get("selectors") and sname not in sc["selectors"]) or (sc.get("ks") and k not in sc["ks"])):
                    continue
                dd = draws[: (nd_cheap if mname in CHEAP else nd_exp)] if sname == "random" else draws  # random: n_draw[0] draws for cheap methods, n_draw[1] otherwise
                acc = []
                for S in dd:
                    T = np.setdiff1d(np.arange(N), S) if targets is None else np.asarray(targets)
                    Praw, mt = evaluate(S, mname, T)
                    acc.append(mt)
                    if mname == "fa" and (sname != "random" or len(acc) <= 5):
                        pred, var = M[mname].fa.predict(Xt[:, S], S, return_var=True)
                        if kind == "none":
                            sd = np.sqrt(var[T]); z = np.abs(pred[:, T] - Xt[:, T]) / sd
                            calib.append(dict(split=split_id, selector=sname, k=k, cov90=(z <= 1.645).mean(), cov50=(z <= 0.6745).mean(),
                                              z_rms=np.sqrt((z ** 2).mean()), width90=2 * 1.645 * sd.mean()))
                ccost = float(np.mean([ctx["cost"][list(S)].sum() for S in dd]))
                A = np.mean([a for a in acc], axis=0)  # average over draws, per metric -> (5, n)
                mse, mse_raw, mae, pw, pc = A
                for i, ti in enumerate(test_idx):
                    rows.append((block, split_id, sname, mname, k, int(ti), mse[i], mse_raw[i], mae[i], pw[i], pc[i], ccost))
    df = pd.DataFrame(rows, columns=["block", "split", "selector", "method", "k", "model", "mse", "mse_raw", "mae", "pairacc", "profcorr", "cost"])
    info = dict(split=split_id, r_fa=getattr(fa_obj, "r_", None), time=time.time() - t0)
    return df, pd.DataFrame(calib), info
