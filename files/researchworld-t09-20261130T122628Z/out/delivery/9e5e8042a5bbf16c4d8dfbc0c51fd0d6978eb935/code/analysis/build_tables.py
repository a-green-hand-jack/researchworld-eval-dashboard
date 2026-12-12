"""Merge results/<exp>/part_*.csv into results/tables/<exp>_cells.csv (+ map-class columns) and write <exp>_cells.meta.json
(rows, replicates, seeds convention, source commit, data used). One row per cell x estimator (x degree group for e05b)."""
import subprocess, datetime
from common import *

TAB = os.path.join(RES, "tables")
os.makedirs(TAB, exist_ok=True)
commit = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
DESC = dict(e01="H1/C1 sampling law, correlated noise", e02="H2/C2 bias floor", e03="H3-map/C3 headline map, H7 null", e04="H4/C4 designs on SBM",
            e05="H5/C5 graph families and real graphs", e05b="H5 hub concentration (unit-level decomposition)", e06="H6/C6 wrong observed graph",
            e07="C7 learners sub-grid", e08="C8 intervals", e09="C3 scope in n (richer-feature penalty)",
            e10="C4 on real graphs (GCR on ego-Facebook, Stanford3)", e11="graph draws 2 and 3 of the E3 synthetic cells (n = 2000)", e12="graph draws 2 and 3 of the E4 grid (n = 2000)")
for exp in sorted(DESC):
    fs = [f for f in glob.glob(os.path.join(RES, exp, "part_*.csv")) if "partial" not in f]
    if not fs:
        continue
    d = load(exp)
    d.insert(0, "exp", exp)
    if "rmse" in d:
        d = map_class(d)
        if "graph_kind" in d:
            d = add_gid(d)
    d.to_csv(os.path.join(TAB, f"{exp}_cells.csv"), index=False)
    meta = dict(exp=exp, description=DESC[exp], rows=len(d), cells=int(d.cell.nunique()), parts=len(fs), source_commit=commit,
                graphs=sorted(d.graph_kind.unique().tolist()) if "graph_kind" in d else None,
                R_values=sorted(d.R.unique().tolist()) if "R" in d else None,
                data_used="synthetic graphs generated in code (seeded); real graphs: Stanford3 (socfb-Stanford3.mtx, sha256 0f9a2035...), ego-Facebook (facebook_combined.txt.gz, sha256 125e84db...)",
                replicate_file="results/%s/part_*.npz keys '<cell>|<estimator>|<tau|tau1|tau0|se_hc|se_cl>'" % exp if glob.glob(os.path.join(RES, exp, "part_*.npz")) else None,
                dictionary="results/DATA_DICTIONARY.md", built=datetime.datetime.utcnow().isoformat() + "Z")
    json.dump(meta, open(os.path.join(TAB, f"{exp}_cells.meta.json"), "w"), indent=1, default=float)
    print(exp, len(d), "rows")
