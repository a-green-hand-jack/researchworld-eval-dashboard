"""Build the three leaderboards (score matrices in percentage points) from the pinned public snapshots."""
import collections, json, os, re
from dataclasses import dataclass, field
import numpy as np
import pandas as pd


@dataclass
class Board:
    name: str
    S: np.ndarray           # M x n, points (0-100 scale of the board)
    models: list
    tasks: list
    n_items: np.ndarray = None   # evaluation items per task (for noise analysis), may be None
    meta: dict = field(default_factory=dict)
    scale_max: float = 100.0

    @property
    def M(self):
        return self.S.shape[0]

    @property
    def n(self):
        return self.S.shape[1]


# ------------------------------------------------------------------ HELM MMLU
def load_helm(root):
    """root = directory made by fetch_helm.py (HELM-MMLU v1.13.0). EM per (model, subject), 79 x 57."""
    gdir = os.path.join(root, "groups", "json")
    cols, items = {}, {}
    for f in sorted(os.listdir(gdir)):
        m = re.fullmatch(r"mmlu_(.+)_mmlu_\1_subject:\1\.json", f)
        if not m:
            continue
        d = json.load(open(os.path.join(gdir, f)))
        subj = m.group(1)
        hdr = [h["value"] for h in d["header"]]
        i = hdr.index("EM")
        cols[subj] = {r[0]["value"]: r[i]["value"] for r in d["rows"]}
        ie = hdr.index("# eval")
        ev = {r[ie]["value"] for r in d["rows"]}
        assert len(ev) == 1, (subj, ev)
        items[subj] = ev.pop()
    df = pd.DataFrame(cols)
    assert df.shape == (79, 57) and not df.isna().any().any(), df.shape
    df = df.sort_index()
    n_items = np.array([items[c] for c in df.columns], float)
    return Board("helm_mmlu", df.values * 100.0, list(df.index), list(df.columns), n_items,
                 meta={"source": "HELM MMLU release v1.13.0 (2025-01-10), metric EM"})


# ------------------------------------------------------------------ Open LLM Leaderboard
OLL_COLS = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]
OLL_GROUPS = {"BBH": "leaderboard_bbh_", "MATH Lvl 5": "leaderboard_math_", "GPQA": "leaderboard_gpqa_",
              "MUSR": "leaderboard_musr_", "MMLU-PRO": "leaderboard_mmlu_pro", "IFEval": "leaderboard_ifeval"}
OLL_SUBTASK_RE = r"leaderboard_(bbh_|gpqa_|math_.*_hard|musr_|ifeval|mmlu_pro)"
OLL_ITEMS = {"IFEval": 541, "BBH": 5761, "MATH Lvl 5": 1324, "GPQA": 1192, "MUSR": 756, "MMLU-PRO": 12032}


def load_oll_contents(path, normalized=True, drop_flagged=True):
    d = pd.read_parquet(path)
    if drop_flagged:
        d = d[~d["Flagged"]]
    d = d.drop_duplicates("fullname", keep="first").reset_index(drop=True)  # one row per model (best-known precision first row)
    cols = OLL_COLS if normalized else [c + " Raw" for c in OLL_COLS]
    S = d[cols].values.astype(float)
    if not normalized:
        S = S * 100.0
    return Board("oll6" + ("" if normalized else "_raw"), S, list(d["fullname"]), list(OLL_COLS),
                 np.array([OLL_ITEMS[c] for c in OLL_COLS], float),
                 meta={"source": "open-llm-leaderboard/contents @9c09a7ca (2025-03-20)", "table": d}), d


def load_oll_subtasks(contents_path, compact_path, drop_flagged=True):
    """39 sub-task scores (raw accuracy, points) per model; the result file per model is the one whose
    aggregates best reproduce the `contents` raw columns (the leaderboard re-evaluated some tasks in Oct 2024 / Feb 2025)."""
    d = pd.read_parquet(contents_path)
    if drop_flagged:
        d = d[~d["Flagged"]]
    d = d.drop_duplicates("fullname", keep="first").reset_index(drop=True)
    rs = [json.loads(l) for l in open(compact_path)]
    tasks = sorted({t for r in rs for t in r["tasks"] if re.match(OLL_SUBTASK_RE, t)})
    by = collections.defaultdict(list)
    for r in rs:
        by[r["model_name"]].append(r)

    def agg(r, pref):
        ks = [k for k in r["tasks"] if k.startswith(pref)]
        v = np.array([r["tasks"][k][0] for k in ks], float)
        n = np.array([r["tasks"][k][2] or np.nan for k in ks], float)
        return v.mean(), (v * n).sum() / n.sum()

    rows, models, errs, kept = [], [], [], []
    for i, row in d.iterrows():
        best = None
        for r in by.get(row.fullname, []):
            if not all(k in r["tasks"] for k in tasks):
                continue
            e = 0.0
            for c, pref in OLL_GROUPS.items():
                if c == "IFEval":
                    continue
                u, w = agg(r, pref)
                e = max(e, min(abs(u - row[c + " Raw"]), abs(w - row[c + " Raw"]) if np.isfinite(w) else 9))
            if best is None or e < best[0] - 1e-12 or (abs(e - best[0]) <= 1e-12 and r["path"] > best[1]["path"]):
                best = (e, r)
        if best is None:
            continue
        rows.append([best[1]["tasks"][k][0] * 100.0 for k in tasks])
        models.append(row.fullname); errs.append(best[0]); kept.append(i)
    S = np.array(rows)
    items = []
    # items per sub-task (from the last matched result's n-samples is not stored for all; use stored effective counts)
    nmap = {}
    for r in rs:
        for k, v in r["tasks"].items():
            if k in tasks and v[2]:
                nmap.setdefault(k, v[2])
    items = np.array([nmap.get(k, np.nan) for k in tasks], float)
    return Board("oll39", S, models, tasks, items,
                 meta={"source": "open-llm-leaderboard/results @aa81ecc3 (2025-03-15) matched to contents @9c09a7ca",
                       "match_err_max": float(np.max(errs)), "match_err_median": float(np.median(errs))}), d.loc[kept].reset_index(drop=True)


def top_n(board, n, rule_scores_vec):
    """Sub-board of the n highest models by the given score vector."""
    idx = np.argsort(-rule_scores_vec, kind="stable")[:n]
    return Board(board.name + f"_top{n}", board.S[idx], [board.models[i] for i in idx], board.tasks,
                 board.n_items, dict(board.meta), board.scale_max)
