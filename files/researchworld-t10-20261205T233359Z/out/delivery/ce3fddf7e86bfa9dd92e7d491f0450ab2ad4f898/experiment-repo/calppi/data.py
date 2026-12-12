"""Pools of (Y, f). Real sets from ppi-python==0.2.3 .npz files (see README.md for download)."""
import os
import numpy as np
from .paths import DATA_ROOT

DATA_DIR = os.environ.get("CALPPI_DATA", os.path.join(DATA_ROOT, "data"))
PPI_SETS = ["galaxies", "forest", "alphafold", "gene_expression", "census_income", "census_healthcare",
            "census_education", "plankton", "ballots"]


def load_ppi(name):
    d = np.load(os.path.join(DATA_DIR, name + ".npz"))
    return d


def pool(name):
    """Return (Y, f) for the labelled pool of a supplied set (plankton: 2013 labelled year; ballots: labelled)."""
    d = load_ppi(name)
    return d["Y"].astype(np.float64), d["Yhat"].astype(np.float64)
