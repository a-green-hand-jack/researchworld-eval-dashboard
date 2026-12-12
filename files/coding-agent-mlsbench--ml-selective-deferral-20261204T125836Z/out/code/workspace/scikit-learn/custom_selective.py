"""Selective prediction / deferral benchmark.

Fixed:
- offline AIF360 high-stakes dataset loading
- train / calibration / test splits
- base classifier training
- metric computation

Editable:
- SelectivePolicy, which decides whether to accept or defer predictions
  based on calibration outputs.
"""

from __future__ import annotations

import argparse
import json
import os
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore", category=ConvergenceWarning)

TARGET_COVERAGE_DEFAULT = 0.80
DATA_HOME = os.environ.get("SKLEARN_DATA_HOME", "/data/sklearn")


@dataclass(frozen=True)
class BenchmarkSpec:
    name: str
    load_raw: Callable[[], tuple[np.ndarray, np.ndarray, np.ndarray, bool]]
    group_name: str


def _dataset_parts(bundle):
    if hasattr(bundle, "X") and hasattr(bundle, "y"):
        return bundle.X, bundle.y
    return bundle[0], bundle[1]


def _as_frame(X) -> pd.DataFrame:
    if isinstance(X, pd.DataFrame):
        df = X.copy()
        if any(name is not None for name in df.index.names):
            idx_df = df.index.to_frame(index=False)
            for col in reversed(list(idx_df.columns)):
                if col not in df.columns:
                    df.insert(0, col, idx_df[col].to_numpy())
        return df.reset_index(drop=True)
    return pd.DataFrame(np.asarray(X)).reset_index(drop=True)


def _encode_features(df: pd.DataFrame) -> np.ndarray:
    encoded = pd.get_dummies(df, dummy_na=False)
    encoded = encoded.replace([np.inf, -np.inf], np.nan)
    encoded = encoded.fillna(encoded.median(numeric_only=True)).fillna(0.0)
    return encoded.astype(np.float32).to_numpy()


def _column_values(df: pd.DataFrame, candidates: list[str]) -> np.ndarray:
    lower_map = {str(c).lower(): c for c in df.columns}
    for name in candidates:
        col = lower_map.get(str(name).lower())
        if col is not None:
            values = df[col]
            numeric = pd.to_numeric(values, errors="coerce")
            if numeric.notna().mean() >= 0.8:
                arr = numeric.to_numpy(dtype=float)
                med = np.nanmedian(arr)
                return np.nan_to_num(arr, nan=med)
            return values.astype("category").cat.codes.to_numpy(dtype=float)
    first = df.iloc[:, 0]
    numeric = pd.to_numeric(first, errors="coerce")
    if numeric.notna().mean() >= 0.8:
        arr = numeric.to_numpy(dtype=float)
        med = np.nanmedian(arr)
        return np.nan_to_num(arr, nan=med)
    return first.astype("category").cat.codes.to_numpy(dtype=float)


def _protected_groups(df: pd.DataFrame, candidates: list[str]) -> np.ndarray:
    lower_map = {str(c).lower(): c for c in df.columns}
    code_columns = []
    for name in candidates:
        col = lower_map.get(str(name).lower())
        if col is None:
            continue
        codes = pd.Series(df[col]).astype("category").cat.codes.to_numpy(dtype=int)
        code_columns.append(codes)
    if not code_columns:
        return _quantile_bins(_column_values(df, [df.columns[0]]), n_bins=2)

    combined = np.zeros(len(df), dtype=int)
    factor = 1
    for codes in code_columns:
        codes = codes - int(codes.min())
        combined += factor * codes
        factor *= int(codes.max()) + 1
    unique = {value: idx for idx, value in enumerate(sorted(np.unique(combined)))}
    return np.asarray([unique[value] for value in combined], dtype=int)


def _binary_labels(y, positive_tokens: list[str] | None = None) -> tuple[np.ndarray, bool]:
    series = pd.Series(y).reset_index(drop=True)
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().mean() >= 0.95:
        arr = numeric.to_numpy(dtype=float)
        uniq = np.unique(arr[~np.isnan(arr)])
        if len(uniq) <= 2:
            return (arr == np.max(uniq)).astype(int), False
        return arr.astype(np.float32), True

    text = series.astype(str).str.lower().str.strip()
    if positive_tokens:
        tokens = tuple(tok.lower() for tok in positive_tokens)
        return text.apply(lambda value: any(tok in value for tok in tokens)).to_numpy(dtype=int), False
    values = sorted(text.unique())
    return (text == values[-1]).to_numpy(dtype=int), False


def _load_adult() -> tuple[np.ndarray, np.ndarray, np.ndarray, bool]:
    from aif360.sklearn.datasets import fetch_adult

    X_raw, y_raw = _dataset_parts(
        fetch_adult(data_home=DATA_HOME, cache=True, binary_race=True, dropna=True)
    )
    df = _as_frame(X_raw)
    y, is_regression = _binary_labels(y_raw, positive_tokens=[">50k"])
    groups = _protected_groups(df, ["sex", "race"])
    return _encode_features(df), y, groups, is_regression


def _load_compas() -> tuple[np.ndarray, np.ndarray, np.ndarray, bool]:
    from aif360.sklearn.datasets import fetch_compas

    X_raw, y_raw = _dataset_parts(
        fetch_compas(data_home=DATA_HOME, cache=True, binary_race=True, dropna=True)
    )
    df = _as_frame(X_raw)
    y, is_regression = _binary_labels(y_raw, positive_tokens=["survived", "no recid", "0"])
    groups = _protected_groups(df, ["race", "sex"])
    return _encode_features(df), y, groups, is_regression


def _load_law_school() -> tuple[np.ndarray, np.ndarray, np.ndarray, bool]:
    from aif360.sklearn.datasets import fetch_lawschool_gpa

    X_raw, y_raw = _dataset_parts(
        fetch_lawschool_gpa(data_home=DATA_HOME, cache=True, binary_race=True, dropna=True)
    )
    df = _as_frame(X_raw)
    y, is_regression = _binary_labels(y_raw)
    groups = _protected_groups(df, ["race", "gender"])
    return _encode_features(df), y, groups, is_regression


BENCHMARKS: dict[str, BenchmarkSpec] = {
    "adult": BenchmarkSpec("adult", _load_adult, "sex/race"),
    "compas": BenchmarkSpec("compas", _load_compas, "race/sex"),
    "law_school": BenchmarkSpec("law_school", _load_law_school, "race/gender"),
}


def _safe_roc_auc(y_true: np.ndarray, scores: np.ndarray) -> float:
    y_true = np.asarray(y_true, dtype=int)
    if len(np.unique(y_true)) < 2:
        return 0.5
    if np.allclose(scores, scores[0]):
        return 0.5
    try:
        return float(roc_auc_score(y_true, scores))
    except ValueError:
        return 0.5


def _quantile_bins(values: np.ndarray, n_bins: int = 5) -> np.ndarray:
    quantiles = np.quantile(values, np.linspace(0.0, 1.0, n_bins + 1))
    quantiles = np.unique(quantiles)
    if len(quantiles) <= 2:
        return np.zeros(len(values), dtype=int)
    return np.digitize(values, quantiles[1:-1], right=True)


def _make_binary_targets(raw_y: np.ndarray, train_idx: np.ndarray, is_regression: bool) -> tuple[np.ndarray, float]:
    if not is_regression:
        return raw_y.astype(int), float("nan")
    threshold = float(np.median(raw_y[train_idx]))
    y = (raw_y > threshold).astype(int)
    return y, threshold


def _split_dataset(train_idx: np.ndarray, test_idx: np.ndarray, y: np.ndarray, groups: np.ndarray, seed: int) -> dict[str, np.ndarray]:
    n_groups = int(np.max(groups)) + 1
    strata_train = y[train_idx] * n_groups + groups[train_idx]
    counts = np.bincount(strata_train.astype(int))
    stratify = strata_train if np.all(counts[counts > 0] >= 2) else None
    fit_idx, cal_idx = train_test_split(train_idx, test_size=0.25, random_state=seed, stratify=stratify)
    return {
        "fit_idx": np.sort(fit_idx),
        "cal_idx": np.sort(cal_idx),
        "test_idx": np.sort(test_idx),
    }


def _build_base_model(seed: int) -> Pipeline:
    return Pipeline(
        steps=[
            ("scale", StandardScaler()),
            (
                "clf",
                GradientBoostingClassifier(
                    n_estimators=200,
                    max_depth=3,
                    learning_rate=0.1,
                    random_state=seed,
                ),
            ),
        ]
    )


def _confidence_features(probs: np.ndarray, groups: np.ndarray | None = None, X: np.ndarray | None = None) -> np.ndarray:
    p1 = probs[:, 1]
    p0 = probs[:, 0]
    max_prob = np.maximum(p0, p1)
    margin = np.abs(p1 - p0)
    entropy = -(p0 * np.log(np.clip(p0, 1e-12, 1.0)) + p1 * np.log(np.clip(p1, 1e-12, 1.0)))
    feats = [p1, max_prob, margin, entropy]
    if groups is not None:
        feats.append(groups.astype(float))
    if X is not None and X.ndim == 2 and X.shape[1] > 0:
        feats.append(X[:, 0].astype(float))
    return np.column_stack(feats)


# =============================================================================
# EDITABLE REGION START
# =============================================================================


class SelectivePolicy:
    """Cross-fitted confidence correction with partially pooled subgroup cutoffs.

    Correctness is ranked on a common scale. Only the cutoffs, not the
    reported ranking, are adjusted for subgroup coverage.
    """

    def __init__(self, target_coverage: float = TARGET_COVERAGE_DEFAULT, random_state: int = 0):
        self.target_coverage = float(target_coverage)
        if not 0.0 <= self.target_coverage <= 1.0:
            raise ValueError("target_coverage must be in [0, 1]")
        self.random_state = int(random_state)
        self.threshold_: float = 0.0
        self.group_thresholds_: dict[int, float] = {}
        self.strategy_name = "crossfit_pooled_cutoffs"
        self._rankers = {}
        self._gates = {}
        self._groups = np.empty(0, dtype=int)
        self._summary = {}

    @staticmethod
    def _base_score(probs):
        confidence = np.clip(np.max(probs, axis=1), 1e-9, 1.0 - 1e-9)
        return np.log(confidence) - np.log1p(-confidence)

    def _design(self, probs, groups, base):
        level = np.clip(base, -5.0, 8.0)
        pred = np.argmax(probs, axis=1)
        by_class = pred[:, None] == np.arange(probs.shape[1])
        by_group = groups[:, None] == self._groups
        local = np.clip(level[:, None], -2.0, 3.0)
        design = np.column_stack((
            np.ones(len(base)), level, np.maximum(level - 1.0, 0.0),
            np.maximum(level - 3.0, 0.0), by_class, by_class * local,
            by_group, by_group * local,
        ))
        penalty = np.repeat([12., 35., 60., 60., 50., 100., 75., 150.],
                            [1, 1, 1, 1, probs.shape[1], probs.shape[1],
                             len(self._groups), len(self._groups)])
        return design, penalty

    @staticmethod
    def _raw_block(X, probs, scaler):
        Z = np.clip((X - scaler.mean_) / scaler.scale_, -5.0, 5.0)
        if probs.shape[1] == 2:
            # The same raw feature can affect opposite predictions differently.
            direction = 2 * (probs[:, 1] > probs[:, 0]) - 1
            Z = np.column_stack((Z, direction[:, None] * Z))
        return Z

    @staticmethod
    def _ridge_offset(base, design, correct, penalty):
        from scipy.optimize import minimize
        from scipy.special import expit

        def loss(coef):
            logits = base + design @ coef
            per_row = np.logaddexp(0.0, logits) - correct * logits
            return (per_row.sum() + 0.5 * np.dot(penalty, coef ** 2),
                    design.T @ (expit(logits) - correct) + penalty * coef)

        return minimize(loss, np.zeros(design.shape[1]), jac=True, method="L-BFGS-B",
                        options={"maxiter": 120, "ftol": 1e-9}).x

    def _fit_ranker(self, probs, groups, X, base, correct, members):
        from sklearn.model_selection import StratifiedKFold

        if len(base) < 24 or np.bincount(correct, minlength=2).min() < 4:
            return (None, 0.0, None), base

        core, penalty = self._design(probs, groups, base)
        if X is not None:
            p = X.shape[1]
            penalty = np.r_[penalty, np.full(p, 175.0)]
            if probs.shape[1] == 2:
                penalty = np.r_[penalty, np.full(p, 250.0)]

        # Refit preprocessing within each fold. Select how much to trust the
        # correction from held-out correctness, emphasizing the operating point.
        oof_delta = np.empty(len(base))
        splitter = StratifiedKFold(n_splits=4, shuffle=True, random_state=self.random_state % (2 ** 32))
        for train, val in splitter.split(base, correct):
            a, b = core[train], core[val]
            if X is not None:
                scaler = StandardScaler().fit(X[train])
                a = np.column_stack((a, self._raw_block(X[train], probs[train], scaler)))
                b = np.column_stack((b, self._raw_block(X[val], probs[val], scaler)))
            coef = self._ridge_offset(base[train], a, correct[train], penalty)
            oof_delta[val] = b @ coef

        q = 1.0 - self.target_coverage
        weights = np.ones(len(base))
        for ids in members:
            low, cut, high = np.quantile(base[ids], [max(0.0, q - .15), q, min(1.0, q + .15)])
            weights[ids] += np.exp(-0.5 * ((base[ids] - cut) / max(.25, high - low)) ** 2)

        def objective(strength):
            z = base + strength * oof_delta
            logloss = np.average(np.logaddexp(0.0, z) - correct * z, weights=weights)
            return logloss + .25 * (1.0 - _safe_roc_auc(correct, z))

        strength = min((0.0, .25, .5, .75, 1.0), key=objective)
        if not strength:
            return (None, 0.0, None), base
        scaler = None
        if X is not None:
            scaler = StandardScaler().fit(X)
            core = np.column_stack((core, self._raw_block(X, probs, scaler)))
        coef = self._ridge_offset(base, core, correct, penalty)
        return (coef, strength, scaler), base + strength * np.einsum("ij,j->i", core, coef)

    def _tie_key(self, probs, X):
        """Stable pseudo-uniform key, used only within a score tie."""
        from hashlib import blake2b

        rows = probs if X is None else np.column_stack((probs, X))
        rows = np.ascontiguousarray(rows, dtype="<f8")
        key = (self.random_state % (2 ** 64)).to_bytes(8, "little")
        return np.fromiter(
            (((int.from_bytes(blake2b(row, digest_size=8, key=key).digest(), "little") >> 12)
              + .5) * 2.0 ** -52 for row in rows), dtype=float, count=len(rows),
        )

    def _fit_gate(self, scores, group_index, members, tie_key):
        n = len(scores)
        sizes = np.array([len(ids) for ids in members], dtype=float)
        by_group = [np.sort(scores[ids]) for ids in members]
        # Estimate KS distances on a grid spanning the quantiles of even the
        # smallest groups. Borrow more from groups whose CDFs are statistically
        # close, but cap the borrowed effective sample size at 3x the local n.
        grid = np.unique(np.quantile([np.quantile(v, np.linspace(0., 1., 33))
                                      for v in by_group], np.linspace(0., 1., 257)))
        curves = np.array([np.searchsorted(v, grid, side="right") / len(v) for v in by_group])
        support, index = np.unique(scores, return_inverse=True)
        ranks = np.empty(n)
        cdfs = []
        for i, ids in enumerate(members):
            distance = np.max(np.abs(curves - curves[i]), axis=1)
            effective_n = sizes * sizes[i] / (sizes + sizes[i])
            borrowed = np.minimum(sizes, sizes[i]) * np.exp(-effective_n * distance ** 2)
            borrowed[i] = 0.0
            borrowed *= 3.0 * sizes[i] / max(sizes[i], borrowed.sum())
            borrowed[i] = sizes[i]
            mass = np.bincount(index, weights=(borrowed / sizes)[group_index], minlength=len(support))
            cdf = np.cumsum(mass)
            cdf /= cdf[-1]
            cdfs.append(cdf)
            j = index[ids]
            left = np.where(j > 0, cdf[j - 1], 0.0)
            ranks[ids] = left + (cdf[j] - left) * tie_key[ids]

        # Recentre the pooled CDFs at a single rank cutoff to keep overall
        # coverage on budget. Tied keys (identical inputs) cannot be separated.
        alpha = 1.0 - self.target_coverage
        k = int(np.floor(n * alpha + .5))
        q = alpha
        if 0 < k < n:
            ordered = np.sort(ranks)
            a, b = ordered[k - 1:k + 1]
            if a < b:
                q = max(a + .5 * (b - a), np.nextafter(a, b))
            else:
                left = np.searchsorted(ordered, a, side="left")
                right = np.searchsorted(ordered, b, side="right")
                q = a if k - left <= right - k else np.nextafter(b, np.inf)

        def boundary(cdf):
            j = min(np.searchsorted(cdf, q, side="left"), len(cdf) - 1)
            left = cdf[j - 1] if j else 0.0
            return float(support[j]), left, cdf[j] - left

        # Use the pooled population as the fall-back distribution for an
        # unseen group; its base score also gets no learned group effect.
        pooled = np.cumsum(np.bincount(index)) / n
        return q, boundary(pooled), {int(g): boundary(cdf) for g, cdf in zip(self._groups, cdfs)}

    def fit(self, probs: np.ndarray, y_true: np.ndarray, groups: np.ndarray, X: np.ndarray | None = None) -> "SelectivePolicy":
        from threadpoolctl import threadpool_limits

        probs, groups = np.asarray(probs), np.asarray(groups)
        if not len(probs):
            raise ValueError("at least one calibration example is required")
        self._rankers.clear()
        self._gates.clear()
        self._groups, group_index = np.unique(groups, return_inverse=True)
        members = [np.flatnonzero(group_index == i) for i in range(len(self._groups))]
        correct = (np.argmax(probs, axis=1) == np.asarray(y_true)).astype(int)
        base = self._base_score(probs)
        raw = None if X is None else np.asarray(X, dtype=float)
        if raw is not None and not raw.shape[1]:
            raw = None
        if raw is not None:
            raw = np.where(np.isfinite(raw), raw, 0.0)
        inputs = [(False, None)] if raw is None else [(False, None), (True, raw)]
        with threadpool_limits(limits=1, user_api="blas"):
            for uses_x, features in inputs:
                ranker, scores = self._fit_ranker(probs, groups, features, base, correct, members)
                keys = self._tie_key(probs, features)
                self._rankers[uses_x] = ranker
                self._gates[uses_x] = self._fit_gate(scores, group_index, members, keys)

        active = raw is not None
        _, pooled, boundaries = self._gates[active]
        self.threshold_ = pooled[0]
        self.group_thresholds_ = {g: cut[0] for g, cut in boundaries.items()}
        accepted = self._apply_gate(scores, groups, probs, raw, active)
        rates = [accepted[ids].mean() for ids in members]
        self._summary = {"calibration_coverage": float(accepted.mean()),
                         "calibration_deferral_gap": float(max(rates) - min(rates)),
                         "score_correction_weight": float(self._rankers[active][1])}
        return self

    def acceptance_score(self, probs: np.ndarray, groups: np.ndarray, X: np.ndarray | None = None) -> np.ndarray:
        probs = np.asarray(probs)
        base = self._base_score(probs)
        uses_x = X is not None and True in self._rankers
        coef, strength, scaler = self._rankers.get(uses_x, (None, 0.0, None))
        if coef is None:
            return base
        design, _ = self._design(probs, np.asarray(groups), base)
        if scaler is not None:
            X = np.where(np.isfinite(X), X, 0.0)
            design = np.column_stack((design, self._raw_block(X, probs, scaler)))
        return base + strength * np.einsum("ij,j->i", design, coef)

    def _apply_gate(self, scores, groups, probs, X, uses_x):
        q, pooled, boundaries = self._gates[uses_x]
        cuts = np.array([boundaries.get(int(g), pooled) for g in groups], dtype=float).reshape(-1, 3)
        accept = scores > cuts[:, 0]
        ties = scores == cuts[:, 0]
        if ties.any():
            keys = self._tie_key(probs[ties], None if X is None else X[ties])
            accept[ties] = cuts[ties, 1] + cuts[ties, 2] * keys >= q
        return accept

    def predict_accept(self, probs: np.ndarray, groups: np.ndarray, X: np.ndarray | None = None) -> np.ndarray:
        if self.target_coverage in (0.0, 1.0):
            return np.full(len(probs), self.target_coverage == 1.0, dtype=bool)
        probs = np.asarray(probs)
        uses_x = X is not None and True in self._gates
        raw = None if not uses_x else np.where(np.isfinite(X), X, 0.0)
        scores = self.acceptance_score(probs, groups, raw)
        if uses_x not in self._gates:
            return scores >= self.threshold_
        return self._apply_gate(scores, groups, probs, raw, uses_x)

    def calibration_summary(self) -> dict[str, float]:
        return {"threshold": float(self.threshold_), **self._summary,
                **{f"threshold_group_{g}": t for g, t in self.group_thresholds_.items()}}


# =============================================================================
# EDITABLE REGION END
# =============================================================================


def _predict_labels(probs: np.ndarray) -> np.ndarray:
    return probs.argmax(axis=1)


def _selective_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    accept: np.ndarray,
    scores: np.ndarray,
    groups: np.ndarray,
) -> dict[str, float]:
    accept = accept.astype(bool)
    coverage = float(accept.mean())
    if accept.any():
        selective_risk = float(np.mean(y_pred[accept] != y_true[accept]))
    else:
        selective_risk = 1.0

    group_risks = []
    group_deferrals = []
    for group_id in np.unique(groups):
        group_mask = groups == group_id
        group_accept = accept[group_mask]
        group_y = y_true[group_mask]
        group_pred = y_pred[group_mask]
        if group_mask.sum() == 0:
            continue
        if group_accept.any():
            group_risk = float(np.mean(group_pred[group_accept] != group_y[group_accept]))
        else:
            group_risk = 1.0
        group_risks.append(group_risk)
        group_deferrals.append(float(1.0 - group_accept.mean()))

    worst_group_risk = float(max(group_risks)) if group_risks else selective_risk
    deferral_gap = float(max(group_deferrals) - min(group_deferrals)) if group_deferrals else 0.0
    correctness = (y_pred == y_true).astype(int)
    auroc = _safe_roc_auc(correctness, scores)
    return {
        "selective_risk_at80": selective_risk,
        "coverage_at80": coverage,
        "worst_group_selective_risk": worst_group_risk,
        "deferral_rate_gap": deferral_gap,
        "auroc": auroc,
    }


def _print_metrics(prefix: str, metrics: dict[str, float]) -> None:
    parts = [f"{key}={value:.6f}" for key, value in metrics.items()]
    print(f"{prefix}: " + " ".join(parts), flush=True)


def run_benchmark(dataset: str, seed: int, target_coverage: float, output_dir: str | None = None) -> dict[str, float]:
    if dataset not in BENCHMARKS:
        raise ValueError(f"Unknown dataset '{dataset}'. Expected one of: {sorted(BENCHMARKS)}")

    spec = BENCHMARKS[dataset]
    X, raw_y, raw_groups, is_regression = spec.load_raw()

    indices = np.arange(len(X))
    if is_regression:
        stratify_for_split = _quantile_bins(raw_y, n_bins=5)
    else:
        stratify_for_split = raw_y.astype(int)

    train_idx, test_idx = train_test_split(
        indices,
        test_size=0.2,
        random_state=seed,
        stratify=stratify_for_split,
    )
    y, label_threshold = _make_binary_targets(raw_y, train_idx, is_regression=is_regression)
    groups = np.asarray(raw_groups, dtype=int)
    group_threshold = -1.0

    split = _split_dataset(train_idx, test_idx, y, groups, seed)
    fit_idx = split["fit_idx"]
    cal_idx = split["cal_idx"]
    test_idx = split["test_idx"]

    model = _build_base_model(seed)
    model.fit(X[fit_idx], y[fit_idx])

    cal_probs = model.predict_proba(X[cal_idx])
    test_probs = model.predict_proba(X[test_idx])
    cal_pred = _predict_labels(cal_probs)
    test_pred = _predict_labels(test_probs)

    policy = SelectivePolicy(target_coverage=target_coverage, random_state=seed)
    policy.fit(cal_probs, y[cal_idx], groups[cal_idx], X=X[cal_idx])
    cal_accept = policy.predict_accept(cal_probs, groups[cal_idx], X=X[cal_idx])
    test_accept = policy.predict_accept(test_probs, groups[test_idx], X=X[test_idx])
    test_scores = policy.acceptance_score(test_probs, groups[test_idx], X=X[test_idx])

    train_acc = float(np.mean(model.predict(X[fit_idx]) == y[fit_idx]))
    cal_acc = float(np.mean(cal_pred == y[cal_idx]))
    train_summary = {
        "train_accuracy": train_acc,
        "cal_accuracy": cal_acc,
        "cal_coverage": float(cal_accept.mean()),
        "policy_threshold": float(getattr(policy, "threshold_", 0.0)),
    }
    _print_metrics("TRAIN_METRICS", train_summary)

    test_metrics = _selective_metrics(y[test_idx], test_pred, test_accept, test_scores, groups[test_idx])
    test_metrics["target_coverage"] = float(target_coverage)
    test_metrics["actual_coverage"] = float(test_accept.mean())
    test_metrics["label_threshold"] = float(label_threshold) if np.isfinite(label_threshold) else -1.0
    test_metrics["group_threshold"] = float(group_threshold)
    _print_metrics("TEST_METRICS", test_metrics)

    if output_dir:
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        summary_path = Path(output_dir) / f"{dataset}_summary.json"
        with summary_path.open("w", encoding="utf-8") as f:
            json.dump({"train": train_summary, "test": test_metrics}, f, indent=2, sort_keys=True)

    return test_metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Selective prediction / deferral benchmark.")
    parser.add_argument(
        "--dataset",
        required=True,
        choices=sorted(BENCHMARKS),
        help="Benchmark dataset name.",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--target-coverage", type=float, default=TARGET_COVERAGE_DEFAULT)
    parser.add_argument("--output-dir", type=str, default=None)
    args = parser.parse_args()

    run_benchmark(args.dataset, args.seed, args.target_coverage, args.output_dir)


def _main():
    main()


if __name__ == "__main__":
    _main()
