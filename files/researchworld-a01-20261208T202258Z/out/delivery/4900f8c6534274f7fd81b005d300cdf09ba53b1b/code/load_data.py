"""Load the pinned boards into score matrices. Data dirs given by env DATA_DIR (default /hutian/data)."""
import json, glob, os
import numpy as np, pandas as pd

DATA = os.environ.get("DATA_DIR", "/hutian/data")
OLLB_TASKS = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]


def load_helm():
    """HELM MMLU v1.13.0: returns (scores DataFrame models x 57 subjects in [0,1], n_eval DataFrame, official EM Series)."""
    sc, ne = {}, {}
    for f in sorted(glob.glob(f"{DATA}/helm_v1.13.0/groups__json__mmlu_mmlu_subject:*.json")):
        t = json.load(open(f))
        subj = os.path.basename(f).split("subject:")[1][:-5]
        hdr = [h["value"] for h in t["header"]]
        iem, ine = hdr.index("EM"), hdr.index("# eval")
        sc[subj] = {r[0]["value"]: r[iem].get("value") for r in t["rows"]}
        ne[subj] = {r[0]["value"]: r[ine].get("value") for r in t["rows"]}
    sc, ne = pd.DataFrame(sc), pd.DataFrame(ne)
    t = json.load(open(f"{DATA}/helm_v1.13.0/groups__json__mmlu_mmlu.json"))
    iem = [h["value"] for h in t["header"]].index("EM")
    off = pd.Series({r[0]["value"]: r[iem].get("value") for r in t["rows"]})
    return sc, ne, off


def load_ollb():
    d = pd.read_parquet(f"{DATA}/contents.parquet")
    return d
