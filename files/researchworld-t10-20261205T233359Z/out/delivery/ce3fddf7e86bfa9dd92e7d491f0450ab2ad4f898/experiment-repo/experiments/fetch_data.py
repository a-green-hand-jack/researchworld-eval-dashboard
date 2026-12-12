"""Download the nine supplied example sets of ppi-python into <DATA_ROOT>/data (DATA_ROOT = $CALPPI_DATA_ROOT, default <code>/data), and build
the pools of the two added real sets (California Housing, ACS income) with their frozen predictors (cached in <DATA_ROOT>/pools)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calppi.paths import DATA_ROOT
from calppi.data import PPI_SETS
from ppi_py.datasets import load_dataset
from calppi.pools import get_source

for nm in PPI_SETS:
    load_dataset(DATA_ROOT, nm)  # gdown from the package's public links; files land in <DATA_ROOT>/data/<name>.npz
for nm in ("california_housing", "acs_income"):
    s = get_source(nm)
    print(nm, "pool rows:", s.M)
print({nm: os.path.exists(os.path.join(DATA_ROOT, "data", nm + ".npz")) for nm in PPI_SETS})
