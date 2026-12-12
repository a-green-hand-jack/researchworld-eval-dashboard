"""Combine finished shards of an experiment into results/<exp>.parquet (one row per graph instance x scenario x
replicate, estimators as columns) and write results/summary/<exp>_cells.csv (one row per condition x estimator:
bias, SD, RMSE, relative RMSE, coverage, ... with Monte-Carlo SEs).
Usage: python code/scripts/summarize.py E1 [E2 ...]   (default: all experiments whose shards are complete)"""
import glob, os, sys
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "analysis")]
import numpy as np, pandas as pd
from netgate import experiments
import common

ROOT = os.environ.get("NETGATE_RESULTS", os.path.join(HERE, "..", "..", "results"))
CELL_COLS_PREFIX = ("o_", "g_", "s_")


def nominal(exp, tasks):
    """Nominal (pre-LCC) n and graph descriptor per task index, regenerated from the experiment definition."""
    rows = []
    for i, t in enumerate(tasks):
        g = t["graph"]
        rows.append(dict(task=i, n_nom=g.get("n", 2000), deg_nom=g.get("deg", 10)))
    return pd.DataFrame(rows)


def combine(exp):
    tasks = experiments.EXPS[exp]()
    files = sorted(glob.glob(os.path.join(ROOT, "shards", exp, "*.parquet")))
    done = {int(os.path.basename(f)[:5]) for f in files}
    missing = sorted(set(range(len(tasks))) - done)
    if missing:
        print(f"{exp}: {len(missing)}/{len(tasks)} shards missing (first: {missing[:5]}); skipped")
        return None
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    df = df.merge(nominal(exp, tasks), on="task")
    df.insert(0, "exp", exp)
    return df


def main(exps):
    os.makedirs(os.path.join(ROOT, "summary"), exist_ok=True)
    for exp in exps:
        df = combine(exp)
        if df is None:
            continue
        df.to_parquet(os.path.join(ROOT, f"{exp}.parquet"), compression="zstd")
        L = common.to_long(df)
        by = [c for c in df.columns if c.startswith(CELL_COLS_PREFIX)] + ["graph", "design", "graph_err", "n_nom", "deg_nom", "scen"]
        S = common.summarize(L, by)
        S.insert(0, "exp", exp)
        S.to_csv(os.path.join(ROOT, "summary", f"{exp}_cells.csv"), index=False)
        print(f"{exp}: {len(df)} rows -> {len(S)} cells")


if __name__ == "__main__":
    main(sys.argv[1:] or list(experiments.EXPS))
