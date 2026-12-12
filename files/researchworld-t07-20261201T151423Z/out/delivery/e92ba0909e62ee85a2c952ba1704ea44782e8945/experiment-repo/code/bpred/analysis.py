"""Metrics and family-bootstrap on stored cell predictions.

Unit of resampling = model family (global family label, so that the same families are resampled in every
benchmark of the same leaderboard).  A replicate gives every target model the multiplicity of its family;
all metrics (MAE, RMSE, ESS, Kendall tau-b, Spearman, pairwise accuracies) are recomputed with those weights,
the same weights for every method (paired)."""
import glob, json, os
import numpy as np

RAW = os.environ.get("BP_RAW", "/hutian/results_raw")


class Cells:
    """All partitions of one (benchmark, split, S)."""

    def __init__(self, bench, split, S, raw=RAW, max_parts=None):
        self.bench, self.split, self.S = bench, split, S
        files = sorted(glob.glob(os.path.join(raw, bench, f"{split}_S{S}_p*.npz")),
                       key=lambda f: int(f.rsplit("_p", 1)[1].split(".")[0]))
        if max_parts:
            files = files[:max_parts]
        self.parts = []
        for f in files:
            z = np.load(f, allow_pickle=True)
            meta = json.loads(str(z["meta"]))
            self.parts.append(dict(z={k: z[k] for k in z.files if k not in ("meta",)}, meta=meta))
        self.N = self.parts[0]["meta"]["N"] if self.parts else None

    def __len__(self):
        return len(self.parts)

    def methods(self):
        names = set()
        for k in self.parts[0]["z"]:
            if "__k" in k and not k.endswith("__var"):
                names.add(k.split("__k")[0])
        return sorted(names)

    def ks(self):
        return sorted({int(k.split("__k")[1]) for k in self.parts[0]["z"] if "__k" in k and not k.endswith("__var")})

    def fams(self):
        return sorted({f for p in self.parts for f in p["z"]["fam_t"]})

    def n_targets(self):
        return [int(p["meta"]["n_targets"]) for p in self.parts]


def fam_counts(fam_universe, B, seed):
    """(F, B) multinomial family multiplicities; replicate 0 is the original sample (all ones)."""
    rng = np.random.default_rng(seed)
    F = len(fam_universe)
    C = np.empty((F, B + 1))
    C[:, 0] = 1
    for b in range(1, B + 1):
        C[:, b] = np.bincount(rng.integers(0, F, F), minlength=F)
    return C


def weights_for(cells, fam_index, C):
    """list over partitions of (T, B+1) weight arrays."""
    out = []
    for p in cells.parts:
        idx = np.array([fam_index[f] for f in p["z"]["fam_t"]])
        out.append(C[idx])
    return out


def _stats(cells, method, k):
    """per partition: err (R,T) float64 and truth (T)."""
    key = f"{method}__k{k}"
    res = []
    for p in cells.parts:
        z = p["z"]
        if key not in z:
            res.append(None)
            continue
        res.append((z[key].astype(np.float64) - z["truth"][None, :].astype(np.float64), z["truth"].astype(np.float64)))
    return res


def pooled_error_metrics(cells, method, k, W):
    """MAE, RMSE, bias, MSE and pooled s^2 under weights W (list of (T,B+1)).  Returns dict of arrays (B+1,)."""
    st = _stats(cells, method, k)
    N = cells.N
    num_mae = 0; num_mse = 0; num_b = 0; num_s2 = 0; den = 0
    for s, w in zip(st, W):
        if s is None:
            continue
        e, tr = s
        mae_t = np.abs(e).mean(0); mse_t = (e ** 2).mean(0); b_t = e.mean(0)
        s2_t = N / (N - 1) * tr * (1 - tr)
        num_mae = num_mae + mae_t @ w
        num_mse = num_mse + mse_t @ w
        num_b = num_b + b_t @ w
        num_s2 = num_s2 + s2_t @ w
        den = den + w.sum(0)
    mse = num_mse / den
    s2 = num_s2 / den
    ess = N * s2 / (N * mse + s2 + 1e-18)
    return dict(MAE=num_mae / den, RMSE=np.sqrt(mse), MSE=mse, BIAS=num_b / den, ESS=ess, ESS_RATIO=ess / k,
                ESS_TRUNC=(ess > N))


def srs_exact_mse(cells, k, W):
    """exact SRS MSE (1-k/N) s^2/k pooled with the same weights (no simulation)."""
    N = cells.N
    num = 0; den = 0
    for p, w in zip(cells.parts, W):
        tr = p["z"]["truth"].astype(np.float64)
        s2 = N / (N - 1) * tr * (1 - tr)
        num = num + ((1 - k / N) * s2 / k) @ w
        den = den + w.sum(0)
    return num / den


def _sign_mats(pred):
    """pred (R,T) -> sign differences (R,T,T) int8"""
    return np.sign(pred[:, :, None] - pred[:, None, :]).astype(np.int8)


def rank_metrics(cells, method, k, W, ci_draws=5, close_gap=0.02, top_frac=0.1, min_T=10, acc_metrics=True):
    """Weighted Kendall tau-b, close-pair and top-decile pairwise accuracy, averaged over draws and partitions.
    Returns dict of (B+1,) arrays plus tie fraction (point estimate only).  Spearman by weights via weighted
    mid-rank correlation is approximated by the point estimate only (scipy) and bootstrap over partitions."""
    key = f"{method}__k{k}"
    B1 = W[0].shape[1]
    tie_frac = []
    acc_tau = np.zeros(B1); acc_close = np.zeros(B1); acc_top = np.zeros(B1)
    cnt_t = np.zeros(B1); cnt_c = np.zeros(B1); cnt_p = np.zeros(B1)   # partitions where each metric is defined (per replicate)
    for p, w in zip(cells.parts, W):
        z = p["z"]
        if key not in z or len(z["truth"]) < min_T:
            continue
        pred = z[key].astype(np.float64)
        if pred.shape[0] == 1 and np.ptp(pred) == 0:
            return None  # constant predictor: ranks undefined
        tr = z["truth"].astype(np.float64)
        R = pred.shape[0]
        sel = np.arange(min(R, ci_draws))
        SX = _sign_mats(pred[sel]).astype(np.float32)
        SY = np.sign(tr[:, None] - tr[None, :]).astype(np.float32)
        M = SX * SY[None]
        wf = w.astype(np.float32)
        tmp = M @ wf                                    # (R,T,B1)
        num = (tmp * wf[None]).sum(1)                   # (R,B1)
        dx = ((SX ** 2) @ wf * wf[None]).sum(1)
        dy = ((SY ** 2) @ wf * wf).sum(0)[None]
        tau = num / np.sqrt(np.maximum(dx * dy, 1e-12))
        tau = np.where(dx * dy > 0, tau, np.nan)
        if acc_metrics:
            # pairwise accuracy: concordant(+0.5 ties) among pairs with true order known
            same = (SY != 0).astype(np.float32)
            conc = ((SX * SY[None]) > 0).astype(np.float32) + 0.5 * ((SX == 0) & (SY[None] != 0)).astype(np.float32)
            close_mask = same * (np.abs(tr[:, None] - tr[None, :]) <= close_gap)
            thr = np.quantile(tr, 1 - top_frac)
            topv = (tr >= thr).astype(np.float32)
            top_mask = same * (topv[:, None] * topv[None, :])

            def wacc(mask):
                n = ((mask @ wf) * wf).sum(0)
                c = (((conc * mask[None]) @ wf) * wf[None]).sum(1)
                return c, n
            cc, nc = wacc(close_mask)
            ct, nt = wacc(top_mask)
            acc_close += np.where(nc > 0, cc.mean(0) / np.maximum(nc, 1e-12), 0)
            acc_top += np.where(nt > 0, ct.mean(0) / np.maximum(nt, 1e-12), 0)
            cnt_c += (nc > 0)
            cnt_p += (nt > 0)
        with np.errstate(all="ignore"):
            fin = np.isfinite(tau).any(0)
            acc_tau += np.where(fin, np.nanmean(tau, 0), 0.0)
            cnt_t += fin
        tie_frac.append(float((SX[:, np.triu_indices(len(tr), 1)[0], np.triu_indices(len(tr), 1)[1]] == 0).mean()))
    if not tie_frac:
        return None
    # a partition in which a metric is undefined under the bootstrap weights (e.g. no top-decile pair survives) drops out of
    # that metric's average; it must not enter as a zero
    cnt_t, cnt_c, cnt_p = (np.where(c > 0, c, np.nan) for c in (cnt_t, cnt_c, cnt_p))
    out = dict(TAU=acc_tau / cnt_t, TIE_FRAC=float(np.mean(tie_frac)))
    if acc_metrics:
        out.update(CLOSE_ACC=acc_close / cnt_c, TOP_ACC=acc_top / cnt_p)
    return out


def spearman_point(cells, method, k, max_draws=10, min_T=10):
    """Mean Spearman rho (mid-ranks) over partitions with >= min_T targets and the first max_draws draws; point
    estimate only.  nan when a prediction vector is constant."""
    from scipy.stats import rankdata
    key = f"{method}__k{k}"
    v = []
    for p in cells.parts:
        z = p["z"]
        if key not in z or len(z["truth"]) < min_T:
            continue
        pred = z[key][:max_draws].astype(np.float64)
        if (np.ptp(pred, axis=1) == 0).any():
            return np.nan
        rp = rankdata(pred, axis=1)
        rt = rankdata(z["truth"].astype(np.float64))
        rp = rp - rp.mean(1, keepdims=True)
        rt = rt - rt.mean()
        v.extend(((rp * rt).sum(1) / np.sqrt((rp ** 2).sum(1) * (rt ** 2).sum())).tolist())
    return float(np.mean(v)) if v else np.nan
