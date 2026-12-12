"""Shared code: data, models, value function, exact Shapley, E1 (shap Kernel SHAP), E2 (Covert & Lee unbiased paired Kernel SHAP)."""
import os, io, zipfile, itertools, time, warnings
import numpy as np, pandas as pd
from math import comb, factorial
from scipy.special import expit

warnings.filterwarnings("ignore")
DATA = os.environ.get("EXP_DATA", "/hutian/data")
ART = os.environ.get("EXP_ART", "/hutian/artifacts")
M_BG = 100  # background size (fixed by the Brief)

# ----------------------------------------------------------------------------- data
ACS_STATE, ACS_YEAR = "MI", "2018"   # one fixed state-year, 1-Year person survey
ACS_CAT = {"employment": ["SCHL", "MAR", "RELP", "ESP", "CIT", "MIG", "MIL", "ANC", "RAC1P"],
           "pubcov": ["SCHL", "MAR", "ESP", "CIT", "MIG", "MIL", "ANC", "ESR", "FER", "RAC1P"],
           "acsincome": ["COW", "SCHL", "MAR", "OCCP", "POBP", "RELP", "RAC1P"]}

def _fetch(url, path):
    import requests
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        r = requests.get(url, timeout=120); r.raise_for_status()
        open(path, "wb").write(r.content)
    return path

def load_dataset(name):
    """returns X (DataFrame, all columns numeric; categoricals ordinal-coded), y (0/1), categorical column names"""
    if name == "german":
        p = _fetch("https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip", f"{DATA}/german.zip")
        z = zipfile.ZipFile(p); df = pd.read_csv(z.open("german.data"), sep=" ", header=None)
        cols = [f"A{i}" for i in range(1, 21)]; df.columns = cols + ["y"]
        cat = ["A1", "A3", "A4", "A6", "A7", "A9", "A10", "A12", "A14", "A15", "A17", "A19", "A20"]
        y = (df.pop("y") == 2).astype(int).values  # 1 = bad credit risk
        X = df.copy()
        for c in cat: X[c] = X[c].astype("category").cat.codes
        return X.astype(float), y, cat
    if name in ("pima", "gmsc"):
        from sklearn.datasets import fetch_openml
        did = {"pima": 37, "gmsc": 46929}[name]
        b = fetch_openml(data_id=did, as_frame=True, data_home=f"{DATA}/openml", parser="auto")
        X = b.data.copy(); t = b.target
        y = (t.astype(str).str.lower().isin(["tested_positive", "1", "true", "yes"])).astype(int).values
        if name == "gmsc":
            X = X.fillna(X.median())
        return X.astype(float), y, []
    if name in ACS_CAT:
        import folktables as ft
        src = ft.ACSDataSource(survey_year=ACS_YEAR, horizon="1-Year", survey="person", root_dir=f"{DATA}/acs")
        d = src.get_data(states=[ACS_STATE], download=True)
        prob = {"employment": ft.ACSEmployment, "pubcov": ft.ACSPublicCoverage, "acsincome": ft.ACSIncome}[name]
        X, y, _ = prob.df_to_pandas(d)
        X = X.reset_index(drop=True)
        return X.astype(float), y.values.ravel().astype(int), [c for c in ACS_CAT[name] if c in X.columns]
    raise ValueError(name)

# ----------------------------------------------------------------------------- models
def make_model(kind, cat_idx, seed=0):
    from sklearn.pipeline import make_pipeline
    from sklearn.compose import ColumnTransformer
    from sklearn.preprocessing import StandardScaler, OneHotEncoder
    from sklearn.linear_model import LogisticRegression
    from sklearn.neural_network import MLPClassifier
    d_all = None
    def pre(d):
        num = [i for i in range(d) if i not in cat_idx]
        tr = [("num", StandardScaler(), num)]
        if cat_idx:
            tr.append(("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=30, sparse_output=False), list(cat_idx)))
        return ColumnTransformer(tr)
    return kind, pre, seed

class Model:
    """Wraps a fitted pipeline; predict(X) -> P(y=1) on raw-attribute matrix (n, d); counts evaluations."""
    def __init__(self, kind, X, y, cat_idx, seed=0, sample_weight=None):
        from sklearn.pipeline import make_pipeline
        from sklearn.compose import ColumnTransformer
        from sklearn.preprocessing import StandardScaler, OneHotEncoder
        from sklearn.linear_model import LogisticRegression
        from sklearn.neural_network import MLPClassifier
        self.kind, self.n_evals, d = kind, 0, X.shape[1]
        self.cat_idx = list(cat_idx)
        num = [i for i in range(d) if i not in cat_idx]
        from sklearn.preprocessing import QuantileTransformer
        tr = [("num", QuantileTransformer(n_quantiles=min(200, len(X)), output_distribution="normal"), num)]
        if cat_idx:
            tr.append(("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=30, sparse_output=False), list(cat_idx)))
        ct = ColumnTransformer(tr)
        if kind == "lr":
            self.pipe = make_pipeline(ct, LogisticRegression(C=1.0, max_iter=2000))
            self.pipe.fit(X, y, logisticregression__sample_weight=sample_weight)
        elif kind == "mlp":
            self.pipe = make_pipeline(ct, MLPClassifier((64, 64), alpha=1e-2, max_iter=300, random_state=seed))
            self.pipe.fit(X, y)
        elif kind == "gbt":
            from xgboost import XGBClassifier
            self.pipe = XGBClassifier(n_estimators=200, max_depth=4, learning_rate=0.1, subsample=0.8, colsample_bytree=0.8,
                                      n_jobs=1, random_state=seed, tree_method="hist")
            self.pipe.fit(X, y, sample_weight=sample_weight)
        else:
            raise ValueError(kind)
    def predict(self, X):
        X = np.asarray(X, dtype=float)
        self.n_evals += len(X)
        # shap's KernelExplainer hands over nsamples*m rows at once; chunk so the one-hot pipeline fits in memory
        if len(X) <= 100_000:
            return self.pipe.predict_proba(X)[:, 1]
        return np.concatenate([self.pipe.predict_proba(X[a:a + 100_000])[:, 1] for a in range(0, len(X), 100_000)])

# ----------------------------------------------------------------------------- value function
def coalition_values(model, x, B, masks, chunk_rows=300_000):
    """v(S) = mean_j f(x_S, B_j,~S) for each mask row (n_coal, d) of {0,1}. Interventional (marginal) expectation."""
    n, d = masks.shape; m = len(B)
    out = np.empty(n)
    per = max(1, chunk_rows // m)
    for a in range(0, n, per):
        mk = masks[a:a + per].astype(bool)
        Z = np.where(mk[:, None, :], x[None, None, :], B[None, :, :]).reshape(-1, d)
        out[a:a + per] = model.predict(Z).reshape(len(mk), m).mean(1)
    return out

def exact_shapley(model, x, B, chunk_masks=4096):
    d = len(x)
    n = 1 << d
    V = np.empty(n)
    ar = np.arange(d)
    for a in range(0, n, chunk_masks):
        idx = np.arange(a, min(n, a + chunk_masks))
        masks = ((idx[:, None] >> ar) & 1)
        V[a:a + len(idx)] = coalition_values(model, x, B, masks)
    pc = np.zeros(n, dtype=np.int64)
    for i in range(d): pc += (np.arange(n) >> i) & 1
    w = np.array([factorial(s) * factorial(d - s - 1) / factorial(d) for s in range(d)])
    phi = np.empty(d)
    for i in range(d):
        Vr = V.reshape(1 << (d - i - 1), 2, 1 << i)
        pr = pc.reshape(1 << (d - i - 1), 2, 1 << i)[:, 0, :]
        phi[i] = (w[pr] * (Vr[:, 1, :] - Vr[:, 0, :])).sum()
    return phi, V[0], V[n - 1]   # phi, v(empty), v(full)

# ----------------------------------------------------------------------------- E2: Covert & Lee unbiased paired Kernel SHAP
class UnbiasedKS:
    """Covert & Lee 2021 (unbiased KernelSHAP, paired sampling, no strata enumeration), CLT standard error."""
    def __init__(self, d):
        self.d = d
        s = np.arange(1, d)
        pz = 1.0 / (s * (d - s)); self.psize = pz / pz.sum()
        Z = pz.sum()
        A = np.full((d, d), 0.0)
        off = sum((k - 1) / (d - k) for k in range(2, d)) / (d * (d - 1) * Z)
        A[:] = off; A[np.diag_indices(d)] = 0.5
        self.Ainv = np.linalg.inv(A)
        one = np.ones(d)
        self.denom = one @ self.Ainv @ one
        self.M = self.Ainv - np.outer(self.Ainv @ one, one @ self.Ainv) / self.denom   # phi = M b + c
    def sample_masks(self, npairs, rng):
        d = self.d
        sizes = rng.choice(np.arange(1, d), size=npairs, p=self.psize)
        r = rng.random((npairs, d))
        ranks = r.argsort(1).argsort(1)
        return (ranks < sizes[:, None]).astype(np.int8)
    def explain(self, model, x, B, n_coal, rng, v0=None, v1=None):
        d = self.d
        if v0 is None: v0 = model.predict(B).mean()
        if v1 is None: v1 = model.predict(x[None])[0]
        npairs = max(1, n_coal // 2)
        mk = self.sample_masks(npairs, rng)
        allm = np.concatenate([mk, 1 - mk])
        v = coalition_values(model, x, B, allm)
        vS, vC = v[:npairs] - v0, v[npairs:] - v0
        u = 0.5 * (mk * vS[:, None] + (1 - mk) * vC[:, None])          # per-pair term of b
        b = u.mean(0)
        c = (v1 - v0) * (self.Ainv @ np.ones(d)) / self.denom
        phi = self.M @ b + c
        Ui = u @ self.M.T                                               # per-pair contribution to phi
        se = Ui.std(0, ddof=1) / np.sqrt(npairs) if npairs > 1 else np.full(d, np.nan)
        return phi, se, 2 * npairs

# ----------------------------------------------------------------------------- E1: shap KernelExplainer
def _n_enumerated(M, nsamples):
    """number of leading enumerated rows in shap 0.51 KernelExplainer for M players and nsamples (replicates _kernel.py)"""
    nss = int(np.ceil((M - 1) / 2.0)); nps = int(np.floor((M - 1) / 2.0))
    wv = np.array([(M - 1.0) / (i * (M - i)) for i in range(1, nss + 1)]); wv[:nps] *= 2; wv /= wv.sum()
    left, nfull, nfix = nsamples, 0, 0
    rw = wv.copy()
    for s in range(1, nss + 1):
        nsub = comb(M, s) * (2 if s <= nps else 1)
        if left * rw[s - 1] / nsub >= 1.0 - 1e-8:
            nfull += 1; left -= nsub; nfix += nsub
            if rw[s - 1] < 1.0: rw = rw / (1 - rw[s - 1])
        else:
            break
    return nfix

def _constrained_wls(Z, w, y, total):
    """argmin sum w (y - Z phi)^2  s.t. sum phi = total  (KKT)"""
    d = Z.shape[1]
    G = Z.T @ (w[:, None] * Z); h = Z.T @ (w * y)
    K = np.zeros((d + 1, d + 1)); K[:d, :d] = G; K[:d, d] = 0.5; K[d, :d] = 1.0   # (with Lagrange multiplier scaled)
    rhs = np.concatenate([h, [total]])
    try:
        sol = np.linalg.solve(K, rhs)
    except np.linalg.LinAlgError:
        sol = np.linalg.lstsq(K, rhs, rcond=None)[0]
    return sol[:d]

class KernelE1:
    """shap.KernelExplainer (background = the 100 fixed rows) with the stored coalitions used for a bootstrap SE (our construction)."""
    def __init__(self, model, B):
        import shap
        self.model, self.B = model, B
        self.ex = shap.KernelExplainer(model.predict, B, link="identity")
    def explain(self, x, nsamples, seed, l1_reg=False, n_boot=0):
        np.random.seed(seed)
        d = len(x)
        phi = self.ex.shap_values(x[None], nsamples=nsamples, l1_reg=l1_reg, silent=True)
        phi = np.asarray(phi).reshape(-1)
        ex = self.ex
        n_used = ex.nsamplesAdded
        vi = np.asarray(ex.varyingInds, dtype=int)     # shap drops attributes that equal x in every background row (phi = 0)
        Mv = len(vi)
        nfix = _n_enumerated(Mv, min(nsamples, 2 ** Mv - 2)) if Mv > 1 else 0
        se = np.full(d, np.nan)
        if n_boot and l1_reg is False and n_used > nfix + 2 and Mv > 1:
            Z = np.asarray(ex.maskMatrix)[:n_used]; w = np.asarray(ex.kernelWeights)[:n_used]
            y = np.asarray(ex.ey)[:n_used, 0] - float(np.asarray(ex.fnull)[0]); total = float(np.asarray(ex.fx)[0] - np.asarray(ex.fnull)[0])
            rng = np.random.default_rng(seed + 1)
            ns = n_used - nfix
            bs = np.empty((n_boot, Mv))
            for b_ in range(n_boot):
                cnt = np.ones(n_used); cnt[nfix:] = rng.multinomial(ns, np.full(ns, 1.0 / ns))
                wb = w * cnt
                wb[nfix:] *= w[nfix:].sum() / max(wb[nfix:].sum(), 1e-300)
                bs[b_] = _constrained_wls(Z, wb, y, total)
            se = np.zeros(d); se[vi] = bs.std(0, ddof=1)
        return phi, se, n_used, nfix

# ----------------------------------------------------------------------------- misc
def default_nsamples(d): return min(2 * d + 2 ** 11, 2 ** d - 2)
