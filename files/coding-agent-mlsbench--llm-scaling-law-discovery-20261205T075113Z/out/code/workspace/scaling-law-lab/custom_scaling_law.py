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
    """One symbolic expression per task, with group-specific coefficients.

    The laws operate on log ratios to fixed reference units. Group estimates
    shrink toward a fit on all trials, which also serves as the unseen-group
    fallback. The vocabulary loss is fitted on its original, signed scale.
    """

    _SCHEMAS = {
        "sld-vocab": ("non_vocab_parameters", "vocab_size", "num_characters"),
        "sld-lrbsz": ("lr", "bsz", "data_size", "non_embedding_param_size"),
        "sld-dataconstrained": ("unique_tokens", "params", "tokens"),
    }
    _UNITS = {
        "sld-vocab": (1e8, 16384., 1e9),
        "sld-lrbsz": (.002, 256., 2e10, 3e8),
        "sld-dataconstrained": (1e9, 1e9, 1e9),
    }

    def __init__(self, benchmark_name: str, numeric_names=None, categorical_names=None):
        self.benchmark_name = benchmark_name
        schema = self._SCHEMAS[benchmark_name]
        self.numeric_names = list([] if numeric_names is None else numeric_names) or list(schema)
        self.categorical_names = list([] if categorical_names is None else categorical_names)
        self._columns = [self.numeric_names.index(name) for name in schema]
        self._group_column = (
            self.categorical_names.index("group") if "group" in self.categorical_names else 0
        )
        self._log_units = np.log(self._UNITS[benchmark_name])

    @staticmethod
    def _softplus(z):
        return np.logaddexp(0., z)

    @classmethod
    def _sigmoid(cls, z):
        return np.exp(-cls._softplus(-z))

    def _vocab(self, x, p):
        n, v, d = x.T
        floor, a, alpha, b, beta, c, gamma, tokenization, size_drag, transition, warm, peak = p
        # Vocabulary affects both the attainable loss and the amount of
        # usable training signal per character. A size-dependent early gap
        # tapers once the run passes a characteristic token budget.
        usable = d - tokenization * v
        steady = floor + a * np.exp(-alpha * n) + b * np.exp(-beta * v)
        learning = c * np.exp(-gamma * (usable - size_drag * n))
        early_gap = warm * np.exp(.58 * n - warm * self._softplus(n - peak))
        return steady + learning + early_gap * self._sigmoid(6. * (transition - usable))

    def _lrbsz(self, x, p):
        lr, batch, d, n = x.T
        floor, a, alpha, b, beta = p[:5]
        u, u_shape, u0, un, ud, ub, u_decay = p[5:12]
        v, v_shape, v0, vn, vb, vd, v_decay = p[12:19]
        critical, critical_d, w, w0, wn, wd = p[19:]
        steady = floor + a * np.exp(-alpha * n) + b * np.exp(-beta * d)
        # Small rates and large batches give too little progress per token.
        # The stable rate rises with batch below the crossover. Above it,
        # increasing batch no longer buys stability and reduces update count.
        excess_batch = self._softplus(batch - critical - critical_d * d)
        progress_gap = ub * batch - lr + un * n - ud * d - u0
        noise = lr - vb * (batch - 2.25 * excess_batch) + vn * n - vd * d - v0
        instability = lr + wn * n - wd * d - w0
        return (steady
                + u * np.exp(u_decay * d) * self._softplus(u_shape * progress_gap)
                + v * np.exp(v_decay * d) * self._softplus(v_shape * noise)
                + w * self._softplus(4. * instability))

    def _dataconstrained(self, x, p):
        u, n, d = x.T
        floor, a, alpha, b, beta, horizon, horizon_n, warm, warm_shape = p[:9]
        memory, onset, onset_n, capacity, corpus = p[9:]
        passes = np.maximum(d - u, 0.)  # log(max(D/U, 1))
        # Effective tokens = D / (1 + (D/U - 1)_+ / repeat_budget).
        # The budget is at least one pass; D_eff = D before any repetition.
        log_budget = self._softplus(horizon + horizon_n * n)
        repeat_fraction = -np.expm1(-passes)
        log_repeats = passes + np.log(np.maximum(repeat_fraction, 1e-300))
        effective = d - np.where(passes > 0., self._softplus(log_repeats - log_budget), 0.)
        steady = floor + a * np.exp(-alpha * n) + b * np.exp(-beta * effective)
        warmup = warm * self._sigmoid(warm_shape * (n - d))
        # Diminishing returns and memorization are separate mechanisms: even
        # after useful signal saturates, repeated passes can raise loss.
        load = n - (1. - corpus) * u
        overfit = (memory * repeat_fraction * self._sigmoid(2. * (load - capacity))
                   * self._sigmoid(1.6 * (passes + onset_n * load - onset))
                   * self._sigmoid(.8 * (passes - onset)))
        return steady + warmup + overfit

    def _setup(self):
        # Rows are (initial value, lower bound, upper bound), ordered as in
        # each expression. Priors stabilize weakly identified tails.
        if self.benchmark_name == "sld-vocab":
            law, scale = self._vocab, .09
            bounds = [(-5.6, -7., -4.2), (.35, 0., 2.), (.36, .09, 1.4),
                      (.12, 0., .7), (.45, .13, 1.15), (2., 0., 4.),
                      (.42, .18, .85), (.25, .10, .48), (.52, -.3, 1.1),
                      (.65, .05, 1.8), (.7, .1, 1.2), (1.5, .2, 4.)]
            priors = [(2, .35, .20), (4, .45, .12), (6, .40, .12), (8, .50, .12)]
        elif self.benchmark_name == "sld-lrbsz":
            law, scale = self._lrbsz, .042
            bounds = [(1.3, .7, 2.2), (.83, 0., 2.5), (.18, .04, 1.),
                      (.17, 0., 1.8), (.29, .06, 1.),
                      (.125, .002, .65), (.9, .45, 3.5), (.4, -1., 3.),
                      (.10, -.6, .9), (.5, .03, .87), (.52, .05, 1.2), (-.22, -.46, .45),
                      (.24, .005, .65), (.9, .45, 2.9), (2.9, .15, 3.4),
                      (.6, -.1, 1.65), (1.4, .4, 2.8), (-.15, -.62, .6), (-.14, -.48, .43),
                      (.55, -.2, 1.4), (.55, .08, 1.1), (.031, 0., .1),
                      (1.28, .1, 3.), (.53, -.55, 1.45), (.43, -.4, 1.45)]
            priors = [(0, 1.2, .07), (2, .17, .065), (3, .24, .16), (4, .29, .12),
                      (6, 1.15, .06), (13, .8, .065), (16, 1.6, .075),
                      (18, -.13, .09), (21, .032, .085)]
        else:
            law, scale = self._dataconstrained, .21
            bounds = [(2., 1.4, 2.55), (.5, .025, 2.), (.33, .14, .67),
                      (1.4, .05, 4.), (.44, .13, .85), (3.5, .3, 6.), (-.7, -1.3, 0.),
                      (.6, 0., 1.8), (.4, .15, 1.25), (3., 0., 4.25),
                      (4.5, 1.5, 7.), (.22, 0., 1.2), (.9, 0., 2.7), (.2, -.25, .7)]
            priors = [(0, 2., .2), (2, .36, 2.3), (4, .39, .45), (5, 3.6, .10),
                      (6, -.7, .12), (11, .24, .10), (12, 1.05, .08)]
        start, lower, upper = np.asarray(bounds).T
        i, center, weight = np.asarray(priors).T
        return law, scale, start, lower, upper, i.astype(int), center, weight

    def _raw_inputs(self, X_num):
        return np.asarray(X_num, dtype=float)[:, self._columns]

    def _log_inputs(self, raw):
        valid = np.isfinite(raw) & (raw > 0.)
        # Guard against invalid inputs and float overflow at extreme ratios.
        filled = np.where(valid, raw, self._medians)
        return np.clip(np.log(filled) - self._log_units, -40., 40.)

    def _labels(self, X_cat, n):
        if X_cat is None:
            return np.full(n, "__all__", dtype=object)
        cat = np.asarray(X_cat, dtype=object)
        if cat.ndim == 2 and cat.shape[1] > 0:
            cat = cat[:, self._group_column]
        if len(cat) != n:
            raise ValueError("Numeric and categorical row counts must agree")
        return group_labels(cat)

    def fit(self, X_num, X_cat, y):
        from contextlib import nullcontext

        try:
            from threadpoolctl import threadpool_limits
        except ImportError:
            threadpool_limits = None

        raw = self._raw_inputs(X_num)
        labels = self._labels(X_cat, len(raw))
        y = np.asarray(y, dtype=float).reshape(-1)
        if len(y) != len(raw) or not np.isfinite(y).any():
            raise ValueError("Expected one target per row and at least one finite target")
        keep = np.isfinite(y)
        raw, labels, y = raw[keep], labels[keep], y[keep]
        self._medians = np.exp(self._log_units)
        for i, col in enumerate(raw.T):
            positive = col[np.isfinite(col) & (col > 0.)]
            if positive.size:
                self._medians[i] = np.median(positive)
        x = self._log_inputs(raw)
        law, scale, start, lower, upper, i, center, weight = self._setup()
        self._law = law

        def estimate(xg, yg, initial, pooled=None):
            def residual(p):
                r = [law(xg, p) - yg, weight * (p[i] - center)]
                if pooled is not None:
                    # Pseudo-observations on the coefficient scale ensure
                    # unsupported group-specific effects stay near pooled.
                    r.append(2. * scale * (p - pooled) / (upper - lower))
                return np.concatenate(r)

            return least_squares(residual, initial, bounds=(lower, upper),
                                 loss="soft_l1", f_scale=scale, max_nfev=220).x

        # With these small dense Jacobians BLAS thread overhead can dominate.
        threads = threadpool_limits(limits=1, user_api="blas") if threadpool_limits else nullcontext()
        with threads:
            self.default_params_ = estimate(x, y, start)
            self.group_params_ = {}
            groups = np.unique(labels)
            for group in groups:
                if len(groups) == 1:
                    self.group_params_[group] = self.default_params_
                else:
                    mask = labels == group
                    self.group_params_[group] = estimate(x[mask], y[mask], self.default_params_,
                                                         pooled=self.default_params_)
        return self

    def predict(self, X_num, X_cat):
        x = self._log_inputs(self._raw_inputs(X_num))
        labels = self._labels(X_cat, len(x))
        predictions = np.empty(len(x), dtype=float)
        for group in np.unique(labels):
            mask = labels == group
            params = self.group_params_.get(group, self.default_params_)
            predictions[mask] = self._law(x[mask], params)
        return predictions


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
