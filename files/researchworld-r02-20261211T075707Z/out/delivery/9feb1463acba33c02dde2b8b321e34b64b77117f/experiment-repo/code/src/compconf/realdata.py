"""Real-data cases (DESIGN.md addendum A): loaders, predictors and the split generator."""
import json, os, zlib
import numpy as np
from scipy.special import softmax
from .predictor import FracLogit

CASES = {
    # name: (dataset, predictor, n_train, floor)
    "cifar10h-good": ("cifar10h", "resnet18-fraclogit", 3000, 0.01),
    "cifar10h-weak": ("cifar10h", "resnet18-fraclogit", 300, 0.01),
    "snli-deberta": ("snli", "nli-deberta-v3-small", 0, 0.005),
    "snli-minilm": ("snli", "nli-MiniLM2-L6-H768", 0, 0.005),
    "mnli-deberta": ("mnli_m", "nli-deberta-v3-small", 0, 0.005),
    "mnli-minilm": ("mnli_m", "nli-MiniLM2-L6-H768", 0, 0.005),
}
N_CALS = {"cifar10h": (100, 500, 2000), "snli": (100, 500), "mnli_m": (100, 500)}


class Case:
    """Y (n,K) observed proportions, N (n,), counts, labels (majority class), and a predictor factory."""

    def __init__(self, name, data="/hutian/data", feat="/hutian/feat"):
        self.name = name
        self.dataset, self.pred_name, self.n_train, self.floor = CASES[name]
        if self.dataset == "cifar10h":
            c = np.load(f"{data}/c10h/cifar10h-counts.npy").astype(float)
            self.counts = c
            f = np.load(f"{feat}/cifar_test_resnet18.npz")
            self.X = f["feat"].astype(np.float64)
            self.logits = None
        else:
            f = np.load(f"{feat}/{self.dataset}.{self.pred_name}.npz", allow_pickle=False)
            self.counts = f["counts"].astype(float)
            self.logits = f["logits"]
            self.X = None
        self.N = self.counts.sum(1)
        self.Y = self.counts / self.N[:, None]
        self.K = self.Y.shape[1]
        self.labels = self.counts.argmax(1)
        self.n = len(self.Y)

    def predictor_factory(self, seed):
        """(idx_train) -> function(item indices) -> predicted compositions."""
        if self.logits is not None:
            P = np.maximum(softmax(self.logits, axis=1), 1e-9)
            P = P / P.sum(1, keepdims=True)
            return lambda idx_train: (lambda ix: P[ix])
        X, Y = self.X, self.Y

        def fit(idx_train):
            Xt = X[idx_train]
            mu, sd = Xt.mean(0), Xt.std(0) + 1e-6
            Z = (Xt - mu) / sd
            U, S, Vt = np.linalg.svd(Z, full_matrices=False)
            V = Vt[:64].T
            T = Z @ V / (S[:64] / np.sqrt(len(Z)))  # whitened scores
            ridges = (1e-3, 1e-2, 1e-1, 1.0)
            rng = np.random.default_rng(seed)
            folds = rng.permutation(len(T)) % 5
            best, bl = ridges[-1], np.inf
            for r in ridges:
                ll = 0.0
                for f in range(0, 5, 2):  # 3 of the 5 folds (speed)
                    tr, va = folds != f, folds == f
                    m = FracLogit(r).fit(T[tr], Y[idx_train][tr])
                    ll += -(Y[idx_train][va] * np.log(m.predict(T[va]))).sum(1).mean()
                if ll < bl:
                    best, bl = r, ll
            m = FracLogit(best).fit(T, Y[idx_train])
            return lambda ix: m.predict(((X[ix] - mu) / sd) @ V / (S[:64] / np.sqrt(len(Z))))
        return fit


def split_indices(n, n_train, n_cal, seed):
    perm = np.random.default_rng(seed).permutation(n)
    tr = perm[:n_train]
    sig = perm[n_train:n_train + n_cal]
    cal = perm[n_train + n_cal:n_train + 2 * n_cal]
    te = perm[n_train + 2 * n_cal:]
    return tr, sig, cal, te


def hash_seed(*parts):
    return zlib.crc32("|".join(map(str, parts)).encode()) & 0x7FFFFFFF
