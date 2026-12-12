#!/usr/bin/env python3
"""Pure SLDBench scaling-law discovery benchmark."""

import argparse
import json
import os
import random
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares


DATA_DIR = Path(os.environ.get("SCALING_LAW_DATA_DIR", "/data/scaling_law"))
EPS = 1e-8


@dataclass
class BenchmarkData:
    name: str
    X_num_train: np.ndarray
    X_cat_train: np.ndarray
    y_train: np.ndarray
    X_num_test: np.ndarray
    X_cat_test: np.ndarray
    y_test: np.ndarray
    numeric_names: list[str]
    categorical_names: list[str]
    target_name: str


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def pick(mapping: dict, keys: list[str], default=None):
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return default


def safe_float(value, default=np.nan) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _build_sld_vocab() -> BenchmarkData:
    train_rows = load_jsonl(DATA_DIR / "sldbench__vocab_scaling_law__train.jsonl")
    test_rows = load_jsonl(DATA_DIR / "sldbench__vocab_scaling_law__test.jsonl")

    def convert(rows: list[dict]):
        X_num, X_cat, y = [], [], []
        for row in rows:
            X_num.append([
                safe_float(pick(row, ["non_vocab_parameters", "N"])),
                safe_float(pick(row, ["vocab_size", "V"])),
                safe_float(pick(row, ["num_characters", "D"])),
            ])
            X_cat.append([str(pick(row, ["group"], "all_data"))])
            y.append(safe_float(pick(row, ["unigram_normalized_loss", "loss"])))
        return np.asarray(X_num, dtype=float), np.asarray(X_cat, dtype=object), np.asarray(y, dtype=float)

    X_num_train, X_cat_train, y_train = convert(train_rows)
    X_num_test, X_cat_test, y_test = convert(test_rows)
    return BenchmarkData(
        name="sld-vocab",
        X_num_train=X_num_train,
        X_cat_train=X_cat_train,
        y_train=y_train,
        X_num_test=X_num_test,
        X_cat_test=X_cat_test,
        y_test=y_test,
        numeric_names=["non_vocab_parameters", "vocab_size", "num_characters"],
        categorical_names=["group"],
        target_name="unigram_normalized_loss",
    )


def _build_sld_lrbsz() -> BenchmarkData:
    train_rows = load_jsonl(DATA_DIR / "sldbench__lr_bsz_scaling_law__train.jsonl")
    test_rows = load_jsonl(DATA_DIR / "sldbench__lr_bsz_scaling_law__test.jsonl")

    def convert(rows: list[dict]):
        X_num, X_cat, y = [], [], []
        for row in rows:
            X_num.append([
                safe_float(pick(row, ["lr"])),
                safe_float(pick(row, ["bsz"])),
                safe_float(pick(row, ["data_size", "D"])),
                safe_float(pick(row, ["non_embedding_param_size", "N"])),
            ])
            X_cat.append([str(pick(row, ["group"], "all_data"))])
            y.append(safe_float(pick(row, ["lm_loss", "loss"])))
        return np.asarray(X_num, dtype=float), np.asarray(X_cat, dtype=object), np.asarray(y, dtype=float)

    X_num_train, X_cat_train, y_train = convert(train_rows)
    X_num_test, X_cat_test, y_test = convert(test_rows)
    return BenchmarkData(
        name="sld-lrbsz",
        X_num_train=X_num_train,
        X_cat_train=X_cat_train,
        y_train=y_train,
        X_num_test=X_num_test,
        X_cat_test=X_cat_test,
        y_test=y_test,
        numeric_names=["lr", "bsz", "data_size", "non_embedding_param_size"],
        categorical_names=["group"],
        target_name="lm_loss",
    )


def _build_sld_dataconstrained() -> BenchmarkData:
    train_rows = load_jsonl(DATA_DIR / "sldbench__data_constrained_scaling_law__train.jsonl")
    test_rows = load_jsonl(DATA_DIR / "sldbench__data_constrained_scaling_law__test.jsonl")

    def convert(rows: list[dict]):
        X_num, X_cat, y = [], [], []
        for row in rows:
            X_num.append([
                safe_float(pick(row, ["unique_tokens", "U"])),
                safe_float(pick(row, ["params", "N"])),
                safe_float(pick(row, ["tokens", "D"])),
            ])
            X_cat.append([str(pick(row, ["group"], "all_data"))])
            y.append(safe_float(pick(row, ["loss"])))
        return np.asarray(X_num, dtype=float), np.asarray(X_cat, dtype=object), np.asarray(y, dtype=float)

    X_num_train, X_cat_train, y_train = convert(train_rows)
    X_num_test, X_cat_test, y_test = convert(test_rows)
    return BenchmarkData(
        name="sld-dataconstrained",
        X_num_train=X_num_train,
        X_cat_train=X_cat_train,
        y_train=y_train,
        X_num_test=X_num_test,
        X_cat_test=X_cat_test,
        y_test=y_test,
        numeric_names=["unique_tokens", "params", "tokens"],
        categorical_names=["group"],
        target_name="loss",
    )


def load_benchmark(name: str) -> BenchmarkData:
    if name == "sld-vocab":
        return _build_sld_vocab()
    if name == "sld-lrbsz":
        return _build_sld_lrbsz()
    if name == "sld-dataconstrained":
        return _build_sld_dataconstrained()
    raise ValueError(f"Unknown benchmark: {name}")


def group_labels(X_cat: np.ndarray) -> np.ndarray:
    X_cat = np.asarray(X_cat, dtype=object)
    if X_cat.ndim == 1:
        X_cat = X_cat[:, None]
    if X_cat.size == 0 or X_cat.shape[1] == 0:
        return np.asarray(["__all__"] * len(X_cat), dtype=object)
    return np.asarray(
        [str(v) if v is not None else "__MISSING__" for v in X_cat[:, 0]],
        dtype=object,
    )


# ============================================================
# Scaling Law Model (EDITABLE)
# ============================================================

# One compact symbolic law per benchmark family (shared by all groups, with
# group-specific coefficients fitted by nonlinear least squares):
#   vocab : L = P4(ln N, ln D) + K(N,D) * (ln V - ln V*(N,D))^2
#           polynomial "learning-curve" base + a bowl in vocabulary size whose
#           optimum V* and curvature move with model size and data.
#   lrbsz : L = quad(ln N, ln D) + K1*g(x-x*;s1) + K2*g(w-w*;s2) + 2*rho*dx*dw
#           (x=ln lr, w=ln bsz, g = LINEX asymmetric bowl); optimum (x*, w*)
#           and curvatures are log-linear in N and D.
#   dataconstrained : L = E + A N^-a + B D^-b
#           + C (N/U)^g exp(-Rc(N)/R),  R = D/U - 1,  Rc = r0 (N/1e8)^-k
#           (Chinchilla core + overfitting penalty that switches on after
#           Rc(N) epochs of repeated data and grows with N/U).


def _cl(x, lo=1.0):
    return np.clip(np.asarray(x, dtype=float), lo, None)


def _linex(z, s):
    s = np.where(np.abs(s) < 1e-3, 1e-3, s)
    t = np.clip(s * z, -30.0, 30.0)
    return (np.exp(t) - 1.0 - t) / (s * s)


def _poly_basis(n, d, k):
    cols = []
    for i in range(k + 1):
        for j in range(k + 1 - i):
            cols.append(n ** i * d ** j)
    return np.stack(cols, axis=1)


def _nls(res_fn, inits, n_jitter=0, jitter=0.1, seed=0):
    """Deterministic multi-start least squares; returns best parameter vector."""
    rng = np.random.default_rng(seed)
    best_x, best_cost = None, float("inf")
    for u0 in inits:
        u0 = np.asarray(u0, dtype=float)
        for k in range(n_jitter + 1):
            u = u0 if k == 0 else u0 + rng.normal(scale=jitter, size=u0.shape)
            try:
                r = least_squares(res_fn, u, method="trf", max_nfev=1500)
            except Exception:
                continue
            if np.isfinite(r.cost) and r.cost < best_cost:
                best_x, best_cost = r.x, r.cost
    if best_x is None:
        best_x = np.asarray(inits[0], dtype=float)
    return best_x


# -------- sld-vocab --------------------------------------------------

_VOCAB_K = 4


def _vocab_feats(X):
    return (np.log(_cl(X[:, 0]) / 1e8), np.log(_cl(X[:, 1]) / 1e4),
            np.log(_cl(X[:, 2]) / 1e10))


def _vocab_bowl(th, n, v, d):
    z = v - th[1] - th[2] * n - th[3] * d
    return np.exp(th[0] + th[4] * n + th[5] * d) * z * z


def _vocab_predict(X, params):
    th, coef = params
    n, v, d = _vocab_feats(X)
    return _poly_basis(n, d, _VOCAB_K) @ coef + _vocab_bowl(th, n, v, d)


def _vocab_fit(X, y):
    n, v, d = _vocab_feats(X)
    B = _poly_basis(n, d, _VOCAB_K)

    def solve(th):
        q = _vocab_bowl(th, n, v, d)
        coef = np.linalg.lstsq(B, y - q, rcond=None)[0]
        return coef, q

    def res(th):
        coef, q = solve(th)
        return B @ coef + q - y

    inits = [[-3.9, -0.63, 0.04, 1.03, 0.2, -0.25],
             [-3.55, -0.41, -0.36, 1.24, 0.0, 0.0],
             [-3.5, 0.0, -0.3, 0.5, 0.0, 0.0]]
    th = _nls(res, inits)
    coef, _ = solve(th)
    return (th, coef)


# -------- sld-lrbsz --------------------------------------------------

def _lrbsz_feats(X):
    return (np.log(_cl(X[:, 0], 1e-9) / 1e-3), np.log(_cl(X[:, 1]) / 256.0),
            np.log(_cl(X[:, 2]) / 1e10), np.log(_cl(X[:, 3]) / 3e8))


def _lrbsz_predict(X, u):
    x, w, d, n = _lrbsz_feats(X)
    base = (u[0] + u[1] * n + u[2] * d + u[3] * n * n + u[4] * d * d
            + u[5] * n * d)
    xs = u[9] + u[10] * n + u[11] * d
    ws = u[12] + u[13] * n + u[14] * d
    dx, dw = x - xs, w - ws
    k1 = np.exp(u[6] + u[17] * n + u[18] * d)
    k2 = np.exp(u[7] + u[19] * n + u[20] * d)
    rho = np.tanh(u[8]) * np.sqrt(k1 * k2)
    return (base + k1 * _linex(dx, u[15]) + k2 * _linex(dw, u[16])
            + 2.0 * rho * dx * dw)


_LRBSZ_INIT = [2.4513, -0.1233, -0.1197, 0.0116, 0.0178, -0.0186, -3.0973,
               -3.0355, -0.1839, 0.4714, -0.5615, 0.3021, -0.3618, -0.0961,
               0.6172, 0.8533, 0.2523, -0.2997, -0.0495, -0.1425, -0.1299]


def _lrbsz_fit(X, y):
    def res(u):
        with np.errstate(all="ignore"):
            r = _lrbsz_predict(X, u) - y
        return np.nan_to_num(r, nan=1e3, posinf=1e3, neginf=-1e3)

    init = np.array(_LRBSZ_INIT, dtype=float)
    generic = init.copy()
    generic[1:6] = [-0.05, -0.1, 0.0, 0.0, 0.0]
    generic[0] = float(np.median(y))
    generic[6:] = [-3.2, -3.2, -0.2, 0.5, -0.5, 0.3, -0.3, 0.0, 0.7, 0.8, 0.3,
                   0.0, 0.0, 0.0, 0.0]
    return _nls(res, [init, generic])


# -------- sld-dataconstrained ----------------------------------------

def _dc_predict(X, p):
    U, N, D = _cl(X[:, 0]), _cl(X[:, 1]), _cl(X[:, 2])
    E, A, al, B, be, C, g, rho0, kap = p
    R = np.maximum(D / U - 1.0, 1e-9)            # repeated epochs
    Rc = rho0 * (N / 1e8) ** (-kap)              # onset of overfitting
    gate = np.exp(-np.minimum(Rc / R, 700.0))
    return E + A * N ** -al + B * D ** -be + C * (N / U) ** g * gate


_DC_INITS = [
    [2.182, 2539.7, 0.44, 6554.0, 0.407, 0.768, 0.855, 118.8, 0.436],
    [1.8, 521.0, 0.35, 1.4e5, 0.35, 0.1, 0.5, 50.0, 0.4],
    [2.2, 2000.0, 0.44, 6000.0, 0.40, 0.7, 0.85, 100.0, 0.4],
    [1.5, 100.0, 0.30, 300.0, 0.30, 0.05, 0.5, 30.0, 0.2],
]


def _dc_fit(X, y):
    # rows with very high loss (tiny-data regime, far from the extrapolation
    # region) are down-weighted rather than dropped.
    w = np.where(y < 4.6, 1.0, 0.3)

    def res(u):
        with np.errstate(all="ignore"):
            pr = _dc_predict(X, np.exp(u))
            r = (np.log(np.clip(pr, 1e-3, None)) - np.log(_cl(y, 1e-3))) * w
        return np.nan_to_num(r, nan=1e3, posinf=1e3, neginf=-1e3)

    inits = [np.log(np.array(i, dtype=float)) for i in _DC_INITS]
    return np.exp(_nls(res, inits, n_jitter=2, jitter=0.3))


_FITTERS = {"sld-vocab": (_vocab_fit, _vocab_predict),
            "sld-lrbsz": (_lrbsz_fit, _lrbsz_predict),
            "sld-dataconstrained": (_dc_fit, _dc_predict)}


class ScalingLawModel:
    """Benchmark-specific symbolic scaling laws, coefficients fit per group."""

    def __init__(self, benchmark_name: str, numeric_names=None, categorical_names=None):
        self.benchmark_name = benchmark_name
        self.numeric_names = list(numeric_names or [])
        self.categorical_names = list(categorical_names or [])
        self.group_params_ = {}
        self.default_group_ = None

    def fit(self, X_num, X_cat, y):
        fit_fn, _ = _FITTERS[self.benchmark_name]
        X_num = np.asarray(X_num, dtype=float)
        y = np.asarray(y, dtype=float)
        labels = group_labels(X_cat)
        best_n = -1
        for group in sorted(set(labels.tolist())):
            mask = labels == group
            self.group_params_[group] = fit_fn(X_num[mask], y[mask])
            if mask.sum() > best_n:
                best_n, self.default_group_ = int(mask.sum()), group
        return self

    def predict(self, X_num, X_cat):
        _, pred_fn = _FITTERS[self.benchmark_name]
        X_num = np.asarray(X_num, dtype=float)
        labels = group_labels(X_cat)
        preds = np.zeros(len(labels), dtype=float)
        for group in sorted(set(labels.tolist())):
            mask = labels == group
            params = self.group_params_.get(group,
                                            self.group_params_[self.default_group_])
            preds[mask] = pred_fn(X_num[mask], params)
        return preds


# ============================================================
# Evaluation
# ============================================================

def r2_score(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    denom = np.sum((y_true - y_true.mean()) ** 2)
    if denom < EPS:
        return 0.0
    return float(1.0 - np.sum((y_true - y_pred) ** 2) / denom)


def mean_absolute_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(np.asarray(y_true, dtype=float) - np.asarray(y_pred, dtype=float))))


def mean_squared_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    diff = np.asarray(y_true, dtype=float) - np.asarray(y_pred, dtype=float)
    return float(np.mean(diff ** 2))


def run_benchmark(benchmark: str, seed: int, output_dir: str) -> None:
    set_seed(seed)
    data = load_benchmark(benchmark)
    model = ScalingLawModel(data.name, data.numeric_names, data.categorical_names)
    model.fit(data.X_num_train, data.X_cat_train, data.y_train)

    train_pred = model.predict(data.X_num_train, data.X_cat_train)
    test_pred = model.predict(data.X_num_test, data.X_cat_test)

    train_r2 = r2_score(data.y_train, train_pred)
    train_mae = mean_absolute_error(data.y_train, train_pred)

    n_test = len(data.X_num_test)
    test_pred = np.asarray(test_pred, dtype=float).reshape(-1)
    if test_pred.shape[0] != n_test:
        print(
            f"ERROR: predict() returned {test_pred.shape[0]} predictions "
            f"for {n_test} test rows.",
            flush=True,
        )
        raise SystemExit(1)

    n_features = int(getattr(model, "num_features_", data.X_num_train.shape[1]))
    print(
        "TRAIN_METRICS "
        f"n_train={len(data.y_train)} n_test={n_test} "
        f"n_features={n_features} train_r2={train_r2:.6f} train_mae={train_mae:.6f}",
        flush=True,
    )
    # The held-out test targets never enter this process (the baked test
    # JSONLs carry features only): report the predictions and let the
    # harness score them externally.
    print(
        "SLD_PRED "
        f"benchmark={benchmark} "
        f"y_pred={json.dumps([float(v) for v in test_pred])}",
        flush=True,
    )

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    with (output_path / f"{benchmark}_predictions.json").open("w") as f:
        json.dump(
            {
                "benchmark": benchmark,
                "target": data.target_name,
                "y_pred": [float(v) for v in test_pred],
            },
            f,
            indent=2,
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", default="./output")
    args = parser.parse_args()
    run_benchmark(args.benchmark, args.seed, args.output_dir)


if __name__ == "__main__":
    main()
