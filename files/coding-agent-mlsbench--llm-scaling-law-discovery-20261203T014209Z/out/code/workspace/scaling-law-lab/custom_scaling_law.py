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
#
# One shared symbolic law per benchmark; coefficients are fit per group.
#
#   vocab  : L = c0 + c1 N^-a + c2 D^-b + Q(lnN, lnD)
#                + (c3 + c4 lnN + c5 lnD) u + (c6 + c7 lnN + c8 lnD) u^2,
#            u = ln(V/V0), Q a quartic polynomial in (lnN, lnD) (ridge):
#            Chinchilla base with a smooth training-curve correction plus a
#            vocab "U-shape" whose depth and location move with N and D.
#   lrbsz  : L = c0 + c1 N^-a + c2 D^-b + P(x, z, lnN, lnD),
#            x = ln lr, z = ln bsz; P is a polynomial of total degree <= 4 in
#            (x, z, lnN, lnD) with degree <= 4 in (x, z) jointly and <= 3 in
#            (lnN, lnD) jointly, i.e. a lr/bsz valley whose location, width
#            and skew drift log-polynomially with scale (ridge-regularised).
#   dataconstrained : Muennighoff-style effective data and parameters
#            L = E + A (N'/1e8)^-a + B (D'/1e10)^-b with
#            D' = U + U Rd (1 - exp(-(D/U-1)/Rd)),
#            N' = UN + UN Rn (1 - exp(-(N/UN-1)/Rn)),
#            UN = softmin(N, kappa 1e9 (U/1e9)^g) with sharpness s.
#   Linear coefficients are solved exactly (variable projection) and the few
#   exponents by nonlinear least squares.

def _varpro(feat, th_inits, y, ridge, bounds=None):
    y = np.asarray(y, dtype=float)

    def solve(th):
        P = feat(th)
        if not np.all(np.isfinite(P)):
            return None, None
        A = P.T @ P + ridge * np.eye(P.shape[1])
        c = np.linalg.lstsq(A, P.T @ y, rcond=None)[0]
        return c, P @ c - y

    def res(th):
        c, r = solve(th)
        return np.full(len(y), 1e3) if r is None else r

    best = None
    for t0 in th_inits:
        try:
            kw = {} if bounds is None else {"bounds": bounds}
            r = least_squares(res, np.asarray(t0, dtype=float), method="trf",
                              max_nfev=300, **kw)
        except Exception:
            continue
        s = float(np.sum(r.fun ** 2))
        if np.isfinite(s) and (best is None or s < best[0]):
            best = (s, r.x)
    th = best[1]
    c, _ = solve(th)
    return th, c


# -------- sld-vocab --------

_VOCAB_MONOS = [(i, j) for i in range(5) for j in range(5) if 0 < i + j <= 4]


def _vocab_feat(th, X):
    N = np.clip(X[:, 0], 1.0, None) / 1e8
    V = np.clip(X[:, 1], 1.0, None) / 1.6e4
    D = np.clip(X[:, 2], 1.0, None) / 1e10
    u, lN, lD = np.log(V), 0.5 * np.log(N), 0.5 * np.log(D)
    cols = [np.ones(len(X)), N ** -th[0], D ** -th[1]]
    cols += [lN ** i * lD ** j for i, j in _VOCAB_MONOS]
    cols += [u, u ** 2, u * lN, u * lD, u ** 2 * lN, u ** 2 * lD]
    return np.stack(cols, axis=1)


def _fit_vocab(X, y):
    inits = [[.3, .3], [.1, .2], [.5, .5], [.2, .4]]
    th, c = _varpro(lambda t: _vocab_feat(t, X), inits, y, 0.1,
                    bounds=([0.0, 0.0], [3.0, 3.0]))
    return {"th": th, "c": c}


def _predict_vocab(X, p):
    return _vocab_feat(p["th"], X) @ p["c"]


# -------- sld-lrbsz --------

def _lrbsz_monos(dxz=4, dnd=3, tot=4):
    out = []
    for e in range(0, dxz + 1):
        for f in range(0, dxz + 1 - e):
            for g in range(0, dnd + 1):
                for h in range(0, dnd + 1 - g):
                    if 0 < e + f + g + h <= tot:
                        out.append((e, f, g, h))
    return out


_LRBSZ_MONOS = _lrbsz_monos()


def _lrbsz_feat(th, X):
    lr = np.clip(X[:, 0], 1e-12, None)
    b = np.clip(X[:, 1], 1e-12, None)
    D = np.clip(X[:, 2], 1.0, None)
    N = np.clip(X[:, 3], 1.0, None)
    V = [np.log(lr / 1e-3), np.log(b / 256.0),
         0.5 * np.log(N / 3e8), 0.5 * np.log(D / 2e10)]
    cols = [np.ones(len(X)), (N / 3e8) ** -th[0], (D / 2e10) ** -th[1]]
    for e in _LRBSZ_MONOS:
        c = np.ones(len(X))
        for v, k in zip(V, e):
            if k:
                c = c * v ** k
        cols.append(c)
    return np.stack(cols, axis=1)


def _fit_lrbsz(X, y):
    inits = [[.3, .3], [.1, .2]]
    th, c = _varpro(lambda t: _lrbsz_feat(t, X), inits, y, 3.0,
                    bounds=([0.0, 0.0], [3.0, 3.0]))
    return {"th": th, "c": c}


def _predict_lrbsz(X, p):
    return _lrbsz_feat(p["th"], X) @ p["c"]


# -------- sld-dataconstrained --------

def _dc_law(th, X):
    U = np.clip(X[:, 0], 1.0, None)
    N = np.clip(X[:, 1], 1.0, None)
    D = np.clip(X[:, 2], 1.0, None)
    E, lA, a, lB, b, lRd, lRn, lk, ls, g = th
    Rd, Rn, s = np.exp(lRd), np.exp(lRn), np.exp(ls)
    Dp = U + U * Rd * (1.0 - np.exp(-np.maximum(D / U - 1.0, 0.0) / Rd))
    Nopt = 1e9 * np.exp(lk) * (U / 1e9) ** g
    UN = np.exp(-np.logaddexp(-s * np.log(Nopt), -s * np.log(N)) / s)
    rn = np.maximum(N / UN - 1.0, 0.0)
    Np = UN + UN * Rn * (1.0 - np.exp(-rn / Rn))
    return E + np.exp(lA) * (Np / 1e8) ** -a + np.exp(lB) * (Dp / 1e10) ** -b


_DC_LO = np.array([0.0, -6.0, 0.02, -6.0, 0.02, -2.0, -2.0, -6.0, -1.5, 0.0])
_DC_HI = np.array([3.5, 8.0, 1.5, 8.0, 1.5, 7.0, 7.0, 3.0, 4.0, 1.5])


def _fit_dc(X, y):
    rng = np.random.default_rng(0)
    base = np.array([1.8, 0.5, 0.35, 0.5, 0.35, np.log(15.0), np.log(5.0),
                     np.log(0.17), np.log(2.0), 1.0])
    sc = np.array([.3, 1, .1, 1, .1, 1, 1, .7, .5, .2])
    inits = [base] + [base + rng.normal(scale=sc) for _ in range(14)]
    best = None
    for t0 in inits:
        t0 = np.clip(t0, _DC_LO + 1e-6, _DC_HI - 1e-6)

        def res(t):
            p = _dc_law(t, X)
            return np.where(np.isfinite(p), p - y, 1e2)

        try:
            r = least_squares(res, t0, bounds=(_DC_LO, _DC_HI), loss="soft_l1",
                              f_scale=0.3, max_nfev=2000)
        except Exception:
            continue
        if np.isfinite(r.cost) and (best is None or r.cost < best[0]):
            best = (r.cost, r.x)
    return {"th": best[1]}


def _predict_dc(X, p):
    return _dc_law(p["th"], X)


_FITTERS = {"sld-vocab": _fit_vocab, "sld-lrbsz": _fit_lrbsz,
            "sld-dataconstrained": _fit_dc}
_PREDICTORS = {"sld-vocab": _predict_vocab, "sld-lrbsz": _predict_lrbsz,
               "sld-dataconstrained": _predict_dc}


class ScalingLawModel:
    """Benchmark-specific symbolic laws with per-group coefficients."""

    def __init__(self, benchmark_name: str, numeric_names=None, categorical_names=None):
        self.benchmark_name = benchmark_name
        self.numeric_names = list(numeric_names or [])
        self.categorical_names = list(categorical_names or [])
        self.group_params_ = {}
        self.default_group_ = None

    def fit(self, X_num, X_cat, y):
        X_num = np.asarray(X_num, dtype=float)
        y = np.asarray(y, dtype=float)
        labels = group_labels(X_cat)
        best_n = -1
        for g in sorted(set(labels.tolist())):
            m = labels == g
            self.group_params_[g] = _FITTERS[self.benchmark_name](X_num[m], y[m])
            if m.sum() > best_n:
                best_n, self.default_group_ = int(m.sum()), g
        return self

    def predict(self, X_num, X_cat):
        X_num = np.asarray(X_num, dtype=float)
        labels = group_labels(X_cat)
        pred = np.zeros(len(labels), dtype=float)
        for g in sorted(set(labels.tolist())):
            m = labels == g
            p = self.group_params_.get(g, self.group_params_[self.default_group_])
            pred[m] = _PREDICTORS[self.benchmark_name](X_num[m], p)
        return pred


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
