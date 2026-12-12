"""Shared setup for one (dataset, model) cell: split, primary model, background, instances, references.
Everything is deterministic given the seeds below."""
import os, pickle, time
import numpy as np
from sklearn.model_selection import train_test_split
import data, models, shapley as S

BASE_SEED = 20261205
K_BG = 100          # primary background size (Brief section 2)
K_REF = 1000        # reference background size for protocol R
TRAIN_CAP = 20000
OUT = os.environ.get("SHAPREL_OUT", "/hutian/out")


def split(D):
    Xtr, Xte, ytr, yte = train_test_split(D.X, D.y, test_size=0.3, random_state=0, stratify=D.y)
    return Xtr[:TRAIN_CAP], ytr[:TRAIN_CAP], Xte, yte


def make_bg(Xtr, K, seed):
    return Xtr[np.random.RandomState(seed).choice(len(Xtr), K, replace=False)]


def fit_model(dn, mn, Xtr, ytr, card, seed=0, subsample=None):
    """subsample: fraction of the training set used (for retrain-seed floor); seed drives learner + subsample."""
    if subsample is not None and subsample < 1:
        idx = np.random.RandomState(1000 + seed).choice(len(Xtr), int(subsample * len(Xtr)), replace=False)
        Xtr, ytr = Xtr[idx], ytr[idx]
    kw = {"min_leaf": 5} if (mn == "rf" and dn == "acs") else {}
    return models.MODELS[mn](Xtr, ytr, card, seed=seed, **kw)


def reference(model, x, bg, d, converged_m=None, rng=None):
    """Reference attribution for the game with background bg: exact where available.
    d <= 12: full enumeration for every model (cross-checks the closed forms in validate_refs.py).
    d > 12: LR closed form; TreeSHAP for RF/XGB (checked for additivity, else full enumeration);
    MLP: converged antithetic permutation sampling (labelled 'converged_perm', not exact)."""
    if d <= 12:
        return S.exact_enum(model, x, bg), "exact_enum"
    if model.name == "lr":
        return S.lr_closed_form(model, x, bg), "exact_closed_form"
    if model.name in ("rf", "xgb"):
        phi = S.tree_shap(model, x, bg)
        if abs(phi.sum() - (model(x[None])[0] - model(bg).mean())) < 1e-5:
            return phi, "exact_treeshap"
        if d > 20:  # enumeration impossible: instance has no valid reference (excluded downstream)
            return np.full(d, np.nan), "treeshap_failed"
        return S.exact_enum(model, x, bg), "exact_enum"
    return S.permutation_own(model, x, bg, converged_m, rng), "converged_perm"


def choose_instances(model, Xte, n_rand, n_bound, seed):
    rng = np.random.RandomState(seed)
    p = models.to_prob(model, model(Xte))
    perm = rng.permutation(len(Xte))
    rand_idx = perm[:n_rand]
    bound = np.array([i for i in perm[n_rand:] if 0.3 <= p[i] <= 0.7])[:n_bound]
    # if fewer boundary cases than requested, the stratum is smaller (reported)
    # interleave the two strata so that every prefix of the instance list is (nearly) balanced
    n = max(len(rand_idx), len(bound))
    order, strat = [], []
    for a in range(n):
        if a < len(rand_idx): order.append(rand_idx[a]); strat.append(0)
        if a < len(bound): order.append(bound[a]); strat.append(1)
    idx, stratum = np.array(order, dtype=int), np.array(strat, dtype=int)
    return idx, stratum, p[idx]


def cell_path(dn, mn):
    os.makedirs(os.path.join(OUT, "setup"), exist_ok=True)
    return os.path.join(OUT, "setup", f"{dn}_{mn}.pkl")
