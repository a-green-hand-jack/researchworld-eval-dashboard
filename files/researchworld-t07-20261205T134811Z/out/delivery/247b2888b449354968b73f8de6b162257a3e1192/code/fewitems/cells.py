"""Per-benchmark summaries from the raw result cubes (results/raw/*.npz): metric table with bootstrap uncertainty
(target families x subset draws), pairwise accuracy, SRS and oracle references, per-case long table.

Resampling used everywhere below ("fam x draw" bootstrap): within a regime all splits are concatenated; target
families (OpenLLM: name rule; HELM: one family per model, since names do not map to rows) are resampled with
replacement (multinomial weights on targets), and independently the draw indices of each design are resampled
(paired across estimators: the same draw index is the same item subset for a given design)."""
import glob, json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr, kendalltau, hypergeom, norm
from .data import load_bench, families, agreement_to
from .designs import DESIGNS

FRACS = [0.01, 0.02, 0.05, 0.10, 0.25]
PRIMARY = [0.02, 0.05, 0.10]
REG = {"R": "random", "X": "extrapolation", "S": "similarity", "F": "family_name"}
MAIN_EST = ["mean", "calib", "ridge", "knn", "irt0", "pirt", "diff_cf", "diff_naive", "irt_lamhat", "r_irt0"]
GAP_Z_EDGES = [0, 0.5, 1, 1.5, 2, 3, 4, 6, np.inf]


def nominal_n(N, f):
    return min(max(10, int(round(f * N))), N // 2)


def srs_sd(p, n, N):
    return np.sqrt(np.clip(p * (1 - p), 1e-12, None) / n * max(1 - n / N, 0.0) * N / (N - 1))


def load_cells(bench, rdir, root, suffix=""):
    X, names, nd = load_bench(bench, root)
    fam = families(names) if names is not None else np.arange(len(X))
    by = {}
    for f in sorted(glob.glob(f"{rdir}/{bench}_[RXSF][0-9]{suffix}.npz")):
        z = np.load(f)
        m = json.loads(str(z["meta"]))
        by.setdefault(m["regime"], []).append(dict(z=z, meta=m, P=z["preds"], y=z["truth"], tgt=z["tgt"], src=z["src"],
                                                    se=z["se_diff_cf"] if "se_diff_cf" in z else None))
    return X, names, nd, fam, by


def method_list(ests):
    out = []
    for d in DESIGNS:
        for e in ests:
            if e == "const" and d != "random":
                continue
            out.append((d, e))
    return out


def pair_index(cs):
    """indices (into the concatenated target vector) of all within-split target pairs."""
    ia, ib, off = [], [], 0
    for c in cs:
        T = len(c["y"]); a, b = np.triu_indices(T, 1)
        ia.append(a + off); ib.append(b + off); off += T
    return np.concatenate(ia), np.concatenate(ib)


def var1(a):
    """sample variance; NaN (not a warning) when fewer than two cells"""
    a = np.asarray(a, float)
    return float(np.var(a, ddof=1)) if a.size > 1 else float("nan")


def summarize(bench, rdir, root, B=200, seed=0, gap_z=1.0, boot_pairs=True, suffix="", want_cases=True, want_pairs=True):
    X, names, nd, fam_all, by = load_cells(bench, rdir, root, suffix)
    M, N = X.shape
    rng = np.random.default_rng(seed)
    rows, pairrows, curves, cases = [], [], [], []
    for reg, cs in by.items():
        meta = cs[0]["meta"]; ndraw = meta["draws"]; designs = meta["designs"]; ests = meta["est"]; ns = meta["ns"]
        y = np.concatenate([c["y"] for c in cs])
        fam = np.concatenate([[f"{c['meta']['sid']}_{ff}" for ff in fam_all[c["tgt"]]] for c in cs])
        split_id = np.concatenate([[c["meta"]["sid"]] * len(c["y"]) for c in cs])
        tgt_all = np.concatenate([c["tgt"] for c in cs])
        ufam, finv = np.unique(fam, return_inverse=True)
        T = len(y)
        # distance of each target to its sources
        agree = np.concatenate([agreement_to(X, c["tgt"], c["src"]) for c in cs])
        rank_frac = np.concatenate([[(X[c["src"]].mean(1) >= X[t].mean()).mean() for t in c["tgt"]] for c in cs])
        pbar = float(np.mean([X[c["src"]].mean() for c in cs]))
        bt = np.empty((B, T))
        for b in range(B):
            w = np.bincount(rng.integers(0, len(ufam), len(ufam)), minlength=len(ufam))[finv].astype(float)
            bt[b] = w / w.sum()
        bd = {D: rng.integers(0, D, (B, D)) for D in set(ndraw.values())}
        ia, ib = pair_index(cs)
        dy = y[ia] - y[ib]; gap = np.abs(dy)
        # gap threshold frozen from the SRS reference at 5% budget: pairs with gap > gap_z * sqrt(2) * SE_SRS(n_5%)
        n5 = nominal_n(N, 0.05)
        gthr = gap_z * np.sqrt(2) * srs_sd(pbar, n5, N)
        mask = gap > gthr
        Wb = None
        if boot_pairs:
            Wb = (bt[:, ia] * bt[:, ib])[:, mask].astype(np.float32)  # (B, P')
        sd_fr = {f: srs_sd(pbar, nominal_n(N, f), N) for f in FRACS}

        def pred(a, di, ei):
            D = ndraw[designs[di]]
            return np.concatenate([c["P"][a, di, :D, ei, :] for c in cs], axis=1)  # (D, T)

        def boot(E, kind):
            D = E.shape[0]
            A = np.abs(E) if kind == "mae" else E ** 2
            Ab = A[bd[D]].mean(1)  # (B, T)
            v = (Ab * bt).sum(1)
            return np.sqrt(v) if kind == "rmse" else v

        def pacc(Pd):
            """pair accuracy per draw, pairs with gap above the frozen threshold, ties = 0.5"""
            dp = Pd[:, ia[mask]] - Pd[:, ib[mask]]
            ok = (dp * dy[mask] > 0) + 0.5 * (dp == 0)
            return ok.astype(np.float32)

        for fi, f in enumerate(FRACS):
            a = ns.index(nominal_n(N, f)); n = ns[a]
            di0, ei0 = designs.index("random"), ests.index("mean")
            E0 = pred(a, di0, ei0) - y; 
            ref = {k: boot(E0, k) for k in ("mae", "rmse")}
            refpt = dict(mae=np.abs(E0).mean(), rmse=np.sqrt((E0 ** 2).mean()))
            ok0 = pacc(pred(a, di0, ei0)) if mask.any() else None
            ref_sp, ref_kt = rank_arrays(pred(a, di0, ei0), y, cs)
            for di, d in enumerate(designs):
                for e in ests:
                    if e == "const" and d != "random":
                        continue
                    ei = ests.index(e)
                    Pd = pred(a, di, ei)
                    if np.isnan(Pd).any():
                        continue
                    E = Pd - y
                    row = dict(benchmark=bench, regime=REG[reg], regime_code=reg, n_over_N=f, n=n, N=N, design=d, estimator=e,
                               method=f"{d}/{e}", n_targets=T, n_families=len(ufam), n_sources=float(np.mean([len(c['src']) for c in cs])), n_draws=Pd.shape[0],
                               mae=float(np.abs(E).mean()), rmse=float(np.sqrt((E ** 2).mean())), bias=float(E.mean()))
                    for kind in ("mae", "rmse"):
                        bs = boot(E, kind)
                        lr = np.log(bs) - np.log(ref[kind])
                        row[f"lr_{kind}"] = float(np.log(row[kind]) - np.log(refpt[kind]))
                        row[f"lr_{kind}_se"] = float(np.std(lr, ddof=1))
                    # draw-only and family-only components of the log MAE ratio SE (for the sizing report)
                    Dn = Pd.shape[0]
                    if E0.shape[0] == Dn:
                        ea, er = np.abs(E).mean(1), np.abs(E0).mean(1)
                        ii = rng.integers(0, Dn, (B, Dn))
                        row["lr_mae_se_draws"] = float(np.std(np.log(ea[ii].mean(1)) - np.log(er[ii].mean(1)), ddof=1))
                    sp_, kt_ = rank_arrays(Pd, y, cs)
                    row["spearman"] = float(np.mean(sp_)); row["kendall"] = float(np.mean(kt_))
                    row["spearman_diff"] = float(np.mean(sp_) - np.mean(ref_sp)); row["kendall_diff"] = float(np.mean(kt_) - np.mean(ref_kt))
                    # rank-metric SEs over (split, draw) cells; the difference to random items treats the two as independent (conservative)
                    row["spearman_diff_se"] = float(np.sqrt(var1(sp_) / len(sp_) + var1(ref_sp) / len(ref_sp)))
                    row["kendall_diff_se"] = float(np.sqrt(var1(kt_) / len(kt_) + var1(ref_kt) / len(ref_kt)))
                    if mask.any() and e != "const":
                        ok = pacc(Pd)
                        row["pairacc_gap"] = float(ok.mean())
                        row["n_pairs_gap"] = int(mask.sum())
                        if boot_pairs:
                            # bootstrap over families (pair weights w_a w_b) and draws; paired with the random-mean reference
                            wsum = Wb.sum(1)
                            # replicates whose resampled families share no qualifying pair are undefined (NaN), not zero
                            wsafe = np.where(wsum > 0, wsum, np.nan)
                            # per-draw weighted acc: (D, B)
                            acc = (ok @ Wb.T) / wsafe
                            acc0 = (ok0 @ Wb.T) / wsafe
                            Dn = ok.shape[0]
                            ii = rng.integers(0, Dn, (B, Dn)); bidx = np.arange(B)[:, None]
                            diff = acc[ii, bidx].mean(1) - acc0[ii, bidx].mean(1) if ok0.shape[0] == Dn else acc[ii, bidx].mean(1) - acc0.mean(0)
                            row["pairacc_diff_vs_random"] = float(ok.mean() - ok0.mean())
                            row["pairacc_diff_se"] = float(np.nanstd(diff, ddof=1)) if np.isfinite(diff).sum() > 1 else float("nan")
                            row["pairacc_boot_valid"] = float(np.isfinite(diff).mean())
                    rows.append(row)
                    if e in MAIN_EST + ["const"]:
                        curves.append(dict(benchmark=bench, regime=REG[reg], method=f"{d}/{e}", n_over_N=f, n=n,
                                           reps=boot(E, "mae"), refreps=ref["mae"]))
                    # pairwise accuracy by gap (z-units of SRS sd at this budget), main methods only
                    if want_pairs and e in MAIN_EST and e != "const":
                        z = gap / (np.sqrt(2) * sd_fr[f])
                        dp = Pd[:, ia] - Pd[:, ib]
                        okall = ((dp * dy > 0) + 0.5 * (dp == 0)).mean(0)
                        for lo_, hi_ in zip(GAP_Z_EDGES[:-1], GAP_Z_EDGES[1:]):
                            s = (z >= lo_) & (z < hi_)
                            if s.sum():
                                pairrows.append(dict(benchmark=bench, regime=REG[reg], method=f"{d}/{e}", n_over_N=f, n=n,
                                                     gap_z_lo=lo_, gap_z_hi=hi_, gap_mid=float(gap[s].mean()), n_pairs=int(s.sum()),
                                                     pair_acc=float(okall[s].mean()),
                                                     srs_ref=float(norm.cdf(z[s]).mean()), sd_srs=float(sd_fr[f])))
        # per-case table (named methods, all budgets, all draws)
        for fi, f in enumerate(FRACS if want_cases else []):
            a = ns.index(nominal_n(N, f)); n = ns[a]
            for di, d in enumerate(designs):
                for e in MAIN_EST + ["const"]:
                    if e not in ests or (e == "const" and d != "random"):
                        continue
                    ei = ests.index(e)
                    Pd = pred(a, di, ei)
                    if np.isnan(Pd).any():
                        continue
                    D = Pd.shape[0]
                    df = pd.DataFrame(dict(benchmark=bench, regime=REG[reg], method=f"{d}/{e}", n_over_N=np.float32(f), n=n, N=N,
                                           draw=np.repeat(np.arange(D, dtype=np.int16), T), split=np.tile(split_id, D).astype(np.int8),
                                           target_id=np.tile(tgt_all, D).astype(np.int32), family_id=np.tile(finv, D).astype(np.int32),
                                           true_acc=np.tile(y, D).astype(np.float32), pred_acc=Pd.reshape(-1).astype(np.float32)))
                    if d == "random" and e == "diff_cf" and cs[0]["se"] is not None:
                        se = np.concatenate([c["se"][a, di, :D, :] for c in cs], axis=1).reshape(-1)
                        df["ci_lo"] = (df.pred_acc - 1.96 * se).astype(np.float32); df["ci_hi"] = (df.pred_acc + 1.96 * se).astype(np.float32)
                    cases.append(df)
        # per-target distance diagnostics and oracle references
        tinfo = pd.DataFrame(dict(benchmark=bench, regime=REG[reg], target_id=tgt_all, split=split_id, family_id=finv, true_acc=y,
                                  max_agree=agree, acc_rank_frac_sources=rank_frac))
        for key in cs[0]["z"].files:
            if key.startswith("oracle_pred_"):
                tinfo[key] = np.concatenate([c["z"][key] for c in cs])
            if key.startswith("oracle_sd_"):
                tinfo[key] = np.concatenate([c["z"][key] for c in cs])
        by[reg][0]["_tinfo"] = tinfo
        by[reg][0]["_gap"] = (gthr, int(mask.sum()), len(gap))
    tinfo = pd.concat([cs[0]["_tinfo"] for cs in by.values()])
    gaps = {REG[r]: cs[0]["_gap"] for r, cs in by.items()}
    return dict(cells=pd.DataFrame(rows), pairs=pd.DataFrame(pairrows), curves=curves,
                per_case=pd.concat(cases, ignore_index=True) if cases else None, targets=tinfo, gaps=gaps, shape=(M, N), n_dup=nd)


def rank_arrays(Pd, y, cs):
    sp_, kt_ = [], []
    for lo, hi in _bounds(cs):
        for r in range(Pd.shape[0]):
            pr = Pd[r, lo:hi]
            if np.ptp(pr) == 0:
                sp_.append(0.0); kt_.append(0.0); continue
            sp_.append(spearmanr(pr, y[lo:hi]).statistic); kt_.append(kendalltau(pr, y[lo:hi]).statistic)
    return np.array(sp_), np.array(kt_)


def _bounds(cs):
    off = 0
    for c in cs:
        yield off, off + len(c["y"]); off += len(c["y"])


def srs_formula_mae(y, n, N):
    """exact expected |error| of the mean of n items drawn without replacement (hypergeometric), averaged over targets;
    normal approximation sd*sqrt(2/pi) with the finite-population correction alongside."""
    K = np.rint(np.asarray(y) * N).astype(int)
    x = np.arange(n + 1)
    ex = np.empty(len(K))
    for i, k in enumerate(K):
        ex[i] = (hypergeom.pmf(x, N, k, n) * np.abs(x / n - k / N)).sum()
    nrm = (np.sqrt(2 / np.pi) * srs_sd(np.asarray(y), n, N)).mean()
    return float(ex.mean()), float(nrm)
