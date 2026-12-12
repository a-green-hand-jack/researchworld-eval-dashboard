"""Download the nine ppi-python example datasets (v0.2.3) into data/ (path passed as argv[1])."""
import sys, os
from ppi_py.datasets import load_dataset
out = sys.argv[1] if len(sys.argv) > 1 else "data"
if not out.endswith("/"): out += "/"
os.makedirs(out, exist_ok=True)
for name in ["galaxies","forest","alphafold","gene_expression","census_income","census_healthcare","census_education","plankton","ballots"]:
    d = load_dataset(out, name)
    print(name, {k: getattr(v, "shape", None) for k, v in d.items()})
