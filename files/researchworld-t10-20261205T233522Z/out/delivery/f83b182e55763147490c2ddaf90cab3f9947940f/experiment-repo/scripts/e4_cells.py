"""Write results/e4_cells.csv: the E4 grid fixed by DESIGN v2-C (one row per predictor x cell, R=5000)."""
import csv, sys
sys.path.insert(0, ".")
CELLS = [(100, 300), (100, 1000), (300, 900), (300, 3000), (1000, 3000), (1000, 10000)]
rows = []
for r in csv.DictReader(open("results/e4_predictors.csv")):
    M = int(r["M"])
    for n, N in CELLS:
        if n + N > 0.25 * M: continue
        rows.append(dict(dataset="e4_" + r["name"], n=n, N=N, R=5000, learners="affine;spline;iso;add", headline=0))
with open("results/e4_cells.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(rows), "rows;", sum(r["R"] for r in rows), "reps")
