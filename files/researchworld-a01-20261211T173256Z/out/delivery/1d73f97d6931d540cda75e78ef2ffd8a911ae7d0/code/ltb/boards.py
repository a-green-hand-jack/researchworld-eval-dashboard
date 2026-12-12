"""Load the analysis boards written by build_boards.py (CSV in data/boards). All scores in points (0-100)."""
import os
import numpy as np, pandas as pd

BOARDS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data", "boards")
OLB_BENCH = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]


class Board:
    def __init__(self, name, S, models, tasks, n_items=None, meta=None, weights=None):
        self.name, self.S, self.models, self.tasks = name, np.asarray(S, float), list(models), list(tasks)
        self.n_items = None if n_items is None else np.asarray(n_items, float)
        self.meta = meta; self.weights = weights
        self.N, self.m = self.S.shape

    def official(self):
        """Official aggregate (macro mean for both HELM MMLU and the Open LLM Leaderboard)."""
        return self.S.mean(axis=1)

    def subset_tasks(self, idx):
        idx = list(idx)
        return Board(self.name, self.S[:, idx], self.models, [self.tasks[i] for i in idx],
                     None if self.n_items is None else self.n_items[idx], self.meta, None if self.weights is None else self.weights[idx])

    def subset_models(self, idx):
        idx = list(idx)
        return Board(self.name, self.S[idx], [self.models[i] for i in idx], self.tasks, self.n_items,
                     None if self.meta is None else self.meta.iloc[idx].reset_index(drop=True), self.weights)


def load_helm(d=BOARDS_DIR):
    H = pd.read_csv(os.path.join(d, "helm_scores.csv"), index_col=0)
    ne = pd.read_csv(os.path.join(d, "helm_neval.csv"), index_col=0)["n_eval"]
    meta = pd.DataFrame({"fullname": H.index, "family": [n.split(" ")[0] for n in H.index]})
    return Board("helm", H.values * 100, H.index, H.columns, ne.loc[H.columns].values, meta)


def _olb_slice(df, exclude=True):
    df = df.copy()
    if exclude:
        df = df[(~df["Merged"]) & (~df["Flagged"]) & (df["Available on the hub"])]
    df = df.sort_values(["Submission Date", "Average ⬆️"]).drop_duplicates("fullname", keep="last")
    return df.reset_index(drop=True)


def _family(base, fullname):
    org = fullname.split("/")[0]
    return org


def load_olb_main(d=BOARDS_DIR, exclude=True):
    df = _olb_slice(pd.read_csv(os.path.join(d, "olb_main.csv")), exclude)
    meta = df.drop(columns=OLB_BENCH)
    meta["family"] = [f.split("/")[0] for f in df.fullname]
    return Board("olb6" + ("" if exclude else "_all"), df[OLB_BENCH].values, df.fullname, OLB_BENCH, None, meta)


def load_olb_fine(d=BOARDS_DIR, exclude=True, consistent_only=True):
    """37 tasks (BBH 24, MUSR 3, MATH 7, GPQA, IFEval, MMLU-PRO) for the models whose rebuilt benchmark scores equal the official
    `contents` scores; `weights` are the within-benchmark weights that make the hierarchical mean equal to the official mean."""
    fine = pd.read_csv(os.path.join(d, "olb_fine.csv")); fm = pd.read_csv(os.path.join(d, "olb_fine_meta.csv"))
    main = pd.read_csv(os.path.join(d, "olb_main.csv"))
    main = main.drop_duplicates("fullname")
    df = fine.merge(main[["fullname", "Merged", "Flagged", "Available on the hub", "Submission Date", "Average ⬆️", "#Params (B)",
                          "Type", "Base Model", "Official Providers"]], on="fullname", how="left")
    if consistent_only: df = df[df.consistent]
    df = df.dropna(subset=list(fm.task))
    df = _olb_slice(df, exclude)
    tasks = list(fm.task)
    grp = fm.group.values; w = np.zeros(len(tasks))
    for g in OLB_BENCH:
        idx = np.nonzero(grp == g)[0]
        if g == "MATH Lvl 5": w[idx] = fm.math_weight.values[idx] / 6
        else: w[idx] = 1.0 / len(idx) / 6
    meta = df.drop(columns=tasks)
    meta["family"] = [f.split("/")[0] for f in df.fullname]
    b = Board("olb_fine" + ("" if exclude else "_all"), df[tasks].values, df.fullname, tasks, fm.n_items.values, meta, w)
    b.groups = grp
    return b
