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

# One shared symbolic law per benchmark; coefficients are refit per group.
#
# sld-vocab  (n = N_nonvocab/1e8, v = V/1e4, d = chars/1e9, lv = ln v)
#   L = E + A n^-a + B (d n^g + d0)^-b
#         + lv (c1 + c2 lv + c3 ln d + c4 ln n)          # vocab valley, bends with scale
#         + (c5 lv + c6 lv^2) (d n^g + d0)^-b             # vocab effect fades with training
# sld-lrbsz  (x = ln(lr/2e-3), w = ln(bsz/128), d = D/1e10, n = N/1e8)
#   L = E + A n^-a + B d^-b + C ln n ln d                # Chinchilla floor + coupling
#         + kx LINEX(x - x*) + kw LINEX(w - w*) + 2 rho sqrt(kx kw) (x-x*)(w-w*)
#   with x*, w* linear in (ln n, ln d), kx, kw log-linear in (ln n, ln d).
# sld-dataconstrained (U, N, D scaled)
#   Muennighoff et al. repeated-data law with both effective data D' and
#   effective parameters N' (U_N = soft-min(N, c U)), robustly fit.


def _lin_resid(fun, X, y):
    def resid(u):
        try:
            r = fun(X, u) - y
        except Exception:
            return np.full_like(y, 1e3)
        return np.nan_to_num(r, nan=1e3, posinf=1e3, neginf=-1e3)
    return resid


def _multistart(fun, X, y, base, n_noise, noise, loss="linear", f_scale=1.0,
                seed=0, max_nfev=600):
    base = np.asarray(base, dtype=float)
    rng = np.random.default_rng(seed)
    inits = [base] + [base + rng.normal(0.0, noise, base.shape) for _ in range(n_noise)]
    resid = _lin_resid(fun, X, y)
    best_u, best_c = base, float("inf")
    for u0 in inits:
        try:
            res = least_squares(resid, u0, method="trf", loss=loss,
                                f_scale=f_scale, x_scale="jac", max_nfev=max_nfev)
            u = res.x
        except Exception:
            continue
        c = float(np.mean(resid(u) ** 2))
        if np.isfinite(c) and c < best_c:
            best_c, best_u = c, u
    return best_u


# -------- sld-vocab --------

def _vocab_law(X, u):
    X = np.asarray(X, dtype=float)
    n = np.clip(X[:, 0], 1.0, None) / 1e8
    v = np.clip(X[:, 1], 1.0, None) / 1e4
    d = np.clip(X[:, 2], 1.0, None) / 1e9
    lv = np.log(v)
    dd = d * n ** u[9] + np.exp(u[10])
    decay = dd ** -np.exp(u[8])
    return (u[4] + np.exp(u[5]) * n ** -np.exp(u[6]) + np.exp(u[7]) * decay
            + lv * (u[0] + u[1] * lv + u[2] * np.log(d) + u[3] * np.log(n))
            + (u[11] * lv + u[12] * lv ** 2) * decay)


_VOCAB_INIT = [0.07, 0.05, -0.04, 0.01, -5.84, 0.11, -1.43, 1.21, 0.05, -0.31,
               -0.3, 0.35, -0.12]


def _fit_vocab(X, y):
    return _multistart(_vocab_law, X, y, _VOCAB_INIT, n_noise=4, noise=0.3,
                       max_nfev=1500)


# -------- sld-lrbsz --------

def _linex(z, s):
    s = np.where(np.abs(s) < 1e-3, 1e-3, s)
    return (np.exp(np.clip(s * z, -20.0, 20.0)) - s * z - 1.0) / s ** 2


def _lrbsz_law(X, u):
    X = np.asarray(X, dtype=float)
    lr = np.clip(X[:, 0], 1e-12, None)
    b = np.clip(X[:, 1], 1e-12, None)
    d = np.clip(X[:, 2], 1.0, None) / 1e10
    n = np.clip(X[:, 3], 1.0, None) / 1e8
    x, w = np.log(lr / 2e-3), np.log(b / 128.0)
    ld, ln = np.log(d), np.log(n)
    base = (u[0] + np.exp(u[1]) * n ** -np.exp(u[2]) + np.exp(u[3]) * d ** -np.exp(u[4])
            + u[5] * ln * ld)
    xs = u[6] + u[7] * ln + u[8] * ld
    ws = u[9] + u[10] * ln + u[11] * ld
    kx = np.exp(u[12] + u[13] * ln + u[14] * ld)
    kw = np.exp(u[15] + u[16] * ln + u[17] * ld)
    rho = np.tanh(u[18])
    zx, zw = x - xs, w - ws
    return (base + kx * _linex(zx, u[19]) + kw * _linex(zw, u[20])
            + 2.0 * rho * np.sqrt(kx * kw) * zx * zw)


_LRBSZ_INIT = [-0.609, 1.04, -3.079, -0.993, -1.141, 0.0,
               0.566, -0.741, 0.4, 0.597, -0.224, 0.674,
               -2.715, -0.19, -0.369, -2.837, 0.016, -0.202,
               -0.071, 0.81, 0.296]


def _fit_lrbsz(X, y):
    return _multistart(_lrbsz_law, X, y, _LRBSZ_INIT, n_noise=2, noise=0.15,
                       max_nfev=400)


# -------- sld-dataconstrained --------

def _dc_law(X, u):
    X = np.asarray(X, dtype=float)
    uu = np.clip(X[:, 0], 1.0, None) / 1e9
    n = np.clip(X[:, 1], 1.0, None) / 1e8
    d = np.clip(X[:, 2], 1.0, None) / 1e9
    r_d, r_n = np.exp(u[5]), np.exp(u[6])
    cap = uu * np.exp(u[7]) * 10.0
    un = (n ** -4.0 + cap ** -4.0) ** -0.25
    rd = np.clip(d / uu - 1.0, 0.0, None)
    rn = np.clip(n / un - 1.0, 0.0, None)
    d_eff = uu + uu * r_d * (1.0 - np.exp(-rd / r_d))
    n_eff = un + un * r_n * (1.0 - np.exp(-rn / r_n))
    return (np.exp(u[0]) + np.exp(u[1]) * n_eff ** -np.exp(u[2])
            + np.exp(u[3]) * d_eff ** -np.exp(u[4]))


def _fit_dc(X, y):
    base = np.array([0.84, -0.39, -0.91, 0.27, -0.74, 3.55, -3.85, 0.21])
    return _multistart(_dc_law, X, y, base, n_noise=30, noise=0.6,
                       loss="soft_l1", f_scale=0.05, max_nfev=2000)


_LAWS = {
    "sld-vocab": (_vocab_law, _fit_vocab),
    "sld-lrbsz": (_lrbsz_law, _fit_lrbsz),
    "sld-dataconstrained": (_dc_law, _fit_dc),
}


class ScalingLawModel:
    """Benchmark-specific symbolic laws (see header comment), fit per group."""

    def __init__(self, benchmark_name: str, numeric_names=None, categorical_names=None):
        self.benchmark_name = benchmark_name
        self.numeric_names = list(numeric_names or [])
        self.categorical_names = list(categorical_names or [])
        self.group_params_ = {}
        self.default_params_ = None
        self.mean_ = 0.0

    def fit(self, X_num, X_cat, y):
        X_num = np.asarray(X_num, dtype=float)
        y = np.asarray(y, dtype=float)
        self.mean_ = float(np.mean(y))
        if self.benchmark_name not in _LAWS:
            return self
        _, fit_fn = _LAWS[self.benchmark_name]
        labels = group_labels(X_cat)
        self.default_params_ = fit_fn(X_num, y)
        for g in sorted(set(labels.tolist())):
            mask = labels == g
            if mask.sum() >= 40 or len(set(labels.tolist())) == 1:
                self.group_params_[g] = (self.default_params_ if mask.all()
                                         else fit_fn(X_num[mask], y[mask]))
        return self

    def predict(self, X_num, X_cat):
        X_num = np.asarray(X_num, dtype=float)
        if self.benchmark_name not in _LAWS:
            return np.full(len(X_num), self.mean_)
        law, _ = _LAWS[self.benchmark_name]
        labels = group_labels(X_cat)
        preds = np.full(len(X_num), self.mean_, dtype=float)
        for g in sorted(set(labels.tolist())):
            mask = labels == g
            params = self.group_params_.get(g, self.default_params_)
            with np.errstate(all="ignore"):
                p = np.asarray(law(X_num[mask], params), dtype=float)
            preds[mask] = np.where(np.isfinite(p), p, self.mean_)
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
