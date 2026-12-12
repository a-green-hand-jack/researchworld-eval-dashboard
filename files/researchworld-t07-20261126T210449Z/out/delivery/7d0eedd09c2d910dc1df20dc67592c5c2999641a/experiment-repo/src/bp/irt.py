"""Multidimensional 2PL IRT fitted on source models; MAP ability of a new model on a few items."""
import numpy as np
import torch

torch.set_num_threads(int(__import__("os").environ.get("BP_THREADS", "2")))


def fit_irt(S, d=1, steps=300, lr=0.05, prior_item=1.0, seed=0):
    """S: (m, N) 0/1. Returns A (N,d), b (N,) numpy float32. P(correct)=sigmoid(theta.A_j + b_j).
    theta ~ N(0, I) (prior precision 1), items L2-regularised toward a=1/sqrt(d) (weak)."""
    g = torch.Generator().manual_seed(seed)
    S = torch.as_tensor(S, dtype=torch.float32)
    m, N = S.shape
    th = (0.1 * torch.randn(m, d, generator=g)).requires_grad_()
    A = (torch.ones(N, d) / d ** 0.5 + 0.05 * torch.randn(N, d, generator=g)).requires_grad_()
    p0 = S.mean(0).clamp(0.02, 0.98)
    b = torch.log(p0 / (1 - p0)).clone().requires_grad_()
    # identify theta direction: init theta[:,0] by standardised logit of source accuracy
    acc = S.mean(1).clamp(0.02, 0.98)
    z = torch.log(acc / (1 - acc))
    with torch.no_grad():
        th[:, 0] += (z - z.mean()) / (z.std() + 1e-6)
    opt = torch.optim.Adam([th, A, b], lr=lr)
    for _ in range(steps):
        opt.zero_grad()
        lg = th @ A.T + b
        loss = torch.nn.functional.binary_cross_entropy_with_logits(lg, S, reduction="sum")
        loss = loss + 0.5 * (th ** 2).sum() + 0.5 * prior_item * ((A - 1 / d ** 0.5) ** 2).sum() * 0.1
        loss.backward()
        opt.step()
    return A.detach().numpy(), b.detach().numpy()


def map_ability(A, b, idx, y, prec=0.05, iters=12):
    """Batched Newton MAP of ability.
    A (N,d), b (N,), idx (D,n) item indices, y (t,D,n) 0/1. Returns theta (t,D,d)."""
    A = torch.as_tensor(A)
    b = torch.as_tensor(b)
    idx = torch.as_tensor(idx)
    y = torch.as_tensor(y, dtype=torch.float32)
    AI = A[idx]  # (D,n,d)
    bI = b[idx]  # (D,n)
    t, D, n = y.shape
    d = A.shape[1]
    th = torch.zeros(t, D, d)
    eye = torch.eye(d)
    for _ in range(iters):
        lg = torch.einsum("dnk,tdk->tdn", AI, th) + bI
        p = torch.sigmoid(lg)
        grad = torch.einsum("dnk,tdn->tdk", AI, y - p) - prec * th
        w = p * (1 - p)
        H = torch.einsum("dnk,tdn,dnj->tdkj", AI, w, AI) + prec * eye
        step = torch.linalg.solve(H, grad.unsqueeze(-1)).squeeze(-1)
        th = th + step.clamp(-2, 2)
        th = th.clamp(-12, 12)
    return th


def predict_all(A, b, theta):
    """theta (t,D,d) -> predicted item probabilities (t,D,N) is large; return only the mean (t,D)
    and, on request, per-item via `item_probs`."""
    A = torch.as_tensor(A)
    b = torch.as_tensor(b)
    N = A.shape[0]
    out = torch.zeros(theta.shape[:2])
    for s in range(0, N, 4096):
        lg = torch.einsum("jk,tdk->tdj", A[s:s + 4096], theta) + b[s:s + 4096]
        out += torch.sigmoid(lg).sum(-1)
    return (out / N).numpy()


def item_probs(A, b, theta, idx):
    """predicted probabilities at items idx (D,n) for theta (t,D,d) -> (t,D,n)."""
    A = torch.as_tensor(A)
    b = torch.as_tensor(b)
    idx = torch.as_tensor(idx)
    lg = torch.einsum("dnk,tdk->tdn", A[idx], theta) + b[idx]
    return torch.sigmoid(lg).numpy()
