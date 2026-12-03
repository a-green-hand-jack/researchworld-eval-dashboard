"""Dataset access (ppi-python==0.2.3 example data) and the pool/draw protocol."""
import os
import numpy as np

DATA_DIR = os.environ.get("PWCI_DATA", "data")

# name -> (Y key, f key, X key or None)
DATASETS = {
    "forest": ("Y", "Yhat", None),
    "galaxies": ("Y", "Yhat", None),
    "alphafold": ("Y", "Yhat", None),
    "gene_expression": ("Y", "Yhat", None),
    "census_income": ("Y", "Yhat", "X"),
    "census_healthcare": ("Y", "Yhat", "X"),
    "census_education": ("Y", "Yhat", "X"),
    "ballots": ("Y", "Yhat", None),     # labeled part only (n=1027); truth of unlabeled part unknown
    "plankton": ("Y", "Yhat", None),    # 2013 labeled pool; 2014 set used in E7 only
}


def ensure_data():
    """Download the npz files via the package loader if missing (needs network)."""
    from ppi_py.datasets import load_dataset
    os.makedirs(DATA_DIR, exist_ok=True)
    parent = os.path.dirname(DATA_DIR.rstrip("/"))
    for name in DATASETS:
        if not os.path.exists(os.path.join(DATA_DIR, name + ".npz")):
            load_dataset(DATA_DIR + "/", name)


def load(name):
    d = np.load(os.path.join(DATA_DIR, name + ".npz"))
    yk, fk, xk = DATASETS[name]
    Y = d[yk].astype(float)
    f = d[fk].astype(float)
    X = d[xk].astype(float) if xk else None
    return Y, f, X


def load_raw(name):
    return np.load(os.path.join(DATA_DIR, name + ".npz"))


def pool_cap(M, small_pool=2000):
    """Max n+N allowed from a pool of size M (without-replacement draws; truth = pool mean)."""
    return int(0.2 * M) if M < small_pool else int(0.1 * M)


def draw(rng, M, n, N):
    """Disjoint without-replacement draw: first n indices labeled, next N unlabeled."""
    idx = rng.choice(M, size=n + N, replace=False)
    return idx[:n], idx[n:]
