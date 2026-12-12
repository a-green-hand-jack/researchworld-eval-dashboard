"""Seconds per run per (dataset, model, estimator, budget): measured end to end for the model-evaluation part of a run
(m coalitions x K=50 background rows through the fitted model, one core) + the estimator's own cost on a value table.
usage: timing.py DATASET -> results/timing_DATASET.csv   (median of 3; host load recorded in the file)
A run's model cost: the estimator asks for m coalitions; each is a mean over K background rows. Same cost for all three estimators
at equal m (they differ in estimator overhead only)."""
import os, sys, time, pickle
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src")); sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from shapstab import estimators as E
from run_cell import budget_grid, load_tables, EST

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")


def main(name):
    prep = pickle.load(open(f"{WORK}/prep/{name}.pkl", "rb")); d = prep["d"]; B = prep["B"]
    budgets = budget_grid(d); K = len(B); rows = []
    load = os.getloadavg()[0]
    for kind, m in prep["models"].items():
        x = prep["inst"][kind]["X"][0]
        rng = np.random.default_rng(0)
        for mb in budgets:
            masks = rng.random((int(mb), d)) < 0.5
            ts = []
            for _ in range(3):
                t = time.perf_counter()
                R_ = np.where(masks[:, None, :], x[None, None, :], B[None, :, :]).reshape(-1, d)
                m.predict(R_)
                ts.append(time.perf_counter() - t)
            rows.append((name, kind, "model_evals", int(mb), float(np.median(ts)), load))
    # estimator overhead on a value table of the first model (does not depend on the model)
    V = np.random.default_rng(1).standard_normal((1, 1 << d)) * 0.1   # overhead does not depend on the values
    for e in EST:
        for mb in budgets:
            ts = []
            for r in range(5):
                t = time.perf_counter(); E.run_estimators(V[0], d, np.array([mb]), r, (e,)); ts.append(time.perf_counter() - t)
            rows.append((name, "all", e, int(mb), float(np.median(ts)), load))
    pd.DataFrame(rows, columns=["dataset", "model", "component", "budget", "seconds_median", "host_load1m_at_start"]).to_csv(
        os.path.join(os.path.dirname(__file__), "..", "results", f"timing_{name}.csv"), index=False)


if __name__ == "__main__":
    main(sys.argv[1])
