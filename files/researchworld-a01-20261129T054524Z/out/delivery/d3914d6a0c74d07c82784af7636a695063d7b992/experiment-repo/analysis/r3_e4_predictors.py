"""R3 (gap sufficiency) and E4 (predictors) of the minimal boost B*, on the points unit of the R5 runs.

The response is log B*_A(t) for each rule A and each target t with a finite B* > 0 (a target already first has no
price; an infeasible target has none). Within each board, the response and the predictors are standardised by the
board's own mean and standard deviation, so the boards enter on one scale and the test has no free intercept.
Predictors (rule A's own score):
- gap: max over rivals k of score_A(k) - score_A(t), divided by the board's standard deviation of score_A;
- disp_t: the standard deviation of t's scores over tasks, divided by the board's mean over models of that quantity;
- disp_L: the same for the best rival on rule A (the leader);
- corr_tL: Pearson correlation across tasks between the target's and the leader's score profiles (task-score
  correlation, the diversity predictor of the Brief's E4).
R3 (pre-registered in the Brief): log B* within a rule is predicted from the gap alone, fitted on HELM and tested on
the Open LLM Leaderboard boards; the gap is sufficient if it explains at least 90% of the variance of log B* out of
sample. The out-of-sample R^2 is 1 - SSE / SST on the test board's standardised response (SST about its own mean).
E4 adds disp_t and disp_L, then corr_tL, to the gap; reported with the same out-of-sample R^2. HELM is also scored by
leave-one-out.
Rules whose R5 points file is still incomplete for a board are skipped there and listed in the output.
Writes results/r3_e4_predictors.csv and results/r3_e4_predictors.txt.
Run: python3 r3_e4_predictors.py (after r5_units.py has written the points files for the boards).
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rules import SCORE, score_mean  # noqa: E402

RES = os.path.join(HERE, "results")
BOARDS = ["helm", "ollb", "ollb_sub"]
RULES = ["mean", "median", "maximin", "mean_rank", "plurality", "win_rate", "copeland"]
BOARD_RULES = {"helm": ["mean", "median", "maximin", "mean_rank", "plurality", "win_rate", "copeland"],
               "ollb": ["mean", "maximin", "plurality", "win_rate", "copeland"],
               "ollb_sub": ["mean", "maximin", "median", "mean_rank", "plurality", "win_rate", "copeland"]}
TOP_K = {"helm": None, "ollb": 30, "ollb_sub": 30}  # None: every model


def board_data(board):
    """Scores S (models x tasks), model names and the official aggregate, the same for every rule."""
    if board == "helm":
        from load_helm import load
        d = load()
        return d["scores"], d["models"], score_mean(d["scores"])
    if board == "ollb":
        from load_ollb import load
        d = load()
        return d["scores"], d["models"], score_mean(d["scores"])
    from load_ollb_sub import load
    d = load()
    return d["leaves"], d["models"], d["meta"]["average"].to_numpy(dtype=float)


def features(S, names, rule, targets):
    """gap, disp_t, disp_L of each target, on the board's own scale for the rule."""
    sc = SCORE[rule](S)
    sd_sc = sc.std()
    sd_row = S.std(axis=1)
    sd_row_mean = sd_row.mean()
    rows = []
    for g in targets:
        rivals = np.delete(np.arange(len(sc)), g)
        lead = rivals[np.argmax(sc[rivals])]
        rows.append({"target": names[g], "gap": (sc[lead] - sc[g]) / sd_sc,
                     "disp_t": sd_row[g] / sd_row_mean, "disp_L": sd_row[lead] / sd_row_mean,
                     "corr_tL": np.corrcoef(S[g], S[lead])[0, 1]})
    return pd.DataFrame(rows)


def load_price(board, rule, n_targets):
    """Points-unit B* of each target, or None while the R5 file of this board and rule is incomplete."""
    path = os.path.join(RES, f"r5_{board}_points__{rule}.csv")
    if not os.path.exists(path):
        return None
    df = pd.read_csv(path)
    if len(df) < n_targets:
        return None
    df["bstar"] = pd.to_numeric(df["bstar"], errors="coerce")
    return df[["target", "bstar"]]


def standardise(X):
    """Centre and scale by the board's own mean and sd; a constant column (e.g. the leader is the same model for
    every top-K target) is only centred, so it carries no information and its coefficient does not move the fit."""
    X = np.asarray(X, dtype=float)
    sd = X.std(axis=0)
    return (X - X.mean(axis=0)) / np.where(sd > 0, sd, 1.0)


def fit(X, y):
    A = np.column_stack([np.ones(len(X)), X])
    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
    return beta


def predict(beta, X):
    return np.column_stack([np.ones(len(X)), X]) @ beta


def r2(y, yhat):
    sse = float(((y - yhat) ** 2).sum())
    sst = float(((y - y.mean()) ** 2).sum())
    return 1 - sse / sst if sst > 0 else np.nan


def main():
    boards = {}
    for board in BOARDS:
        S, names, official = board_data(board)
        order = np.argsort(-official)
        targets = order if TOP_K[board] is None else order[:TOP_K[board]]
        boards[board] = (S, names, targets)
    out, notes = [], []
    for rule in RULES:
        sets = {}
        for board in BOARDS:
            if rule not in BOARD_RULES[board]:
                continue
            S, names, targets = boards[board]
            price = load_price(board, rule, len(targets))
            if price is None:
                notes.append(f"{board} {rule}: R5 points file incomplete; skipped")
                continue
            feats = features(S, names, rule, targets).merge(price, on="target", how="left")
            feats = feats[np.isfinite(feats["bstar"]) & (feats["bstar"] > 0)].reset_index(drop=True)
            feats["y"] = np.log(feats["bstar"])
            sets[board] = feats
        if "helm" not in sets:
            continue
        for label, cols in [("gap", ["gap"]), ("gap+dispersion", ["gap", "disp_t", "disp_L"]),
                            ("gap+dispersion+correlation", ["gap", "disp_t", "disp_L", "corr_tL"])]:
            tr = sets["helm"]
            X = standardise(tr[cols])
            y = ((tr["y"] - tr["y"].mean()) / tr["y"].std()).to_numpy()
            loo = np.empty(len(y))
            for i in range(len(y)):
                keep = np.arange(len(y)) != i
                loo[i] = predict(fit(X[keep], y[keep]), X[i:i + 1])[0]
            out.append({"rule": rule, "predictors": label, "test": "helm leave-one-out", "n": len(y),
                        "r2_out_of_sample": r2(y, loo)})
            beta = fit(X, y)
            for board in ["ollb", "ollb_sub"]:
                if board not in sets:
                    continue
                te = sets[board]
                Xt = standardise(te[cols])
                yt = ((te["y"] - te["y"].mean()) / te["y"].std()).to_numpy()
                out.append({"rule": rule, "predictors": label, "test": f"{board} (fit on helm)", "n": len(yt),
                            "r2_out_of_sample": r2(yt, predict(beta, Xt))})
    res = pd.DataFrame(out)
    res.to_csv(os.path.join(RES, "r3_e4_predictors.csv"), index=False)
    text = res.to_string(index=False, float_format=lambda v: f"{v:.3f}") + "\n"
    text += "\n".join(notes) + ("\n" if notes else "")
    with open(os.path.join(RES, "r3_e4_predictors.txt"), "w") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
