"""Loading and flattening result files (jsonl) into a pandas DataFrame."""
import json, os
import numpy as np
import pandas as pd

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def load(exp, curves=False):
    rows = []
    for line in open(os.path.join(RES, exp + ".jsonl")):
        r = json.loads(line)
        c = r["cfg"]
        row = dict(c)
        row.update(N=r["n_params"], T_train=r["T_train"], T_val=r["T_val"], final_train=r["final_train_acc"],
                   final_val=r["final_val_acc"], max_val=r["max_val_acc"], last_step=r["last_step"], wall=r["wall"],
                   rev=r["rev"], key=r["key"])
        row["frac"] = c["n_train"] / c["p"] ** 2
        if curves:
            row["curves"] = {k: r[k] for k in ["steps", "train_acc", "val_acc", "train_loss", "val_loss", "pnorm"]}
        rows.append(row)
    df = pd.DataFrame(rows)
    df["T_train"] = pd.to_numeric(df.T_train, errors="coerce").astype(float)
    df["T_val"] = pd.to_numeric(df.T_val, errors="coerce").astype(float)
    df["gen"] = df.T_val.notna()
    df["fit"] = df.T_train.notna()
    df["delay"] = df.T_val - df.T_train
    df["logratio"] = np.log10(df.T_val / df.T_train)
    return df
