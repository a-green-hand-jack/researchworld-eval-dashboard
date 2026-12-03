"""Data layer: score matrices for the three arenas.

Every loader returns a `Board`: models x tasks matrix S in [0,1], names, task names,
task families (for blocked bootstraps), per-cell standard errors (or NaN), and the
leaderboard's own aggregate (status quo) when it is published.
"""
import glob
import json
import os
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

DATA = os.environ.get("LB_DATA", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"))

OLL_CONTENTS_SHA = "9c09a7cae43334062a82cb164f2ef255013dafa2"
OLL_RESULTS_SHA = "aa81ecc38fdc5708254b833923368970efdf5ef5"


@dataclass
class Board:
    name: str
    S: np.ndarray                  # M x n scores in [0,1] (task units of the arena)
    models: list
    tasks: list
    family: list                   # family label per task (block for bootstrap)
    se: np.ndarray = None          # M x n standard errors (NaN if unknown)
    official: np.ndarray = None    # M, the leaderboard's own aggregate
    meta: pd.DataFrame = None      # per-model metadata (index = models)
    extra: dict = field(default_factory=dict)

    @property
    def M(self):
        return self.S.shape[0]

    @property
    def n(self):
        return self.S.shape[1]


# ----------------------------------------------------------------- OLL contents
OLL6 = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]


def load_oll_contents(drop_flagged=False):
    d = pd.read_parquet(f"{DATA}/oll_contents/data/train-00000-of-00001.parquet")
    d = d.drop_duplicates("fullname", keep="first") if d.fullname.duplicated().any() else d
    if drop_flagged:
        d = d[~d.Flagged]
    S = d[[c + " Raw" for c in OLL6]].to_numpy(float)
    norm = d[OLL6].to_numpy(float) / 100.0      # normalised units used by the official average
    ok = np.isfinite(norm).all(1)
    d, norm, S = d[ok], norm[ok], S[ok]
    # the leaderboard's own units: normalised scores; official aggregate = their mean (x100 -> 'Average')
    meta = d.set_index("fullname")
    return Board("oll_contents", norm, list(d.fullname), OLL6, OLL6,
                 se=None, official=d["Average ⬆️"].to_numpy(float) / 100.0, meta=meta,
                 extra={"raw": S})


# ----------------------------------------------------------------------- HELM
def load_helm(subdir=None):
    p = f"{DATA}/helm/groups__mmlu.json"
    tabs = json.load(open(p))
    allt = tabs[0]
    subj = [t for t in tabs[1:]]
    models = [r[0]["value"] for r in allt["rows"]]
    tasks, S, NE = [], [], []
    for t in subj:
        h = [c["value"] for c in t["header"]]
        iem, inev = h.index("EM"), h.index("# eval")
        rows = {r[0]["value"]: r for r in t["rows"]}
        S.append([rows[m][iem].get("value", np.nan) if m in rows else np.nan for m in models])
        NE.append([rows[m][inev].get("value", np.nan) if m in rows else np.nan for m in models])
        tasks.append(t["title"].replace("subject: ", ""))
    S = np.array(S, float).T
    NE = np.array(NE, float).T
    se = np.sqrt(np.clip(S * (1 - S), 1e-6, None) / NE)   # binomial SE per subject cell
    h = [c["value"] for c in allt["header"]]
    allem = np.array([r[h.index("EM")].get("value", np.nan) for r in allt["rows"]], float)
    # per-subject 'family' = MMLU category (STEM / humanities / social / other)
    return Board("helm_mmlu", S, models, tasks, [helm_family(t) for t in tasks], se=se,
                 official=allem, extra={"n_eval": NE})


_STEM = {"abstract_algebra", "anatomy", "astronomy", "college_biology", "college_chemistry",
         "college_computer_science", "college_mathematics", "college_physics", "computer_security",
         "conceptual_physics", "electrical_engineering", "elementary_mathematics",
         "high_school_biology", "high_school_chemistry", "high_school_computer_science",
         "high_school_mathematics", "high_school_physics", "high_school_statistics",
         "machine_learning"}
_HUM = {"formal_logic", "high_school_european_history", "high_school_us_history",
        "high_school_world_history", "international_law", "jurisprudence", "logical_fallacies",
        "moral_disputes", "moral_scenarios", "philosophy", "prehistory", "professional_law",
        "world_religions"}
_SOC = {"econometrics", "high_school_geography", "high_school_government_and_politics",
        "high_school_macroeconomics", "high_school_microeconomics", "high_school_psychology",
        "human_sexuality", "professional_psychology", "public_relations", "security_studies",
        "sociology", "us_foreign_policy"}


def helm_family(t):
    return "stem" if t in _STEM else "humanities" if t in _HUM else "social" if t in _SOC else "other"


# ------------------------------------------------------------------- OLL leaf arena
BBH_B = {  # chance level (1 / #choices) per BBH subtask, recovered from `contents` and equal to 1/#options
    "boolean_expressions": 1 / 2, "causal_judgement": 1 / 2, "date_understanding": 1 / 6,
    "disambiguation_qa": 1 / 3, "formal_fallacies": 1 / 2, "geometric_shapes": 1 / 11, "hyperbaton": 1 / 2,
    "logical_deduction_five_objects": 1 / 5, "logical_deduction_seven_objects": 1 / 7,
    "logical_deduction_three_objects": 1 / 3, "movie_recommendation": 1 / 6, "navigate": 1 / 2,
    "object_counting": 1 / 19, "penguins_in_a_table": 1 / 5, "reasoning_about_colored_objects": 1 / 18,
    "ruin_names": 1 / 6, "salient_translation_error_detection": 1 / 6, "snarks": 1 / 2,
    "sports_understanding": 1 / 2, "temporal_sequences": 1 / 4,
    "tracking_shuffled_objects_five_objects": 1 / 5, "tracking_shuffled_objects_seven_objects": 1 / 7,
    "tracking_shuffled_objects_three_objects": 1 / 3, "web_of_lies": 1 / 2}
MUSR_B = {"murder_mysteries": 1 / 2, "object_placements": 1 / 5, "team_allocation": 1 / 3}


def _leaf_info():
    """leaf column -> (group, lower bound)"""
    info = {}
    for k, b in BBH_B.items():
        info[f"leaderboard_bbh_{k}"] = ("BBH", b)
    for k in ("diamond", "extended", "main"):
        info[f"leaderboard_gpqa_{k}"] = ("GPQA", 0.25)
    info["leaderboard_ifeval"] = ("IFEval", 0.0)
    for k in ("algebra", "counting_and_prob", "geometry", "intermediate_algebra", "num_theory", "prealgebra", "precalculus"):
        info[f"leaderboard_math_{k}_hard"] = ("MATH", 0.0)
    info["leaderboard_mmlu_pro"] = ("MMLU-PRO", 0.1)
    for k, b in MUSR_B.items():
        info[f"leaderboard_musr_{k}"] = ("MUSR", b)
    return info


def load_oll_leaf(parsed=None, drop_flagged=False):
    """Main arena: 39 leaf tasks in the leaderboard's own normalised units.
    For each model the evaluation file reproducing the `contents` snapshot's Average best is used."""
    parsed = parsed or f"{DATA}/oll_results_parsed.parquet"
    df = pd.read_parquet(parsed)
    c = pd.read_parquet(f"{DATA}/oll_contents/data/train-00000-of-00001.parquet").drop_duplicates("fullname").set_index("fullname")
    info = _leaf_info()
    leaves = list(info)
    # weights of the official aggregator over leaves (mean of 6 groups; GPQA, MATH pooled by n; BBH, MUSR flat)
    n_by = {l: np.nanmedian(df[l + "__n"].values) for l in leaves}
    groups = ["IFEval", "BBH", "MATH", "GPQA", "MUSR", "MMLU-PRO"]
    w = np.zeros(len(leaves))
    for g in groups:
        idx = [i for i, l in enumerate(leaves) if info[l][0] == g]
        if g in ("GPQA", "MATH"):
            nn = np.array([n_by[leaves[i]] for i in idx]); w[idx] = nn / nn.sum() / 6
        else:
            w[idx] = 1.0 / len(idx) / 6
    b = np.array([info[l][1] for l in leaves])
    raw = df[leaves].to_numpy(float)
    norm = np.clip((raw - b) / (1 - b), 0, 1)
    avg = norm @ w
    df = df.assign(_avg=avg)
    df = df[df.model_name.isin(c.index) & np.isfinite(norm).all(1)].copy()
    df["_err"] = (df._avg - c.loc[df.model_name, "Average ⬆️"].values / 100).abs().values
    df = df.sort_values(["model_name", "_err", "date"], ascending=[True, True, False])
    pick = df.groupby("model_name").head(1).reset_index(drop=True)
    meta = c.loc[pick.model_name]
    keep = ~meta.Flagged.values if drop_flagged else np.ones(len(pick), bool)
    pick, meta = pick[keep].reset_index(drop=True), meta[keep]
    S = np.clip((pick[leaves].to_numpy(float) - b) / (1 - b), 0, 1)
    se = np.stack([pick[l + "__se"].to_numpy(float) / (1 - info[l][1]) for l in leaves], 1)
    fam = [info[l][0] for l in leaves]
    off_contents = meta["Average ⬆️"].to_numpy(float) / 100
    off = S @ w                         # status quo used in the study (self-consistent with S)
    return Board("oll_results", S, list(pick.model_name), [l.replace("leaderboard_", "") for l in leaves], fam,
                 se=se, official=off, meta=meta,
                 extra={"w": w, "raw": pick[leaves].to_numpy(float), "weights_note": "official = mean of 6 groups",
                        "official_contents": off_contents,
                        "agg_err": float(np.abs(off - off_contents).max()),
                        "agg_exact_frac": float((np.abs(off - off_contents) < 1e-6).mean())})


def load_oll_subset(sub):
    """Sub-leaderboards of the OLL `results` board used by the crowded-top sensitivity: all | no_merge | base_only."""
    import dataclasses
    b = load_oll_leaf()
    m = b.meta
    if sub == "all":
        keep = np.ones(len(m), bool)
    elif sub == "no_merge":
        keep = ~m["Merged"].astype(bool).values & ~m["Type"].str.contains("merges").values
    elif sub == "base_only":
        keep = m["Type"].isin(["🟢 pretrained", "🟩 continuously pretrained"]).values & ~m["Merged"].astype(bool).values
    else:
        raise ValueError(sub)
    idx = np.where(keep)[0]
    w = np.array(b.extra["w"])
    return dataclasses.replace(b, S=b.S[idx], models=[b.models[i] for i in idx], se=b.se[idx], meta=m.iloc[idx],
                               official=b.S[idx] @ w, name=f"oll_{sub}")
