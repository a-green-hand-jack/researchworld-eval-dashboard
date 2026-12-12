"""Write results/e3_cells.csv: the E3 grid fixed by DESIGN.md section 3."""
import csv
import sys
sys.path.insert(0, ".")
POOL = dict(forest=1596, galaxies=16743, alphafold=10802, gene_expression=61150, census_income=380091,
            census_healthcare=318215, census_education=318215)
HASX = {"alphafold", "census_income", "census_healthcare", "census_education"}
HEAD = dict(forest=(100, 300), alphafold=(1000, 1000), galaxies=(1000, 3000), gene_expression=(1000, 10000),
            census_income=(1000, 30000), census_healthcare=(1000, 30000), census_education=(1000, 30000))
rows, strat_rows = [], []
for ds, M in POOL.items():
    ns = [50, 100] if ds == "forest" else [50, 100, 300, 1000]
    rs = [1, 3] if ds == "forest" else [1, 3, 10, 30]
    for n in ns:
        for r in rs:
            N = n * r
            if n + N > 0.25 * M: continue
            L = ["affine", "quad", "spline", "iso"] + (["add"] if ds in HASX else []) + ["strat"]
            head = HEAD[ds] == (n, N)
            rows.append(dict(dataset=ds, n=n, N=N, R=10000, learners=";".join(L), headline=int(head)))
            # RC6: stratppi rerun with the weight-noise variance (strat-only file; same draws as the full-list file)
            strat_rows.append(dict(dataset=ds, n=n, N=N, R=10000, learners="strat", headline=int(head)))
            if head:  # gbm only in the headline cell, R=2000
                rows.append(dict(dataset=ds, n=n, N=N, R=2000, learners="gbm", headline=1))
rows += strat_rows
with open("results/e3_cells.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(rows), "rows;", sum(r["R"] * 1 for r in rows), "reps")
