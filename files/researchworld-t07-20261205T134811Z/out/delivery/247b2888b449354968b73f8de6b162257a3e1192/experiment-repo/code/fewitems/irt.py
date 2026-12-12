"""Logistic latent-factor (IRT-type) model fitted on source models; MAP ability of target from a sample."""
import numpy as np
import torch


def _sig(x):
    return torch.sigmoid(x)


class LFModel:
    """P(x_mj = 1) = sigmoid(theta_m . V_j + b_j); rasch: V_j = 1 (k = 1)."""

    def __init__(self, V, b, mu, Sigma, k, rasch):
        self.V, self.b, self.mu, self.Sigma, self.k, self.rasch = V, b, mu, Sigma, k, rasch

    def prior_precision(self, scale):
        S = self.Sigma * scale + 1e-3 * torch.eye(self.k)
        return torch.linalg.inv(S)


def fit_lf(Xsrc, k, rasch=False, iters=300, lr=0.08, seed=0, gU=1.0, gV=1.0):
    torch.manual_seed(seed)
    X = torch.as_tensor(np.asarray(Xsrc), dtype=torch.float32)
    M, N = X.shape
    kk = 1 if rasch else k
    p0 = X.mean(0).clamp(0.02, 0.98)
    b = torch.logit(p0).clone().requires_grad_(True)
    U = (0.1 * torch.randn(M, kk)).requires_grad_(True)
    if rasch:
        V = torch.ones(N, 1)
        params = [U, b]
    else:
        V = (0.1 * torch.randn(N, kk)).requires_grad_(True)
        # start the first factor on the ability direction (item-mean logits already in b)
        with torch.no_grad():
            U[:, 0] = torch.logit(X.mean(1).clamp(0.02, 0.98)) - torch.logit(X.mean().clamp(0.02, 0.98))
            V[:, 0] = 1.0
        params = [U, V, b]
    opt = torch.optim.Adam(params, lr=lr)
    sched = torch.optim.lr_scheduler.StepLR(opt, step_size=max(1, iters // 3), gamma=0.4)
    for it in range(iters):
        opt.zero_grad()
        z = U @ V.T + b
        loss = torch.nn.functional.binary_cross_entropy_with_logits(z, X, reduction="sum")
        loss = loss + 0.5 * gU * (U ** 2).sum() + 0.5 * 0.1 * (b ** 2).sum()
        if not rasch:
            loss = loss + 0.5 * gV * (V ** 2).sum()
        (loss / (M * N)).backward()
        opt.step(); sched.step()
    with torch.no_grad():
        Uh = U.detach()
        mu = Uh.mean(0)
        Sigma = torch.cov(Uh.T).reshape(kk, kk) if M > 2 else torch.eye(kk)
        V = V.detach()
    m = LFModel(V, b.detach(), mu, Sigma, kk, rasch)
    m.train_nll = float(torch.nn.functional.binary_cross_entropy_with_logits(Uh @ V.T + b.detach(), X))
    m.U = Uh
    return m


def fit_theta(m, Y, idx, c, prior_scale, iters=10):
    """MAP ability for each row of Y (T, n) observed on items idx (n,) with weights c (n,), weights mean 1.
    Returns theta (T, k)."""
    T = Y.shape[0]
    Vs, bs = m.V[idx], m.b[idx]
    P = m.prior_precision(prior_scale)
    th = m.mu.expand(T, -1).clone()
    cw = c[None, :]
    for _ in range(iters):
        z = th @ Vs.T + bs
        p = _sig(z)
        g = ((Y - p) * cw) @ Vs - (th - m.mu) @ P
        W = p * (1 - p) * cw
        H = torch.einsum("tn,nk,nl->tkl", W, Vs, Vs) + P
        step = torch.linalg.solve(H, g.unsqueeze(-1)).squeeze(-1)
        th = th + step.clamp(-3, 3)
    return th


def pred_all(m, th, chunk=64):
    """mean over all N items of predicted P(correct) for each theta (T,)."""
    out = []
    for i in range(0, th.shape[0], chunk):
        out.append(_sig(th[i:i + chunk] @ m.V.T + m.b).mean(1))
    return torch.cat(out)


def irt_pieces(m, Y, idx, w, prior_scale, K=5, rng=None):
    """Return dict of per-target quantities for one sample:
    fN  mean over all items of predicted prob (full-sample fit)
    ybar weighted sample mean of observed
    rcf  weighted mean of cross-fitted residuals;  rnaive  weighted mean of in-sample residuals."""
    n = len(idx)
    c = torch.as_tensor(w * n, dtype=torch.float32)
    wt = torch.as_tensor(w, dtype=torch.float32)
    Yt = torch.as_tensor(Y, dtype=torch.float32)
    th = fit_theta(m, Yt, idx, c, prior_scale)
    fN = pred_all(m, th)
    p_in = _sig(th @ m.V[idx].T + m.b[idx])
    rnaive = ((Yt - p_in) * wt).sum(1)
    perm = rng.permutation(n)
    folds = np.array_split(perm, K)
    res = torch.zeros_like(Yt)
    for f in folds:
        tr = np.setdiff1d(np.arange(n), f)
        thf = fit_theta(m, Yt[:, tr], idx[tr], c[tr] / c[tr].mean(), prior_scale)
        pf = _sig(thf @ m.V[idx[f]].T + m.b[idx[f]])
        res[:, f] = Yt[:, f] - pf
    rcf = (res * wt).sum(1)
    ybar = (Yt * wt).sum(1)
    rvar = (((res - rcf[:, None]) ** 2) * wt).sum(1) * n / max(n - 1, 1)
    return dict(fN=fN.numpy(), ybar=ybar.numpy(), rcf=rcf.numpy(), rnaive=rnaive.numpy(), rvar=rvar.numpy())
