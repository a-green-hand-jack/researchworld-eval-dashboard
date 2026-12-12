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

class ScalingLawModel:
    """One symbolic loss law per family, with coefficients fitted by group.

    Each law is written in log coordinates relative to fixed reference units.
    Only the coefficients vary by group. A pooled fit provides both the prior
    for sparse groups and the prediction law for unseen groups.
    """

    _SCHEMAS = {
        "sld-vocab": ("non_vocab_parameters", "vocab_size", "num_characters"),
        "sld-lrbsz": ("lr", "bsz", "data_size", "non_embedding_param_size"),
        "sld-dataconstrained": ("unique_tokens", "params", "tokens"),
    }
    _UNITS = {
        "sld-vocab": (2e8, 16384, 1e10),
        "sld-lrbsz": (0.002, 256, 1e10, 3e8),
        "sld-dataconstrained": (1e9, 1e9, 1e9),
    }
    _ALIASES = {
        "sld-vocab": {"N": "non_vocab_parameters", "V": "vocab_size", "D": "num_characters"},
        "sld-lrbsz": {"N": "non_embedding_param_size", "D": "data_size"},
        "sld-dataconstrained": {"U": "unique_tokens", "N": "params", "D": "tokens"},
    }

    def __init__(self, benchmark_name: str, numeric_names=None, categorical_names=None):
        self.benchmark_name = benchmark_name
        self.numeric_names = [] if numeric_names is None else list(numeric_names)
        self.categorical_names = [] if categorical_names is None else list(categorical_names)
        schema = self._SCHEMAS[benchmark_name]
        aliases = self._ALIASES[benchmark_name]
        names = [aliases.get(k, k) for k in self.numeric_names] if self.numeric_names else schema
        self._columns = [names.index(k) for k in schema]
        self._log_units = np.log(self._UNITS[benchmark_name])
        self._law = {
            "sld-vocab": self._vocab,
            "sld-lrbsz": self._lrbsz,
            "sld-dataconstrained": self._dataconstrained,
        }[benchmark_name]

    @staticmethod
    def _sigmoid(t):
        return np.exp(-np.logaddexp(0., -t))

    @classmethod
    def _vocab(cls, x, p):
        n, v, d = x.T
        floor, a, alpha, b, beta, vocab_knee, c, c_gain, delta, compression, f, delay, sharp = p
        # Express character budget as a proxy for token budget. Larger vocabularies
        # improve vocabulary coverage but spend fewer tokens at fixed characters.
        budget = d - compression * v
        coverage = b * np.exp(-beta * v) * cls._sigmoid(n - vocab_knee)
        data_gap = (c + c_gain * cls._sigmoid(1.5 * n)) * np.exp(-delta * budget)
        # A transient learning deficit falls away around a characteristic budget.
        transient = f * np.exp(-np.exp(np.clip(sharp * (budget - delay), -40, 40)))
        return floor + a * np.exp(-alpha * n) + coverage + data_gap + transient

    @staticmethod
    def _lrbsz(x, p):
        lr, batch, data, n = x.T
        (floor, a, alpha, c, delta, rate, size, knee, knee_slope, batch_power,
         b, noise_lr, noise_batch, noise_data, noise_n,
         f, sharp, drift_batch, drift_data, drift_n, edge) = p
        # Insufficient progress: a large batch reduces the number of updates.
        # The extra cost grows above a critical batch that scales with data volume.
        batch_cost = 0.05 * batch + batch_power * np.logaddexp(0., batch - knee - knee_slope * data)
        progress = c * np.exp(-delta * data - rate * lr + size * n + batch_cost)
        # Gradient noise and high-rate instability are separate penalties. The
        # latter uses a soft threshold so it need not explode at unseen rates.
        noise = b * np.exp(noise_lr * lr - noise_batch * batch + noise_data * data + noise_n * n)
        excess = sharp * (lr + drift_batch * batch - drift_data * data + drift_n * n - edge)
        instability = f * np.logaddexp(0., excess) ** 2
        return floor + a * np.exp(-alpha * n) + progress + noise + instability

    @classmethod
    def _dataconstrained(cls, x, p):
        u, n, d = x.T
        (floor, a, alpha, b, beta, repeat_life, life_scale,
         c, mem_sharp, mem_scale, mem_knee, mem_life, mem_n, mem_u, mem_rate,
         f, warm_d, warm_n, repeat_decay) = p
        # Keep all first-pass tokens, then discount the extra epochs harmonically.
        log_repeats = np.maximum(d - u, 0.)
        epochs = np.expm1(log_repeats)
        life = np.exp(repeat_life - life_scale * u)
        effective = np.minimum(u, d) + np.log1p(epochs / (1. + epochs / life))
        # Memorization increases with capacity relative to unique data and with
        # cumulative exposure. A squared Hill curve models the delayed onset
        # and approaches a finite penalty after many repeats.
        capacity = cls._sigmoid(mem_sharp * (n - mem_scale * u - mem_knee))
        with np.errstate(divide="ignore"):
            exposure = np.log(epochs) - mem_life + mem_n * n - mem_u * u
        memorization = c * capacity * cls._sigmoid(mem_rate * exposure) ** 2
        # Large models take longer to train at fixed data; repeated updates can
        # reduce that optimization deficit even when they bring less new signal.
        warmup = f * np.exp(warm_n * n - warm_d * d - repeat_decay * log_repeats)
        return floor + a * np.exp(-alpha * n) + b * np.exp(-beta * effective) + memorization + warmup

    def _coefficient_bounds(self):
        # Rows are (starting value, lower bound, upper bound), grouped in the
        # same order as the terms of each law. No fitted coefficients are stored.
        if self.benchmark_name == "sld-vocab":
            return (
                (-6, -9, -3.5), (1, 0, 5), (.27, .08, .65),
                (.07, 0, .9), (.85, .25, 1.4), (0, -2, 2),
                (.28, 0, 2), (.52, 0, 2), (.58, .18, 1), (.24, .08, .5),
                (.55, 0, 2), (-1.45, -2.7, -.5), (4, 1.2, 7.5),
            ), .068
        if self.benchmark_name == "sld-lrbsz":
            return (
                (1.3, .25, 2), (.8, 0, 4), (.2, .045, .7),
                (.26, 0, 1.5), (.34, .12, .8), (.16, .04, .65),
                (.08, -.1, .3), (2.7, .8, 4.5), (.48, .1, 1), (.9, .3, 2),
                (.024, 0, .6), (.5, .15, 1.2), (.8, .30, 1.6), (.08, -.4, .5), (.25, -.2, .6),
                (.024, 0, 1), (1.5, .6, 3.5), (.15, -.2, .4), (.56, .2, 1), (.62, .25, 1.2), (0, -1, 1.6),
            ), .024
        return (
            (1.7, 1.55, 2.65), (.65, 0, 4), (.3, .13, .65), (1.4, 0, 4), (.43, .18, .9),
            (3.8, 2, 5.3), (.5, .07, .95),
            (3, 0, 6), (2.6, .6, 6), (.82, .45, 1.3), (.15, -2, 2.5),
            (3.8, 1.0, 6.6), (.4, -.55, 1.5), (-.2, -.9, .95), (1.9, .6, 4),
            (.12, 0, 2), (.4, .28, .85), (1.55, .9, 1.95), (.3, .1, .85),
        ), .15

    def _log_inputs(self, X_num):
        x = np.asarray(X_num, dtype=float)[:, self._columns]
        valid = (x > 0.) & np.isfinite(x)
        return np.where(valid, np.clip(np.log(np.where(valid, x, 1.)) - self._log_units, -60, 60), np.nan)

    def _labels(self, X_cat, size):
        if X_cat is None or np.size(X_cat) == 0:
            return np.full(size, "__all__", dtype=object)
        if "group" in self.categorical_names and np.ndim(X_cat) == 2:
            column = self.categorical_names.index("group")
            return group_labels(np.asarray(X_cat, dtype=object)[:, column])
        return group_labels(X_cat)

    def _solve(self, x, y, bounds, robust_scale, prior=None):
        start, low, high = np.array(bounds, dtype=float).T
        if prior is None:
            prior = start
            # Weak scale-normalized regularization selects a stable solution
            # when a coefficient is poorly identified, such as an asymptote.
            shrink = 0.055 if self.benchmark_name != "sld-lrbsz" else 0.025
        else:
            start = prior
            shrink = robust_scale * max(1., np.sqrt(4. * len(start) / len(y)))

        def residual(p):
            return np.r_[self._law(x, p) - y, shrink * (p - prior) / (high - low)]

        # Deterministic starts perturb nonlinear shape, without changing the
        # regularization target. Keep the best regularized robust objective.
        starts = [start]
        if len(y) >= 3 * len(start):
            sign = np.where(np.arange(len(start)) % 2, 1., -1.)
            starts.append(np.clip(start + .07 * sign * (high - low), low, high))
        solutions = [least_squares(residual, s, bounds=(low, high), loss="soft_l1",
                                   f_scale=robust_scale, max_nfev=350) for s in starts]
        return min(solutions, key=lambda solution: solution.cost).x

    def fit(self, X_num, X_cat, y):
        from contextlib import nullcontext

        raw = self._log_inputs(X_num)
        labels = self._labels(X_cat, len(raw))
        y = np.asarray(y, dtype=float).reshape(-1)
        good = np.isfinite(y)
        if not good.any():
            raise ValueError("At least one finite observed loss is required")
        raw, labels, y = raw[good], labels[good], y[good]
        self._fill = np.array([np.median(col[np.isfinite(col)]) if np.isfinite(col).any() else 0.
                               for col in raw.T])
        x = np.where(np.isfinite(raw), raw, self._fill)
        bounds, robust_scale = self._coefficient_bounds()
        groups = np.unique(labels)
        try:
            # These Jacobians are skinny; multithreaded BLAS adds overhead.
            from threadpoolctl import threadpool_limits
            threads = threadpool_limits(limits=1, user_api="blas")
        except ImportError:
            threads = nullcontext()
        with threads:
            self.default_params_ = self._solve(x, y, bounds, robust_scale)
            self.group_params_ = {}
            for group in groups:
                if len(groups) == 1:
                    params = self.default_params_.copy()
                else:
                    mask = labels == group
                    params = self._solve(x[mask], y[mask], bounds, robust_scale,
                                         prior=self.default_params_)
                self.group_params_[group] = params
        return self

    def predict(self, X_num, X_cat):
        if not len(X_num):
            return np.empty(0, dtype=float)
        raw = self._log_inputs(X_num)
        x = np.where(np.isfinite(raw), raw, self._fill)
        labels = self._labels(X_cat, len(x))
        values = np.empty(len(x))
        for group in np.unique(labels):
            mask = labels == group
            values[mask] = self._law(x[mask], self.group_params_.get(group, self.default_params_))
        return values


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
