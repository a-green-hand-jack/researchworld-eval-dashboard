"""Claim scores of an estimate phi_hat (..., d) against the exact value phi_star (d,). Rankings by |phi|."""
import numpy as np

P_RBO = 0.9
SIGN_EPS = 0.05


def rbo_ext(rank_a, rank_b, p=P_RBO):
    """RBO extrapolated (Webber et al. 2010, eq. 32) for two equal-length ordered lists, vectorised on the
    leading axes of rank_a (..., k); rank_b (k,) or broadcastable."""
    k = rank_a.shape[-1]
    X = np.zeros(rank_a.shape[:-1] + (k,))
    for dep in range(1, k + 1):
        a = rank_a[..., :dep]; b = np.broadcast_to(rank_b, rank_a.shape)[..., :dep]
        X[..., dep - 1] = (a[..., :, None] == b[..., None, :]).any(-1).sum(-1)
    dd = np.arange(1, k + 1)
    return X[..., -1] / k * p ** k + (1 - p) / p * (X / dd * p ** dd).sum(-1)


def topk_order(phi, k):
    return np.argsort(-np.abs(phi), axis=-1, kind="stable")[..., :k]


def claim_scores(phi_hat, phi_star):
    d = phi_star.shape[-1]
    ref_order = np.argsort(-np.abs(phi_star), kind="stable")
    out = {}
    top = topk_order(phi_hat, 5)
    out["top1"] = (top[..., 0] == ref_order[0]).astype(np.float32)
    ks = [3] + ([5] if d >= 15 else [])
    for k in ks:
        tk = top[..., :k]
        ov = (tk[..., :, None] == ref_order[:k][None, :]).any(-1).sum(-1) if tk.ndim == 1 else \
            (tk[..., :, None] == ref_order[:k]).any(-1).sum(-1)
        out[f"top{k}set"] = (ov == k).astype(np.float32)
        out[f"top{k}ov"] = (ov / k).astype(np.float32)
        out[f"top{k}kappa"] = ((ov / k - k / d) / (1 - k / d)).astype(np.float32)
        out[f"rank{k}rbo"] = rbo_ext(tk, ref_order[:k]).astype(np.float32)
        out[f"rank{k}exact"] = (tk == ref_order[:k]).all(-1).astype(np.float32)
    elig = np.abs(phi_star) >= SIGN_EPS * np.abs(phi_star).max()
    same = np.sign(phi_hat[..., elig]) == np.sign(phi_star[elig])
    out["sign"] = same.mean(-1).astype(np.float32)
    out["signall"] = same.all(-1).astype(np.float32)
    rel = np.linalg.norm(phi_hat - phi_star, axis=-1) / np.linalg.norm(phi_star)
    out["relL2"] = rel.astype(np.float32)
    for dl, nm in ((0.05, "05"), (0.10, "10"), (0.20, "20")):
        out[f"l2ok{nm}"] = (rel <= dl).astype(np.float32)
    return out


BINARY = {"top1", "top3set", "top5set", "rank3exact", "rank5exact", "signall", "l2ok05", "l2ok10", "l2ok20"}
# claims entering the verdict table (Protocol): primary reliability score per claim
VERDICT_CLAIMS = ["top1", "top3set", "rank3rbo", "sign", "l2ok10"]
