"""Measured compute per block: the wall-clock seconds each run recorded for itself (`seconds` in its run file; one single-threaded process per run: OMP/OPENBLAS threads = 1),
summed per raw directory.   python analysis/cpu_hours.py WORKDIR OUT.csv   Aggregation, pilots and the make_diag/predict_bias analyses are not included."""
import glob
import os
import pickle
import sys

import pandas as pd

BLOCKS = [("raw", "frozen grid (R1-R9), Tier G"), ("rawS", "frozen runs rerun with the bz functional"), ("rawA", "Tier A learners, 14 cells"),
          ("rawX", "extension X: degree-corrected SBM, weak-mixing SBM, cluster designs on real graphs"), ("rawF", "extension F: fine s grid"),
          ("rawG", "extension G: convex mirror (g)"), ("rawP", "extension P: fine p grid at d = 20"), ("rawZ", "extension Z: low-baseline runs"),
          ("rawD", "rerun with the cubic-curvature arrays (P6/P7 inputs)"), ("rawC", "confirmatory block for P6/P7 (conf_*), incl. (g) p grid"),
          ("rawL", "extension L: s = 0.02, 0.05 at d = 5")]


def main(work, out):
    rows = []
    for d, what in BLOCKS:
        fs = glob.glob(os.path.join(work, d, "*.pkl"))
        if not fs:
            continue
        s = [float(pickle.load(open(f, "rb"))["seconds"]) for f in fs]
        rows.append(dict(block=d, what=what, n_runs=len(fs), cpu_hours=sum(s) / 3600, max_run_minutes=max(s) / 60))
    t = pd.DataFrame(rows)
    t.loc[len(t)] = dict(block="total", what="", n_runs=int(t.n_runs.sum()), cpu_hours=t.cpu_hours.sum(), max_run_minutes=t.max_run_minutes.max())
    t.to_csv(out, index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
