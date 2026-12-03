"""Logistic latent-factor (multidimensional 2PL) item model fitted on source models, and batched MAP
ability estimation for new models with item parameters held fixed.  CPU / torch."""
import numpy as np
import torch

torch.set_num_threads(int(__import__("os").environ.get("BP_THREADS", "1")))


def fit_irt(X, D, seed=0, epochs=400, lr=0.05, lam_theta=1.0, lam_a=0.05, lam_b=0.01):
    """X: (S, N) 0/1.  logit = theta a^T + b.  Returns A (N,D), b (N,), theta (S,D).
    Penalised MLE (Adam, full batch).  Penalty: lam_theta/2 |theta|^2 (per model), small ridge on a and b so
    that all-zero / all-one items stay finite."""
    g = torch.Generator().manual_seed(seed)
    S, N = X.shape
    Y = torch.as_tensor(X, dtype=torch.float32)
    mu = Y.mean(0).clamp(0.01, 0.99)
    b = torch.log(mu / (1 - mu)).clone().requires_grad_(True)
    A = (0.1 * torch.randn(N, D, generator=g)).requires_grad_(True)
    th = (0.1 * torch.randn(S, D, generator=g)).requires_grad_(True)
    with torch.no_grad():
        th[:, 0] = torch.as_tensor((X.mean(1) - X.mean()) * 4, dtype=torch.float32)
        A[:, 0] += 1.0
    opt = torch.optim.Adam([A, b, th], lr=lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    for _ in range(epochs):
        opt.zero_grad()
        z = th @ A.T + b
        loss = torch.nn.functional.binary_cross_entropy_with_logits(z, Y, reduction="sum")
        loss = loss + 0.5 * lam_theta * (th ** 2).sum() + 0.5 * lam_a * (A ** 2).sum() + 0.5 * lam_b * (b ** 2).sum()
        loss.backward()
        opt.step()
        sched.step()
    return A.detach().numpy().astype(np.float64), b.detach().numpy().astype(np.float64), th.detach().numpy().astype(np.float64)


def ability_map(Y, Ak, bk, lam=1.0, iters=12, wts=None):
    """Batched MAP ability.  Y: (B,k) 0/1 responses, Ak: (k,D) or (B,k,D) discrimination, bk: (k,) or (B,k).
    Newton with prior N(0, 1/lam I).  Returns theta (B,D)."""
    Y = np.asarray(Y, dtype=np.float64)
    B, k = Y.shape
    if Ak.ndim == 2:
        Ak = np.broadcast_to(Ak, (B,) + Ak.shape)
        bk = np.broadcast_to(bk, (B, k))
    D = Ak.shape[2]
    th = np.zeros((B, D))
    I = np.eye(D)
    for _ in range(iters):
        z = np.einsum("bkd,bd->bk", Ak, th) + bk
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
        r = Y - p
        if wts is not None:
            r = r * wts
        g = np.einsum("bk,bkd->bd", r, Ak) - lam * th
        w = p * (1 - p)
        if wts is not None:
            w = w * wts
        H = np.einsum("bk,bkd,bke->bde", w, Ak, Ak) + lam * I
        step = np.linalg.solve(H, g[..., None])[..., 0]
        step = np.clip(step, -3, 3)
        th = th + step
    return th


def predict_probs_mean(th, A, b, chunk=256):
    """mean over all N items of sigma(theta a^T + b): (B,) ; also returns nothing else."""
    out = np.empty(th.shape[0])
    for i in range(0, th.shape[0], chunk):
        z = th[i:i + chunk] @ A.T + b
        out[i:i + chunk] = (1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))).mean(1)
    return out


def fit_irt_newton(X, D, seed=0, iters=25, lam_theta=1.0, lam_a=0.05, lam_b=0.01, damp=1.0):
    """Alternating (block-Newton) penalised joint MLE of the same model as fit_irt, ~10x faster.
    Items: one Newton step per item on (a_i, b_i); persons: one Newton step per model on theta_s."""
    g = np.random.default_rng(seed)
    S, N = X.shape
    Y = np.asarray(X, dtype=np.float32)
    mu = np.clip(Y.mean(0), 0.01, 0.99)
    b = np.log(mu / (1 - mu)).astype(np.float32)
    A = (0.1 * g.standard_normal((N, D))).astype(np.float32)
    A[:, 0] += 1.0
    th = (0.1 * g.standard_normal((S, D))).astype(np.float32)
    th[:, 0] = (Y.mean(1) - Y.mean()) * 4
    Yt = torch.as_tensor(Y)
    I_D = torch.eye(D)
    pen_item = torch.tensor([lam_a] * D + [lam_b], dtype=torch.float32)
    for it in range(iters):
        T_ = torch.as_tensor(th)
        A_ = torch.as_tensor(A)
        b_ = torch.as_tensor(b)
        # --- item update (a_i, b_i): features f_s = [theta_s, 1]
        P = torch.sigmoid(T_ @ A_.T + b_)               # S x N
        R = Yt - P
        W = P * (1 - P)
        F = torch.cat([T_, torch.ones(S, 1)], 1)         # S x (D+1)
        grad = F.T @ R - pen_item[:, None] * torch.cat([A_, b_[:, None]], 1).T   # (D+1) x N
        H = torch.einsum("sn,sd,se->nde", W, F, F) + torch.diag(pen_item)
        step = torch.linalg.solve(H, grad.T[..., None])[..., 0]            # N x (D+1)
        step = step.clamp(-2, 2) * damp
        A_ = A_ + step[:, :D]
        b_ = b_ + step[:, D]
        # --- person update
        P = torch.sigmoid(T_ @ A_.T + b_)
        R = Yt - P
        W = P * (1 - P)
        grad = R @ A_ - lam_theta * T_
        H = torch.einsum("sn,nd,ne->sde", W, A_, A_) + lam_theta * I_D
        stp = torch.linalg.solve(H, grad[..., None])[..., 0].clamp(-2, 2) * damp
        T_ = T_ + stp
        th, A, b = T_.numpy(), A_.numpy(), b_.numpy()
    return A.astype(np.float64), b.astype(np.float64), th.astype(np.float64)
