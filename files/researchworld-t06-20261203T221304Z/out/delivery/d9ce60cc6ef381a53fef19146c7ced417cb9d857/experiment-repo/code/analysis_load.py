"""Load per-case result tables and add derived quantities (kappa, tau, ratios, Gaussian reference)."""
import glob
import numpy as np, pandas as pd
from scipy.stats import norm
from scipy.optimize import brentq

RES = "/hutian/repo/results"
_V = {}


def _votes(ds, row=None):
    from lbstab import data, synthetic as S
    if ds == "mtbench_human": return data.mtbench("human")
    if ds == "mtbench_gpt4": return data.mtbench("gpt4")
    if ds == "arena55k": return data.arena55k()
    if ds.startswith("nba_"): return data.nba_season(int(ds[4:]))
    raise ValueError(ds)


def add_model_se(d):
    """Append se_model / Neff_model / rho_vote / rho_cluster (not stored in tables produced before model_se existed), recomputed from the
    dataset by the same function claims use now (attacks.model_se). Skips rows that already carry them."""
    from lbstab import attacks as A
    d = d.copy()
    if "se_model" not in d: d["se_model"] = np.nan
    for ds, g in d.groupby("dataset"):
        need = g.index[g.se_model.isna()]
        if len(need) == 0: continue
        if ds not in _V:
            V = _votes(ds); _V[ds] = (V, A.Attacker(V).beta_hat)
        V, beta = _V[ds]
        ix = {n: k for k, n in enumerate(V.names)}
        cache = {}
        for r in need:
            key = (d.at[r, "i"], d.at[r, "j"])
            if key not in cache:
                cache[key] = A.model_se(V, beta, __import__("lbstab.bt", fromlist=["x"]).pair_vec(V.P, ix[key[0]], ix[key[1]]))
            d.at[r, "se_model"] = cache[key]
    d["Neff_model"] = 4.0 / d.se_model ** 2
    d["rho_vote"] = d.se_vote / d.se_model
    d["rho_cluster"] = d.se_cluster / d.se_model
    return d


_C = {}


def connected_flag(d):
    """True where i and j lie in the same connected component of the dataset's comparison graph. Claims across components are not identified by the data
    (BT-MLE gap fixed only by the ridge; NBA-ABA seasons 1968-76 are two leagues that never play each other): they are excluded from every analysis and counted."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    ok = np.ones(len(d), bool)
    for ds, g in d.groupby("dataset"):
        name = ds[3:] if ds.startswith("pb_") else ds
        if name not in _C:
            try:
                V = _votes(name)
            except ValueError:
                _C[name] = None
            else:
                _, lab = connected_components(coo_matrix((np.ones(V.N), (V.i, V.j)), shape=(V.P, V.P)), directed=False)
                _C[name] = dict(zip(V.names, lab))
        m = _C[name]
        if m is None: continue
        ok[d.index.get_indexer(g.index)] = [m[a] == m[b] for a, b in zip(g.i, g.j)]
    return ok


def kstar_gauss(z, N):
    """Gaussian-tail reference budget: phi(Phi^-1(1-k/N)) = z/sqrt(N)  -> k = N (1 - Phi(sqrt(-2 ln(z sqrt(2 pi)/sqrt(N)))))."""
    r = z * np.sqrt(2 * np.pi) / np.sqrt(N)
    with np.errstate(all="ignore"):
        q = np.sqrt(-2 * np.log(r))
    return np.where((r > 0) & (r < 1), N * norm.sf(q), np.nan)


def tau_gauss(rho):
    rho = np.asarray(rho, float)
    return rho / norm.pdf(norm.isf(rho))


def design_of(ds):
    return "nba" if ds.startswith("nba") else ds


def load(kind="all"):
    fs = glob.glob(f"{RES}/mtbench/*.csv") + glob.glob(f"{RES}/nba/*.csv") + glob.glob(f"{RES}/arena/*allpairs.csv")
    d = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    d = derive(d)
    n0 = len(d); d = d[d.connected].drop(columns="connected").reset_index(drop=True)
    if n0 > len(d): print(f"load: dropped {n0 - len(d)} of {n0} rows (claims across disconnected components of the comparison graph)", flush=True)
    return d


def derive(d):
    d = d.copy()
    d["design"] = d.dataset.map(design_of)
    for u in ("vote", "cluster"):
        pass
    d = d.reset_index(drop=True)
    if "se_model" not in d or d.se_model.isna().any(): d = add_model_se(d)
    d["connected"] = connected_flag(d)
    # kappa_m: N_eff from the model-based Fisher SE (Brief rev. 4, the H2 statistic); kappa_s: N_eff from the sandwich SE (PREREG v1).
    # algebra: kappa_s = rho_vote * kappa_m  (rho_vote = SE_sandwich / SE_model).  z is always gap / SE_sandwich(vote unit).
    d["kappa_m"] = d.k_best / (d.z_vote * np.sqrt(d.Neff_model))
    d["kappa_s"] = d.k_best / (d.z_vote * np.sqrt(d.Neff_vote))
    d["kappa"] = d.kappa_s
    d["tau"] = d.k_best / (d.z_vote * np.sqrt(d.N))     # tau_N: normaliser = total N
    d["tau_touch"] = d.k_best / (d.z_vote * np.sqrt(d.n_touch))
    d["tau_ij"] = d.k_best / (d.z_vote * np.sqrt(d.n_ij.clip(lower=1)))
    d["rho"] = d.k_best / d.N
    d["tau_G"] = tau_gauss(d.rho.clip(1e-9, 0.49))
    d["ratio_exact_lin"] = d.k_best / d.k_lin
    d["k_over_Neff"] = d.k_best / d.Neff_vote
    d["kG"] = kstar_gauss(d.z_vote.values, d.N.values)
    return d
