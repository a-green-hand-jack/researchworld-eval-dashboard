# Download the ppi-python v0.2.3 example datasets (via gdown, Google Drive) into data/.
import sys, os
from ppi_py.datasets import load_dataset
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
for name in ["galaxies","forest","alphafold","gene_expression","census_income","census_healthcare","census_education","plankton","ballots"]:
    d = load_dataset(out + "/", name)
    print(name, {k: getattr(v, "shape", None) for k, v in d.items()}, flush=True)
