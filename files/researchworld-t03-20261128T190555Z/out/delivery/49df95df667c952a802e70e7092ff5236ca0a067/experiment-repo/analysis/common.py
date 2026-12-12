"""Shared loading and vectorised per-run read-outs.

A raw cell directory (results/raw/<dataset>_<model>_s<seed><tag>/) holds meta.json, ref.npz (phi*, kind, se, fx) and one
npz per (explainer arm, budget m): phi [n, R, d], se [n, R, d] (nan where the explainer has no SE), evals [n, R], secs [n, R].
"""
import glob, json, os
import numpy as np

ARM_NAMES = dict(shapK="KernelSHAP (shap, l1_reg=False)", shapKdef="KernelSHAP (shap, shipped default)",
                 shapP="PermutationExplainer (shap)", shapS="SamplingExplainer (shap)",
                 covK="Covert-Lee KernelSHAP (estimated A, paired)", unb="Covert-Lee unbiased (known A, paired)",
                 lev="Leverage SHAP (reimplementation)", perm="Antithetic permutation (own)")
KS = (1, 3, 5)
RAW = os.path.join(os.path.dirname(__file__), "..", "results", "raw")


def cells(root=RAW):
    """yield (cell_name, path) for every raw cell with a reference file"""
    for p in sorted(glob.glob(f"{root}/*")):
        if os.path.exists(f"{p}/ref.npz") and os.path.exists(f"{p}/meta.json"):
            yield os.path.basename(p), p


def load_meta(path):
    return json.load(open(f"{path}/meta.json"))


def load_ref(path, d=None):
    """phi*, kind, se, f(x). RF cells store shap's [d,2] class output flattened (feature-major): keep the class-1 column."""
    r = np.load(f"{path}/ref.npz", allow_pickle=True)
    phi, se = r["phi"].astype(float), r["se"]
    if d is not None and phi.shape[1] == 2 * d:
        phi, se = phi[:, 1::2], (se[:, 1::2] if se.shape[1] == 2 * d else se)
    return phi, r["kind"], se, r["fx"]


def load_runs(path, meta):
    """dict (arm, m) -> npz with consistency check against meta (n_inst, R)"""
    out = {}
    for fp in sorted(glob.glob(f"{path}/*_m*.npz")):
        b = os.path.basename(fp)[:-4]; arm, m = b.rsplit("_m", 1)
        z = np.load(fp)
        n, R, d = z["phi"].shape
        assert (n, R, d) == (meta["n_inst"], meta["R"], meta["d"]), (fp, z["phi"].shape, meta["n_inst"], meta["R"], meta["d"])
        out[(arm, None if m == "None" else int(m))] = z
    return out


def ranks(a):
    """a [..., d] -> position of each feature in descending |a| order (0 = largest); stable ties"""
    order = np.argsort(-np.abs(a), axis=-1, kind="stable")
    pos = np.argsort(order, axis=-1)
    return pos, order


def run_level(phi, ref, se=None, k=3, eps=0.1):
    """Per-run read-outs for phi [n,R,d] against ref [n,d]. Returns dict of arrays [n,R] (and per-instance [n] for gaps).
    correct      : run's top-k set == phi*'s top-k set
    correct_eps  : run's top-k set is eps-correct under phi* (min_{j in S}|phi*_j| >= (1-eps) max_{j not in S}|phi*_j|)
    recovery     : |overlap| / k
    sign         : share of phi*'s top-k features whose sign the run reproduces
    margin_raw   : (|phi^|_(k) - |phi^|_(k+1)) / ||phi^||_2, the run's own margin (certificate-free)
    z_plug       : (|phi^|_(k) - |phi^|_(k+1)) / sqrt(se_(k)^2 + se_(k+1)^2) from the run's own SE (nan without SE)"""
    n, R, d = phi.shape
    pos_r, ord_r = ranks(ref)                   # [n,d]
    pos_p, ord_p = ranks(phi)                   # [n,R,d]
    in_ref = pos_r < k                          # [n,d]
    in_run = pos_p < k                          # [n,R,d]
    ov = (in_run & in_ref[:, None, :]).sum(-1)
    aref = np.abs(ref)
    # eps-correct
    big = np.inf
    minS = np.where(in_run, aref[:, None, :], big).min(-1)
    maxO = np.where(~in_run, aref[:, None, :], -big).max(-1)
    out = dict(correct=(ov == k).astype(float), recovery=ov / k,
               correct_eps=(minS >= (1 - eps) * maxO).astype(float))
    sg = np.sign(phi) == np.sign(ref)[:, None, :]
    out["sign"] = (sg & in_ref[:, None, :]).sum(-1) / k
    sa = np.take_along_axis(np.abs(phi), ord_p, axis=-1)          # sorted |phi^| desc
    gap_run = sa[..., k - 1] - sa[..., k]
    out["margin_raw"] = gap_run / (np.linalg.norm(phi, axis=-1) + 1e-12)
    if se is not None and not np.all(np.isnan(se)):
        sk = np.take_along_axis(se, ord_p, axis=-1)
        out["z_plug"] = gap_run / np.sqrt(sk[..., k - 1] ** 2 + sk[..., k] ** 2 + 1e-24)
    else:
        out["z_plug"] = np.full((n, R), np.nan)
    out["_masks_run"] = in_run
    return out


def ref_gap(ref, k):
    a = np.sort(np.abs(ref), axis=-1)[:, ::-1]
    return a[:, k - 1] - a[:, k]


def nogueira_inst(masks):
    """masks [n,R,d] bool -> Nogueira et al. (2018) stability per instance [n]"""
    Z = masks.astype(float); n, R, d = Z.shape
    pf = Z.mean(1); kbar = Z.sum(-1).mean(1)
    s2 = R / (R - 1) * pf * (1 - pf)
    den = (kbar / d) * (1 - kbar / d)
    return 1 - s2.mean(-1) / np.where(den > 0, den, np.nan)


def pair_agree(masks):
    """P[two distinct reruns pick the identical top-k set], per instance [n] (repeatability)"""
    n, R, d = masks.shape
    out = np.zeros(n)
    for i in range(n):
        keys = {}
        for r in range(R):
            keys[masks[i, r].tobytes()] = keys.get(masks[i, r].tobytes(), 0) + 1
        out[i] = sum(v * (v - 1) for v in keys.values()) / (R * (R - 1))
    return out


def rbo_runs(phi, ref, p=0.9):
    """extrapolated RBO (Webber et al. 2010 eq. 32) between each run's |phi| ranking and phi*'s, full depth d; [n,R]"""
    n, R, d = phi.shape
    pos_r, _ = ranks(ref); pos_p, _ = ranks(phi)
    m = np.maximum(pos_p, pos_r[:, None, :])                       # a feature is in both top-i sets iff max pos < i
    cnt = np.zeros((n, R, d + 1))
    np.add.at(cnt, (np.arange(n)[:, None, None], np.arange(R)[None, :, None], m), 1)
    x = np.cumsum(cnt, -1)[..., :d]                                # x_i = overlap at depth i+1
    dd = np.arange(1, d + 1)
    s = (p ** (dd - 1) * x / dd).sum(-1)
    return (x[..., -1] / d) * p ** d + (1 - p) * s     # (1-p)/p * sum x_i/i p^i, with s carrying p^(i-1)


def rl2(phi, ref):
    return np.linalg.norm(phi - ref[:, None, :], axis=-1) / (np.linalg.norm(ref, axis=-1)[:, None] + 1e-12)


def clopper_pearson(x, n, alpha=0.05):
    from scipy.stats import beta
    lo = 0.0 if x == 0 else beta.ppf(alpha / 2, x, n - x + 1)
    hi = 1.0 if x == n else beta.ppf(1 - alpha / 2, x + 1, n - x)
    return lo, hi


def boot_mean(x, B=2000, seed=0, cluster=None):
    """percentile cluster bootstrap CI of mean(x). x [N]; cluster [N] labels (None -> iid units).
    With clusters: resample clusters, then units within each drawn cluster (two-stage)."""
    x = np.asarray(x, float); ok = ~np.isnan(x)
    rng = np.random.default_rng(seed)
    if cluster is None:
        x = x[ok]
        if len(x) == 0: return np.nan, np.nan, np.nan
        m = x[rng.integers(0, len(x), (B, len(x)))].mean(1)
        return float(x.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))
    cl = np.asarray(cluster)[ok]; x = x[ok]
    groups = [x[cl == c] for c in np.unique(cl)]
    G = len(groups); ms = np.empty(B)
    for b in range(B):
        sel = rng.integers(0, G, G)
        ms[b] = np.mean([groups[g][rng.integers(0, len(groups[g]), len(groups[g]))].mean() for g in sel])
    return float(np.mean([g.mean() for g in groups])), float(np.percentile(ms, 2.5)), float(np.percentile(ms, 97.5))
