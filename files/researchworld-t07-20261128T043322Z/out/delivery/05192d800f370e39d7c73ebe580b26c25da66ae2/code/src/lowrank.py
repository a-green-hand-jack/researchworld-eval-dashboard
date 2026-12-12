"""Logistic low-rank item-response model fitted on source models; per-target ability fits.

logit P[m, j] = c_m + b_j + a_j . theta_m     (d = 0: Rasch / 1PL, d >= 1: multidimensional 2PL-style low rank)
Item parameters (b, a) are fitted once per source set; for a target only (c_t, theta_t) is fitted, on the
target's answers to the n selected items (ridge-regularised Newton, batched over targets).
"""
import numpy as np, torch

torch.set_num_threads(1)


def logit(p):
    return np.log(p / (1 - p))


def sigmoid(x):
    return 0.5 * (1.0 + np.tanh(0.5 * x))


class LowRank:
    def __init__(self, d=2, lam=0.05, steps=300, lr=0.05, seed=0):
        self.d, self.lam, self.steps, self.lr, self.seed = d, lam, steps, lr, seed

    def fit(self, S):
        """S: [M, N] 0/1 source matrix."""
        g = torch.Generator().manual_seed(self.seed)
        M, N = S.shape
        Y = torch.as_tensor(S, dtype=torch.float32)
        p = Y.mean(0).clamp(0.02, 0.98)
        b = torch.log(p / (1 - p)).clone().requires_grad_()
        pm = Y.mean(1).clamp(0.02, 0.98)
        c = (torch.log(pm / (1 - pm)) - torch.log(p / (1 - p)).mean()).clone().requires_grad_()
        params = [b, c]
        if self.d > 0:
            th = (0.1 * torch.randn(M, self.d, generator=g)).requires_grad_()
            A = (0.1 * torch.randn(N, self.d, generator=g)).requires_grad_()
            params += [th, A]
        opt = torch.optim.Adam(params, lr=self.lr)
        for _ in range(self.steps):
            opt.zero_grad()
            z = c[:, None] + b[None, :]
            if self.d > 0:
                z = z + th @ A.T
            loss = torch.nn.functional.binary_cross_entropy_with_logits(z, Y)
            if self.d > 0:
                loss = loss + self.lam * ((th ** 2).sum(1).mean() + (A ** 2).sum(1).mean()) / self.d * 0.1
            loss.backward()
            opt.step()
        self.b = b.detach().numpy().astype(np.float64)
        self.c_src = c.detach().numpy().astype(np.float64)
        if self.d > 0:
            self.A = A.detach().numpy().astype(np.float64)
            self.th_src = th.detach().numpy().astype(np.float64)
        else:
            self.A = np.zeros((N, 0))
            self.th_src = np.zeros((M, 0))
        return self

    def src_prob(self):
        return sigmoid(self.c_src[:, None] + self.b[None, :] + self.th_src @ self.A.T)

    def fit_targets(self, items, Yt, ridge=0.5, iters=12):
        """Fit (c, theta) per target on its answers Yt [T, n] to `items` (index array). Returns W [T, d+1]."""
        T, n = Yt.shape
        X = np.concatenate([np.ones((n, 1)), self.A[items]], 1)  # [n, d+1]
        off = self.b[items]
        R = np.eye(X.shape[1]) * ridge
        R[0, 0] = 1e-3
        XX = (X[:, :, None] * X[:, None, :]).reshape(n, -1)
        W = np.zeros((T, X.shape[1]))
        W[:, 0] = logit(np.clip(Yt.mean(1), 0.05, 0.95)) - off.mean()
        for _ in range(iters):
            P = sigmoid(W @ X.T + off[None, :])  # [T, n]
            G = (Yt - P) @ X - W @ R
            V = P * (1 - P)
            H = (V @ XX).reshape(T, X.shape[1], X.shape[1]) + R
            W = W + np.linalg.solve(H, G[:, :, None])[:, :, 0]
        return W

    def predict_all(self, W):
        """F [T, N] item probabilities for fitted targets."""
        z = torch.as_tensor(W[:, :1], dtype=torch.float32) + torch.as_tensor(self.b, dtype=torch.float32)[None, :]
        if self.d > 0:
            z = z + torch.as_tensor(W[:, 1:], dtype=torch.float32) @ torch.as_tensor(self.A, dtype=torch.float32).T
        return torch.sigmoid(z).numpy()

    def item_info(self):
        """Fisher information of each item summed over source models (selection by IRT information)."""
        P = self.src_prob()
        v = (P * (1 - P)).sum(0)
        return v * (1 + (self.A ** 2).sum(1))

    def resid_sd(self, S):
        P = self.src_prob()
        return np.sqrt(((S - P) ** 2).mean(0))
