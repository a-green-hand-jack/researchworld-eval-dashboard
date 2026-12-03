# ============================================================
# Scaling Law Model (EDITABLE)
# ============================================================

_EXP_CAP = 40.0


def _exp(z):
    return np.exp(np.clip(z, -_EXP_CAP, _EXP_CAP))


def _linex(z, q):
    # Asymmetric "linex" bowl: ~ z^2/2 near 0, exponential on the q>0 side,
    # linear on the other.
    return (_exp(q * z) - q * z - 1.0) / (q * q)


# ---- sld-vocab ------------------------------------------------------------
# L = E + A N^-a + C (D+d0)^-g * (1 + c q^2) + c2 q^2,
# q = ln(V) - m0 - m1 ln(N): quadratic bowl in log-vocab around an optimum
# that drifts with model size; the bowl also modulates the data term.

def _vocab_predict(X, p):
    n = np.clip(X[:, 0], 1.0, None) / 1e9
    lv = np.log(np.clip(X[:, 1], 1.0, None) / 1e4)
    d = np.clip(X[:, 2], 1.0, None) / 1e10
    E, A, a, C, g, c, m0, m1, c2, d0 = p
    q = lv - m0 - m1 * np.log(n)
    return (E + A * n ** -a + C * (d + d0) ** -g * (1.0 + c * q * q)
            + c2 * q * q)


def _vocab_unpack(u):
    return np.r_[u[0], _exp(u[1:5]), _exp(u[5]), u[6], u[7],
                 _exp(u[8]), _exp(u[9])]


_VOCAB_U0 = np.array([-6, 0, -1, 0, -1, -2, 0, 0, -2, -4.0])


# ---- sld-lrbsz ------------------------------------------------------------
# L = E + A N^-a + B N^k D^-b
#       + kl(N,D) * linex(ln lr - mu_lr, q1) + kb(N,D) * linex(ln b - mu_b, q2)
# mu_lr = c0 + c1 ln N + c2 ln D + rho ln b ;  mu_b = g0 + g1 ln D + g2 ln N

def _lrbsz_predict(X, p):
    x = np.log(np.clip(X[:, 0], 1e-12, None) / 1e-3)
    yb = np.log(np.clip(X[:, 1], 1e-12, None) / 256.0)
    dd = np.clip(X[:, 2], 1.0, None) / 1e11
    nn = np.clip(X[:, 3], 1.0, None) / 1e9
    (A, a, B, b, kk, E, k, c0, c1, c2, g0, g1, rho, k2, q, g2, q2,
     k1, kd, l1, l2) = p
    ln, ld = np.log(nn), np.log(dd)
    base = E + A * nn ** -a + B * nn ** kk * dd ** -b
    dx = x - (c0 + c1 * ln + c2 * ld + rho * yb)
    dy = yb - (g0 + g1 * ld + g2 * ln)
    kl = k * _exp(k1 * ln + kd * ld)
    kb = k2 * _exp(l1 * ln + l2 * ld)
    return base + kl * _linex(dx, q) + kb * _linex(dy, q2)


def _lrbsz_unpack(u):
    return np.r_[_exp(u[0:4]), u[4], u[5], _exp(u[6]), u[7:12], u[12],
                 _exp(u[13]), u[14], u[15], u[16], u[17:21]]


_LRBSZ_U0 = np.array([-1, -.5, -1, -.5, 0, 1.8, -3, 0, 0, 0, 0, 0, 0.3, -3,
                      0.5, 0, 0.3, 0, 0, 0, 0])


# ---- sld-dataconstrained --------------------------------------------------
# Muennighoff et al. style effective data / effective parameters:
# D' = U + U Rd (1 - exp(-(D/U - 1)/Rd));  N' = Nc + Nc Rn (1 - exp(-(N/Nc-1)/Rn))
# with Nc = min(N, c U);  L = E + A N'^-a + B D'^-b.

def _dc_predict(X, p):
    u = np.clip(X[:, 0], 1.0, None)
    n = np.clip(X[:, 1], 1.0, None)
    d = np.clip(X[:, 2], 1.0, None)
    E, A, a, B, b, Rd, Rn, c = p
    rd = np.maximum(d / u - 1.0, 0.0)
    d_eff = u + u * Rd * (1.0 - _exp(-rd / Rd))
    un = np.minimum(n, c * u)
    rn = np.maximum(n / un - 1.0, 0.0)
    n_eff = un + un * Rn * (1.0 - _exp(-rn / Rn))
    return E + A * (n_eff / 1e9) ** -a + B * (d_eff / 1e10) ** -b


def _dc_unpack(u):
    return _exp(u[0:8])


_DC_U0 = np.array([0, 0, -1, 0, -1, 2, 2, -3.0])


_SPECS = {
    "sld-vocab": (_vocab_predict, _vocab_unpack, _VOCAB_U0, "linear", 1.0,
                  10, 0.4),
    "sld-lrbsz": (_lrbsz_predict, _lrbsz_unpack, _LRBSZ_U0, "linear", 1.0,
                  4, 0.3),
    "sld-dataconstrained": (_dc_predict, _dc_unpack, _DC_U0, "soft_l1", 0.05,
                            8, 0.5),
}


def _fit_group(name, X, y):
    predict, unpack, u0, loss, fscale, n_starts, jitter = _SPECS[name]
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    if name == "sld-dataconstrained":
        # Fit the regime that matters for extrapolation: drop the warm-up
        # (very few tokens) and the very-high-loss / overfitting outliers.
        keep = (X[:, 2] >= 1e9) & (y < 5.1)
        if keep.sum() >= 40:
            X, y = X[keep], y[keep]
    log_target = name == "sld-dataconstrained"
    rng = np.random.default_rng(0)
    starts = [u0] + [u0 + rng.normal(size=u0.shape) * jitter
                     for _ in range(n_starts - 1)]

    def resid(u):
        try:
            pr = predict(X, unpack(u))
            if log_target:
                r = np.log(np.clip(pr, 1e-3, None)) - np.log(y)
            else:
                r = pr - y
            return np.nan_to_num(r, nan=1e3, posinf=1e3, neginf=-1e3)
        except Exception:
            return np.full(len(y), 1e3)

    best_u, best_cost = u0, np.inf
    for s in starts:
        try:
            res = least_squares(resid, s, method="trf", loss=loss,
                                f_scale=fscale, max_nfev=3000)
        except Exception:
            continue
        if np.isfinite(res.cost) and res.cost < best_cost:
            best_u, best_cost = res.x, res.cost
    return unpack(best_u)


class ScalingLawModel:
    """Benchmark-specific symbolic scaling laws, coefficients fit per group.

    - vocab: Chinchilla base + data term modulated by a quadratic bowl in
      log-vocab whose optimum drifts with model size
    - lrbsz: Chinchilla base with N-D coupling + asymmetric (linex) bowls in
      log-lr and log-batch-size around size/data dependent optima
    - dataconstrained: Muennighoff effective-data / effective-parameter law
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
        fitted = []
        for group in sorted(set(labels.tolist())):
            mask = labels == group
            params = _fit_group(self.benchmark_name, X_num[mask], y[mask])
            self.group_params_[group] = params
            fitted.append(params)
        self.default_params_ = np.median(np.stack(fitted, axis=0), axis=0)
        return self

    def predict(self, X_num, X_cat):
        X_num = np.asarray(X_num, dtype=float)
        labels = group_labels(X_cat)
        predict = _SPECS[self.benchmark_name][0]
        preds = np.zeros(len(labels), dtype=float)
        for group in sorted(set(labels.tolist())):
            mask = labels == group
            params = self.group_params_.get(group, self.default_params_)
            preds[mask] = predict(X_num[mask], params)
        return np.nan_to_num(preds, nan=float(np.nanmean(preds)))
