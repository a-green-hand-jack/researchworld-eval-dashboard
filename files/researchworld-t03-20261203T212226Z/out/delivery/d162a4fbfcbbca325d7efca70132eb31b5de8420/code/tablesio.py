import glob
import numpy as np
from study import WORK


def load_tables(ds, kind, var, n_inst):
    """(n_inst, 2^d) float32 payoff tables of model `kind`, variant `var`, in instance order."""
    files = sorted(glob.glob(f"{WORK}/tables/{ds}/{kind}_v{var}_c*of*.npz"))
    assert files, f"no tables for {ds} {kind} v{var}"
    tabs, idx = [], []
    for f in files:
        z = np.load(f)
        tabs.append(z["tables"])
        idx.append(z["idx"])
    idx = np.concatenate(idx)
    tabs = np.concatenate(tabs)
    out = np.empty_like(tabs)
    out[idx] = tabs
    assert len(out) == n_inst and sorted(idx) == list(range(n_inst)), (len(out), n_inst)
    return out
