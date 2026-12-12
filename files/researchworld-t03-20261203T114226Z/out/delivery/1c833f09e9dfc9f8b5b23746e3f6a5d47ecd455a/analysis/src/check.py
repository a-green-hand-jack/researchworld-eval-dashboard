"""Invariant checks on the delivered result tables (run after every build):  python3 check.py <results_dir>
Fails loudly (exit 1) on: duplicate keys, counts above their universe, repetitions differing from the design, missing promised columns."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import plan as PL, metrics as M

PROMISED = {"cells.csv": ["p_agree", "ci_lo", "ci_hi", "verdict", "chance_uniform", "chance_perm", "regime", "frac_random_budget", "N", "R", "m_eff"],
            "sweep.csv": ["eps", "threshold", "p_agree", "verdict", "model_class"]}


def main(out):
    bad = []; cells = pd.read_csv(f"{out}/cells.csv"); sweep = pd.read_csv(f"{out}/sweep.csv")
    for f, cols in PROMISED.items():
        df = cells if f == "cells.csv" else sweep
        for c in cols:
            if c not in df: bad.append(f"{f}: missing column {c}")
    key = ["table", "dataset", "model", "explainer", "m", "output_space", "instance_set"]
    if cells.duplicated(key).any(): bad.append("cells.csv: duplicate keys")
    if sweep.duplicated(key + ["eps", "threshold"]).any(): bad.append("sweep.csv: duplicate keys")
    if not set(cells.dataset) <= set(PL.DIM): bad.append("unknown dataset")
    h = cells[cells.table == "headline"]
    if (h.N > 300).any(): bad.append("headline N above the instances available")
    if (h.R != PL.R_HEAD).any(): bad.append(f"headline R != {PL.R_HEAD}: {h[h.R != PL.R_HEAD][['dataset','model','explainer','R']].values.tolist()}")
    g = cells[cells.table == "grid"]
    if len(g) and (g.N > PL.N_GRID).any(): bad.append("grid N above N_GRID")
    if len(g) and not g.R.isin([PL.R_GRID_LO, PL.R_GRID_HI]).all(): bad.append("grid R not in design values")
    for tb in ("stratified", "redrawn"):
        x = cells[cells.table == tb]
        if len(x) and (x.R != PL.R_HEAD).any(): bad.append(f"{tb} R != {PL.R_HEAD}")
    if len(cells[cells.table == "redrawn"]) and (cells[cells.table == "redrawn"].N > PL.N_REDRAW).any(): bad.append("redrawn N above N_REDRAW")
    if not set(cells.table) <= {"headline", "grid", "logit_calibration", "stratified", "redrawn"}: bad.append("unknown table value")
    for c in ("p_agree", "ci_lo", "ci_hi", "chance_uniform", "chance_perm"):
        if c in cells and ((cells[c] < -1e-9) | (cells[c] > 1 + 1e-9)).any(): bad.append(f"{c} outside [0,1]")
    if (cells.ci_lo > cells.p_agree + 1e-9).any() or (cells.ci_hi < cells.p_agree - 1e-9).any(): bad.append("p_agree outside its CI")
    for f in ("scaling", "equal_compute", "budget_needed", "models", "margin_curve", "margin_crossing", "dtrend", "dtrend_rule"):
        try: df = pd.read_csv(f"{out}/{f}.csv")
        except FileNotFoundError: continue
        if df.duplicated().any(): bad.append(f"{f}.csv: exact duplicate rows")
    if bad: print("CHECK FAILED:\n" + "\n".join(bad)); sys.exit(1)
    print("check ok:", len(cells), "cells,", len(sweep), "sweep rows")


if __name__ == "__main__":
    main(sys.argv[1])
