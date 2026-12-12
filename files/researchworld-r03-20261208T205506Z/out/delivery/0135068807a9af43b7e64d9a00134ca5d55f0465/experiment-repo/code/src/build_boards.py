"""Build the dense score matrices ("boards") used by the experiments.
usage: python3 -I build_boards.py DATA_DIR OUT_DIR     (DATA_DIR holds mteb_long.parquet and the pinned downloads)
Each board is saved as CSV: scores (models x tasks), plus meta CSVs (task categories, model families, dates).
Board definitions are fixed here, before any result is computed:
  mteb_eng   : MTEB(eng, v2) suite tasks (34 present in the pinned results) x all models with every task
  mteb_mult  : MTEB(Multilingual, v2) tasks (104) x all models with every task
  mteb_eng_clean : mteb_eng without models whose mean z-score over tasks is below the median by > 3 MAD
                   (broken / near-zero submissions); a sensitivity board, not the primary one.
Family rule (fixed before the run): family = Hugging Face namespace (text before '__' in the results directory name),
lower-cased.
"""
import sys, os, json
import numpy as np, pandas as pd

def family(m):
    return m.split("__")[0].lower()

def save(out, name, X, cat, extra_meta=None):
    os.makedirs(out, exist_ok=True)
    X.to_csv(f"{out}/{name}_scores.csv")
    pd.DataFrame({"task": X.columns, "category": [cat[t] for t in X.columns]}).to_csv(f"{out}/{name}_tasks.csv", index=False)
    mm = pd.DataFrame({"model": X.index, "family": [family(m) for m in X.index]})
    if extra_meta is not None:
        mm = mm.merge(extra_meta, on="model", how="left")
    mm.to_csv(f"{out}/{name}_models.csv", index=False)
    print(name, X.shape, "families", mm.family.nunique())

if __name__ == "__main__":
    data, out = sys.argv[1:3]
    d = pd.read_parquet(f"{data}/mteb_long.parquet")
    tm = pd.read_csv("results/boards/mteb_task_meta.csv").set_index("task")
    X = d.pivot_table(index="model", columns="task", values="score")
    meta = d.groupby("model").agg(release_date=("release_date", "first"), revision=("revision", "first")).reset_index()
    for name, suite in [("mteb_eng", "MTEB(eng, v2)"), ("mteb_mult", "MTEB(Multilingual, v2)")]:
        tasks = [t for t in tm.index[tm[suite]] if t in X.columns]
        D = X[tasks].dropna()
        save(out, name, D, tm.type.to_dict(), meta)
        if name == "mteb_eng":
            z = (D - D.mean()) / D.std()
            s = z.mean(1)
            mad = (s - s.median()).abs().median() * 1.4826
            keep = s >= s.median() - 3 * mad
            save(out, "mteb_eng_clean", D[keep], tm.type.to_dict(), meta)
            print("dropped", list(D.index[~keep]))
