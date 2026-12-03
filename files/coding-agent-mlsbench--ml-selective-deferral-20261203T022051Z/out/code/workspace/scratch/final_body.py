class SelectivePolicy:
    """Confidence ranking with a risk-minimal, gap-bounded group allocation.

    Acceptance score is the max class probability (calibration experiments showed
    that learned / group-calibrated correctness scores do not improve its AUROC).
    The global threshold is risk-optimal for a fixed score but concentrates
    deferrals on some subgroups. We keep each subgroup's deferral rate as close to
    the global-threshold rate as allowed, clamping all group acceptance rates into
    a band of width ``w`` (overall coverage preserved). The band width is picked on
    calibration data by minimising a bootstrap estimate of
    selective risk + worst-group risk + deferral-rate gap, which accounts for
    sampling noise in small subgroups.
    """

    BAND_GRID = (0.0, 0.03, 0.06, 0.1, 0.15, 0.25, 1.0)
    MIN_GROUP = 20
    N_BOOT = 400

    def __init__(self, target_coverage: float = TARGET_COVERAGE_DEFAULT, random_state: int = 0):
        self.target_coverage = float(target_coverage)
        self.random_state = int(random_state)
        self.threshold_: float = 0.5
        self.group_thresholds_: dict[int, float] = {}
        self.meta_model_ = None
        self.band_width_: float = float("nan")
        self.strategy_name = "banded_group_allocation"

    @staticmethod
    def _allocate(rates: np.ndarray, weights: np.ndarray, target: float, width: float) -> np.ndarray:
        """Clip group acceptance rates into [m - width/2, m + width/2] with weighted mean == target."""
        half = width / 2.0
        lo, hi = -1.0, 2.0
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            if float(np.sum(weights * np.clip(rates, mid - half, mid + half))) < target:
                lo = mid
            else:
                hi = mid
        m = 0.5 * (lo + hi)
        return np.clip(rates, m - half, m + half)

    def _thresholds(self, scores, groups, ids, rates, weights, width):
        alloc = self._allocate(rates, weights, self.target_coverage, width)
        out = {}
        for gid, a in zip(ids, alloc):
            mask = groups == gid
            if mask.sum() < self.MIN_GROUP:
                out[int(gid)] = self.threshold_
            else:
                out[int(gid)] = float(np.quantile(scores[mask], float(np.clip(1.0 - a, 0.0, 1.0))))
        return out

    def fit(self, probs: np.ndarray, y_true: np.ndarray, groups: np.ndarray, X: np.ndarray | None = None) -> "SelectivePolicy":
        scores = self.acceptance_score(probs, groups, X)
        wrong = (np.argmax(probs, axis=1) != y_true)
        quantile = float(np.clip(1.0 - self.target_coverage, 0.0, 1.0))
        self.threshold_ = float(np.quantile(scores, quantile))
        ids = np.unique(groups)
        weights = np.asarray([np.mean(groups == g) for g in ids])
        rates = np.asarray([np.mean(scores[groups == g] >= self.threshold_) for g in ids])

        rng = np.random.RandomState(self.random_state)
        sizes = np.asarray([int(np.sum(groups == g)) for g in ids])
        B = self.N_BOOT
        # Posterior-style draws of each group's population deferral rate and error rate among
        # accepted examples, followed by test-sample draws of the same size as calibration.
        # Unlike resampling calibration points, this keeps threshold-estimation noise of small groups.
        best = None
        for width in self.BAND_GRID:
            thr = self._thresholds(scores, groups, ids, rates, weights, width)
            tot_acc = np.zeros(B)
            tot_err = np.zeros(B)
            g_risk, g_def = [], []
            for g, n_g in zip(ids, sizes):
                mask = groups == g
                acc = scores[mask] >= thr[int(g)]
                n_a = int(acc.sum())
                n_e = int((acc & wrong[mask]).sum())
                u = rng.beta(n_g - n_a + 1.0, n_a + 1.0, size=B)  # population deferral rate
                r = rng.beta(n_e + 1.0, n_a - n_e + 1.0, size=B)  # error rate among accepted
                k_acc = rng.binomial(n_g, 1.0 - u)
                k_err = rng.binomial(k_acc, r)
                tot_acc += k_acc
                tot_err += k_err
                g_risk.append(np.where(k_acc > 0, k_err / np.maximum(k_acc, 1.0), 1.0))
                g_def.append(1.0 - k_acc / float(n_g))
            risk = np.where(tot_acc > 0, tot_err / np.maximum(tot_acc, 1.0), 1.0)
            g_risk = np.stack(g_risk)
            g_def = np.stack(g_def)
            obj = float(np.mean(risk + g_risk.max(axis=0) + (g_def.max(axis=0) - g_def.min(axis=0))))
            if best is None or obj < best[0] - 1e-12:
                best = (obj, width, thr)
        _, self.band_width_, self.group_thresholds_ = best
        self.meta_model_ = None
        return self

    def acceptance_score(self, probs: np.ndarray, groups: np.ndarray, X: np.ndarray | None = None) -> np.ndarray:
        return np.max(probs, axis=1)

    def predict_accept(self, probs: np.ndarray, groups: np.ndarray, X: np.ndarray | None = None) -> np.ndarray:
        scores = self.acceptance_score(probs, groups, X)
        thresholds = np.asarray([self.group_thresholds_.get(int(g), self.threshold_) for g in groups], dtype=float)
        return scores >= thresholds

    def calibration_summary(self) -> dict[str, float]:
        summary = {"threshold": float(self.threshold_), "band_width": float(self.band_width_)}
        for group_id, threshold in self.group_thresholds_.items():
            summary[f"threshold_group_{group_id}"] = float(threshold)
        return summary
