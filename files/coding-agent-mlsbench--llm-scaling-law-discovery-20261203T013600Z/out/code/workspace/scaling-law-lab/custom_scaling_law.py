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

def _softplus(z, k=3.0):
    return np.log1p(np.exp(np.clip(z * k, -50.0, 50.0))) / k


# -------- sld-vocab --------
# y = E + A*N^-a + B*D^-b + c*(lnV - lnV*(N, D))^2
# with lnV* = o + s*lnN + t*lnD: the loss is a power law in N and D plus a
# parabola in log-vocab whose optimum drifts with model and data size.

def _vocab_law(p, X):
    n, v, d = X[:, 0], X[:, 1], X[:, 2]
    ln, lv, ld = np.log(n / 1e8), np.log(v / 1e4), np.log(d / 1e10)
    base = (p[0] + np.exp(p[1] - np.exp(p[2]) * ln)
            + np.exp(p[3] - np.exp(p[4]) * ld))
    opt = p[5] + p[6] * ln + p[9] * ld
    return base + np.exp(p[7]) * (lv - opt) ** 2


def _vocab_inits(y):
    return [np.array([-5.0, 0.0, np.log(.3), 0.0, np.log(.3), o, s,
                      np.log(q), 0.0, 0.0])
            for o in (0.0, 2.0) for s in (0.0, 0.3) for q in (.01, .1)]


# -------- sld-lrbsz --------
# y = E + A*N^-a + B*D^-b + k_nd*lnN*lnD + S(N,D) * Q(z_lr, z_bsz)
# Q is a (possibly correlated) bowl in log-lr / log-bsz whose centre is linear
# in lnN, lnD, whose curvature scales as a power of N and D, and which is
# stiffer on one side of the optimum learning rate than on the other.

def _lrbsz_law(p, X):
    lr, bs, d, n = X[:, 0], X[:, 1], X[:, 2], X[:, 3]
    ll, lb, ld, ln = (np.log(lr / 1e-3), np.log(bs / 256.0),
                      np.log(d / 1e10), np.log(n / 3e8))
    z1 = ll - (p[5] + p[6] * ln + p[7] * ld)
    z2 = lb - (p[8] + p[9] * ln + p[10] * ld)
    s = np.exp(p[14] * ln + p[15] * ld)
    a = np.exp(p[11]) * z1 + p[13] * z2
    c = np.exp(p[12]) * z2
    pen = s * (a ** 2 + c ** 2 + 0.05 * p[17] * a ** 2 * np.tanh(3.0 * z1))
    base = (p[0] + np.exp(p[1] - np.exp(p[2]) * ln)
            + np.exp(p[3] - np.exp(p[4]) * ld) + 0.01 * p[16] * ln * ld)
    return base + pen


def _lrbsz_inits(y):
    out = []
    for o in (0.0, -1.0):
        for s in (0.0, 0.5):
            for e in (1.5, 2.0):
                p = np.zeros(18)
                p[:5] = [e, 0.0, np.log(.3), 0.0, np.log(.3)]
                p[5], p[6], p[8] = o, -.3, s
                p[11], p[12] = np.log(.2), np.log(.1)
                out.append(p)
    return out


# -------- sld-dataconstrained --------
# y = E + A*N^-a + B*Deff^-b + overfit, with Deff = U*(1 + RD*(1-exp(-(D/U-1)/RD)))
# (Muennighoff-style saturation under repetition) plus a smooth overfitting
# penalty that switches on once the epoch count passes a threshold.

def _dc_law(p, X):
    u, n, d = X[:, 0], X[:, 1], X[:, 2]
    rep = np.maximum(d / u - 1.0, 0.0)
    rd = np.exp(p[5])
    deff = u + u * rd * (1.0 - np.exp(-rep / rd))
    out = p[0] + np.exp(p[3]) / n ** np.exp(p[1]) + np.exp(p[4]) / deff ** np.exp(p[2])
    ov = (n / u) ** np.clip(p[9], -3, 3) * _softplus(np.log(d / u) - p[11]) ** np.clip(p[10], 0.5, 4)
    return out + np.exp(p[8]) * 1e-2 * ov


def _dc_inits(y):
    out = []
    for e in (1.0, 1.8):
        for A in (1e3, 1e4):
            for B in (1e3, 1e4):
                for rd in (15.0, 50.0):
                    for pp, q, t in ((0.5, 1.0, 3.0), (1.0, 2.0, 2.0)):
                        u = np.zeros(12)
                        u[:5] = [e, np.log(.35), np.log(.35), np.log(A), np.log(B)]
                        u[5] = np.log(rd)
                        u[8], u[9], u[10], u[11] = np.log(.3), pp, q, t
                        out.append(u)
    return out[::2]


_LAWS = {
    "sld-vocab": (_vocab_law, _vocab_inits, False),
    "sld-lrbsz": (_lrbsz_law, _lrbsz_inits, False),
    "sld-dataconstrained": (_dc_law, _dc_inits, True),
}


def _fit_law(name, X, y):
    law, make_inits, log_obj = _LAWS[name]

    def resid(p):
        pred = law(p, X)
        if log_obj:
            r = np.log(np.clip(pred, 1e-3, None)) - np.log(y)
        else:
            r = pred - y
        return np.nan_to_num(r, nan=1e3, posinf=1e3, neginf=-1e3)

    best_cost, best_p = float("inf"), None
    for p0 in make_inits(y):
        try:
            res = least_squares(resid, p0, method="trf", max_nfev=2500)
        except Exception:
            continue
        if np.isfinite(res.cost) and res.cost < best_cost:
            best_cost, best_p = res.cost, res.x
    if best_p is None:
        best_p = make_inits(y)[0]
    return best_p


class ScalingLawModel:
    """One symbolic law per benchmark, coefficients fitted per group.

    - vocab: power laws in N, D + parabola in log V with optimum drifting in N, D
    - lrbsz: power laws in N, D + coupled (log lr, log bsz) bowl with
      N/D-dependent centre and curvature
    - dataconstrained: Chinchilla form on saturating effective tokens plus a
      smooth over-repetition penalty
    """

    def __init__(self, benchmark_name: str, numeric_names=None, categorical_names=None):
        self.benchmark_name = benchmark_name
        self.numeric_names = list(numeric_names or [])
        self.categorical_names = list(categorical_names or [])
        self.group_params_ = {}
        self.default_params_ = None

    def fit(self, X_num, X_cat, y):
        X_num = np.asarray(X_num, dtype=float)
        y = np.asarray(y, dtype=float)
        labels = group_labels(X_cat)
        for group in sorted(set(labels.tolist())):
            mask = labels == group
            self.group_params_[group] = _fit_law(self.benchmark_name, X_num[mask], y[mask])
        # Unseen groups fall back to a pooled fit.
        if len(self.group_params_) == 1:
            self.default_params_ = next(iter(self.group_params_.values()))
        else:
            self.default_params_ = _fit_law(self.benchmark_name, X_num, y)
        return self

    def predict(self, X_num, X_cat):
        X_num = np.asarray(X_num, dtype=float)
        labels = group_labels(X_cat)
        law = _LAWS[self.benchmark_name][0]
        preds = np.zeros(len(labels), dtype=float)
        for group in sorted(set(labels.tolist())):
            mask = labels == group
            params = self.group_params_.get(group, self.default_params_)
            preds[mask] = law(params, X_num[mask])
        # Not clipped: the vocab target can be negative.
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
