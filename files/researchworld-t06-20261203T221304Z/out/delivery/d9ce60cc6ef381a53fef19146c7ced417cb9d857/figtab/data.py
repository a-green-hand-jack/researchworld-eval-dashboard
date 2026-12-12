"""Reading result files. A missing file or column is an error: nothing is imputed."""
import os
import pandas as pd

RESULTS = os.environ.get("FIGTAB_RESULTS", "results")


def load(name, required=()):
    path = os.path.join(RESULTS, name)
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path}: not delivered by experiment-repo yet; figure not drawn")
    df = pd.read_parquet(path) if path.endswith(".parquet") else pd.read_csv(path)
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise KeyError(f"{path}: missing columns {missing}")
    return df


def action_family(a):
    a = str(a)
    if a.startswith("flip"):
        return "flip"
    if a.startswith("insert"):
        return "insertion"
    return "removal" if a == "removal" else "noise"


# --- experiment-repo's delivered contract tables (results/contract/*.parquet) ------------------------
# Definitions: results/README.md of experiment-repo. k_best = verified (exact-refit) upper bound on k*; censored = no
# verified reversal within kmax; kappa_Neff uses the MODEL-based N_eff (the H2 variable); tau = k/(z sqrt(N)).
DESIGNS = ["crowd", "expert", "llm_judge", "sports"]


def contract(name, required=()):
    return load(os.path.join("contract", name + ".parquet"), required)


def cases(action="removal", zmin=2.0, unit="vote"):
    """One row per pair claim with z >= zmin for one action: k*, tau, tau_PB, kappa under four normalisers, linearity.
    Censored claims stay in (k_best NaN, `censored` True): callers count them, never drop them silently."""
    k = contract("kstar", ["claim_id", "claim_type", "unit", "action", "z", "k_best", "k_lin", "censored", "tau", "tau_PB",
                           "tau_over_PB", "kappa_N", "kappa_nij", "kappa_ntouch", "kappa_Neff", "N_eff", "rho"])
    k = k[(k.claim_type == "pair") & (k.unit == unit) & (k.action == action) & (k.z >= zmin)]
    c = contract("claims", ["claim_id", "unit", "gap", "SE", "SE_model", "n_ij", "n_touch", "rank_i", "rank_j"])
    c = c[(c.claim_type == "pair") & (c.unit == unit)][["claim_id", "gap", "SE", "SE_model", "n_ij", "n_touch", "i", "j", "rank_i", "rank_j"]]
    l = contract("linearity", ["claim_id", "action", "unit", "ratio_exact_over_lin", "k_over_Neff", "lin_undefined", "outside_band_1p5"])
    l = l[(l.unit == unit) & (l.action == action)][["claim_id", "ratio_exact_over_lin", "k_over_Neff", "lin_undefined", "outside_band_1p5"]]
    d = k.merge(c, on="claim_id", validate="1:1").merge(l, on="claim_id", validate="1:1")
    d["censored"] = d.censored.astype(bool)
    return d


def selection(action="removal", zmin=2.0, unit="vote"):
    """Per-design counts of the claim set of `cases`: claims with z >= zmin and the censored ones among them."""
    d = cases(action, zmin, unit)
    return d.groupby("design").agg(n=("z", "size"), censored=("censored", "sum"), lin_undefined=("lin_undefined", "sum"))


def kstar_rows(action, claim_type, zmin=2.0, unit="vote"):
    """kstar.parquet rows of one action and claim type with z >= zmin (z of a joint claim = min over its boundary pairs)."""
    k = contract("kstar", ["claim_type", "unit", "action", "z", "k_best", "k_oneshot", "k_greedy", "k_search", "censored", "design"])
    return k[(k.claim_type == claim_type) & (k.unit == unit) & (k.action == action) & (k.z >= zmin)]
