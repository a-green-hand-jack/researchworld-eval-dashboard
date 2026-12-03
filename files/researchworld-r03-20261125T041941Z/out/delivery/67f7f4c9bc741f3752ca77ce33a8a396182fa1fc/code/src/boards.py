"""Construct boards (matrix, family rule, dates, practitioner order) from the processed data."""
import json, re, os
import numpy as np, pandas as pd
from protocol import Board

DP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data_proc")

MMLU_CATS = {
    "stem": "abstract_algebra astronomy college_biology college_chemistry college_computer_science college_mathematics college_physics computer_security conceptual_physics electrical_engineering elementary_mathematics high_school_biology high_school_chemistry high_school_computer_science high_school_mathematics high_school_physics high_school_statistics machine_learning".split(),
    "humanities": "formal_logic high_school_european_history high_school_us_history high_school_world_history international_law jurisprudence logical_fallacies moral_disputes moral_scenarios philosophy prehistory professional_law world_religions".split(),
    "social": "econometrics high_school_geography high_school_government_and_politics high_school_macroeconomics high_school_microeconomics high_school_psychology human_sexuality professional_psychology public_relations security_studies sociology us_foreign_policy".split(),
    "other": "anatomy business_ethics clinical_knowledge college_medicine global_facts human_aging management marketing medical_genetics miscellaneous nutrition professional_accounting professional_medicine virology".split(),
}
FAMILY_KEYS = [  # ordered; first match on the lower-cased model name (after the org) wins
    ("llama-2|llama2", "llama2"), ("llama-3|llama3|meta-llama-3", "llama3"), ("codellama|code-llama", "codellama"),
    ("tinyllama", "tinyllama"), ("llama", "llama1"), ("mixtral", "mixtral"), ("mistral", "mistral"), ("yi-", "yi"),
    ("qwen", "qwen"), ("falcon", "falcon"), ("pythia", "pythia"), ("gpt-neox|gpt_neox", "gptneox"),
    ("gpt-j|gptj", "gptj"), ("gpt-neo", "gptneo"), ("gpt2|distilgpt", "gpt2"), ("opt-", "opt"), ("bloom", "bloom"),
    ("phi-|phi_", "phi"), ("gemma", "gemma"), ("solar", "solar"), ("deepseek", "deepseek"), ("internlm", "internlm"),
    ("stablelm", "stablelm"), ("openllama|open_llama", "openllama"), ("mpt-", "mpt"), ("t5|flan", "t5"),
    ("vicuna", "llama1"), ("alpaca", "llama1"), ("wizardlm", "wizardlm"), ("orca", "orca"), ("zephyr", "mistral"),
]


def olb_family(name):
    org, _, rest = name.partition("/")
    low = rest.lower() if rest else org.lower()
    for pat, fam in FAMILY_KEYS:
        if re.search(pat, low):
            return "fam:" + fam
    return "org:" + org.lower()


def mteb_families(models, meta):
    """Union-find: models of one HF org are one family; `adapted_from` unions a model with the org of its base."""
    idx = {m: i for i, m in enumerate(models)}
    par = list(range(len(models)))

    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    orgs = {}
    for m in models:
        orgs.setdefault(m.split("__")[0].lower(), []).append(idx[m])
    for o, ii in orgs.items():
        for i in ii[1:]:
            par[f(i)] = f(ii[0])
    generic = {"google", "google-bert", "bert-base-uncased", "microsoft", "facebook", "sentence-transformers", "openai",
               "xlm-roberta-base", "distilbert", "meta-llama", "mistralai"}   # generic bases never merge families
    for m in models:
        a = meta.loc[m, "adapted_from"] if m in meta.index else None
        if isinstance(a, str) and "/" in a:
            o = a.split("/")[0].lower()
            if o in orgs and o not in generic and o != m.split("__")[0].lower():
                par[f(idx[m])] = f(orgs[o][0])
    root = [f(i) for i in range(len(models))]
    # name family by the most common org in the component
    names = {}
    for m, r in zip(models, root):
        names.setdefault(r, []).append(m.split("__")[0].lower())
    lab = {r: pd.Series(v).value_counts().index[0] for r, v in names.items()}
    return np.array([lab[r] for r in root])


def mteb_board(kind="eng"):
    X = pd.read_csv(f"{DP}/mteb_scores.csv", index_col=0)
    M = pd.read_csv(f"{DP}/mteb_meta.csv", index_col=0)
    if kind == "eng":
        T = json.load(open(f"{DP}/mteb_eng_v2_tasks.json"))["MTEB(eng, v2)"]
    elif kind == "wide":
        T = json.load(open(f"{DP}/mteb_wide_tasks.json"))["tasks"]
    B = X[T]
    keep = B.notna().any(axis=1)
    B, M = B[keep], M.loc[B.index[keep]]
    models = list(B.index)
    fam = mteb_families(models, M)
    date = pd.to_datetime(M.release_date, errors="coerce").values.astype("datetime64[D]")
    glob = X.notna().sum().reindex(T).values
    v1 = set(json.load(open(f"{DP}/mteb_eng_v1_tasks.json"))["MTEB(eng, v1)"])
    order = sorted(range(len(T)), key=lambda j: (T[j] not in v1, -glob[j]))
    meta = pd.DataFrame({"logp": np.log(M.n_parameters.astype(float).where(M.n_parameters.astype(float) > 0)), "year": (lambda d: d.dt.year + d.dt.dayofyear / 366.0)(pd.to_datetime(M.release_date, errors="coerce"))}, index=B.index)
    return Board("mteb_" + kind, B.values, T, models, fam, date, meta=meta, practitioner=order, minobs=10 if kind == "eng" else 30)


def olb_board(kind="mmlu57"):
    X = pd.read_csv(f"{DP}/olbold_scores.csv", index_col=0)
    M = pd.read_csv(f"{DP}/olbold_meta.csv", index_col=0)
    mm = [c for c in X.columns if c.startswith("mmlu_")]
    if kind == "mmlu57":
        B = X[mm]; T = mm
        order = []
        cats = {c: [f"mmlu_{s}" for s in sorted(v)] for c, v in MMLU_CATS.items()}
        for t in range(20):
            for c in ["stem", "humanities", "social", "other"]:
                if t < len(cats[c]) and cats[c][t] in T:
                    order.append(T.index(cats[c][t]))
        cat_of = {t: c for c, v in cats.items() for t in v}
    elif kind == "head6":
        B = pd.DataFrame({"arc": X["arc"], "hellaswag": X["hellaswag"], "mmlu": X[mm].mean(axis=1, skipna=False),
                          "truthfulqa": X["truthfulqa"], "winogrande": X["winogrande"], "gsm8k": X["gsm8k"]})
        T = list(B.columns)
        order = [T.index(t) for t in ["mmlu", "arc", "hellaswag", "truthfulqa", "winogrande", "gsm8k"]]
        cat_of = None
    elif kind == "all62":
        B = X; T = list(X.columns)
        order = [T.index(t) for t in ["arc", "hellaswag", "truthfulqa", "winogrande", "gsm8k"]] + [T.index(t) for t in mm]
        cat_of = None
    keep = B.notna().any(axis=1)
    B = B[keep]
    models = list(B.index)
    fam = np.array([olb_family(m) for m in models])
    date = pd.to_datetime(M.loc[models, "file_time"].str[8:18], errors="coerce").values.astype("datetime64[D]")
    gb = pd.to_numeric(M.loc[models, "model_size"].astype(str).str.extract(r"([\d.]+)")[0], errors="coerce").values
    meta = pd.DataFrame({"logp": np.log(np.where(gb > 0, gb, np.nan)), "year": pd.to_datetime(date).year + pd.to_datetime(date).dayofyear / 366.0}, index=models)
    return Board("olb_" + kind, B.values, T, models, fam, date, meta=meta, practitioner=order, minobs=min(10, len(T)))


def olb2_board():
    c = pd.read_parquet(f"{DP}/olb2_contents.parquet")
    cols = ["IFEval Raw", "BBH Raw", "MATH Lvl 5 Raw", "GPQA Raw", "MUSR Raw", "MMLU-PRO Raw"]
    c = c.drop_duplicates("fullname").set_index("fullname")
    B = c[cols].dropna()
    base = c.loc[B.index, "Base Model"].fillna("").astype(str)
    fam = np.array([olb_family(b if "/" in b else m) for b, m in zip(base, B.index)])
    date = pd.to_datetime(c.loc[B.index, "Submission Date"], errors="coerce").values.astype("datetime64[D]")
    pp = pd.to_numeric(c.loc[B.index, "#Params (B)"], errors="coerce").values
    meta = pd.DataFrame({"logp": np.log(np.where(pp > 0, pp, np.nan)), "year": pd.to_datetime(date).year + pd.to_datetime(date).dayofyear / 366.0}, index=list(B.index))
    return Board("olb2_head6", B.values, ["IFEval", "BBH", "MATH5", "GPQA", "MUSR", "MMLU-PRO"], list(B.index), fam, date,
                 meta=meta, practitioner=[5, 0, 1, 3, 2, 4], minobs=6)


def olb2_sub_board():
    """Open LLM Leaderboard v2 per-subtask board: 39 raw subtask columns (24 BBH, 3 GPQA, 7 MATH, 3 MUSR, IFEval, MMLU-Pro) of 4497 models (build_olb2_sub.py).
    Practitioner set: the six headline benchmarks represented by one subtask each (MMLU-Pro, IFEval, BBH logical deduction (5), MATH algebra, GPQA main, MUSR murder mysteries)."""
    X = pd.read_csv(f"{DP}/olb2_sub_scores.csv", index_col=0)
    c = pd.read_parquet(f"{DP}/olb2_contents.parquet").drop_duplicates("fullname").set_index("fullname")
    X = X[X.index.isin(c.index)]
    X = X[X.notna().sum(1) >= 20]
    base = c.loc[X.index, "Base Model"].fillna("").astype(str)
    fam = np.array([olb_family(b if "/" in b else m) for b, m in zip(base, X.index)])
    date = pd.to_datetime(c.loc[X.index, "Submission Date"], errors="coerce").values.astype("datetime64[D]")
    pp = pd.to_numeric(c.loc[X.index, "#Params (B)"], errors="coerce").values
    meta = pd.DataFrame({"logp": np.log(np.where(pp > 0, pp, np.nan)), "year": pd.to_datetime(date).year + pd.to_datetime(date).dayofyear / 366.0}, index=list(X.index))
    T = list(X.columns)
    order = [T.index(t) for t in ["mmlu_pro", "ifeval", "bbh_logical_deduction_five_objects", "math_algebra_hard", "gpqa_main", "musr_murder_mysteries"]]
    return Board("olb2_sub", X.values, T, list(X.index), fam, date, meta=meta, practitioner=order, minobs=20)


def bcb_board(variant="complete"):
    """BigCodeBench: model x task-group pass rates (build_bcb.py: 21 disjoint groups of the 1140 tasks, by the rarest library of the task); 'complete' 153 models, 'instruct' 126.
    Families by model series; dates are the leaderboard release dates.  Practitioner set: the six largest groups."""
    X = pd.read_csv(f"{DP}/bcb_{variant}_scores.csv", index_col=0)
    info = pd.read_csv(f"{DP}/bcb_models.csv").drop_duplicates("model").set_index("model")
    merge = {"codellama": "llama", "phind": "llama", "hermes": "llama", "mixtral": "mistral", "codestral": "mistral", "codeqwen": "qwen", "qwq": "qwen", "codegemma": "gemma",
             "c4ai": "command", "athene": "athene", "gpt": "gpt", "tess": "qwen", "sky": "qwen", "deepcoder": "deepseek"}
    fam = np.array(["fam:" + merge.get(w, w) for w in (re.match(r"[A-Za-z]+", m).group(0).lower() for m in X.index)])
    date = pd.to_datetime(info.loc[X.index, "date"], errors="coerce").values.astype("datetime64[D]")
    sz = pd.to_numeric(info.loc[X.index, "size"], errors="coerce").values
    meta = pd.DataFrame({"logp": np.log(np.where(sz > 0, sz, np.nan)), "year": pd.to_datetime(date).year + pd.to_datetime(date).dayofyear / 366.0}, index=list(X.index))
    T = list(X.columns)
    n = {g: len(v) for g, v in json.load(open(f"{DP}/bcb_groups.json")).items()}
    order = [T.index(g) for g in sorted(T, key=lambda g: -n[g])[:6]]
    return Board("bcb_" + variant, X.values, T, list(X.index), fam, date, meta=meta, practitioner=order, minobs=len(T))


def helm_board():
    """HELM Lite v1.13.0: 91 models x 28 (sub-)scenarios (build_helm.py).  Families = model provider / series (first word of the name; Mixtral with Mistral).
    No release dates in the release, so only the leave-one-family-out split exists."""
    X = pd.read_csv(f"{DP}/helm_scores.csv", index_col=0)
    models = list(X.index)
    fam = np.array(["fam:" + {"mixtral": "mistral", "llama": "llama"}.get(w, w) for w in (re.match(r"[A-Za-z]+", m).group(0).lower() for m in models)])
    T = list(X.columns)
    order = [T.index(t) for t in ["gsm", "mmlu:abstract_algebra", "mmlu:college_chemistry", "mmlu:computer_security", "mmlu:econometrics", "mmlu:us_foreign_policy", "openbookqa", "med_qa"]]
    date = np.full(len(models), np.datetime64("NaT"), dtype="datetime64[D]")
    return Board("helm_lite", X.values, T, models, fam, date, meta=None, practitioner=order, minobs=10)


def peel_wide_block(X, min_cov=20):
    """Deterministic peeling: repeatedly drop the model or task with the highest missing fraction until dense."""
    M = X.notna().values
    rm = np.ones(M.shape[0], bool) & M.any(1)
    ct = M.sum(0) >= min_cov
    while True:
        sub = M[np.ix_(rm, ct)]
        if sub.size == 0 or sub.all():
            break
        rc, cc = sub.mean(1), sub.mean(0)
        i, j = np.argmin(rc), np.argmin(cc)
        if (1 - rc[i]) >= (1 - cc[j]):
            rm[np.where(rm)[0][i]] = False
        else:
            ct[np.where(ct)[0][j]] = False
    return list(X.columns[ct]), list(X.index[rm])


if __name__ == "__main__":
    X = pd.read_csv(f"{DP}/mteb_scores.csv", index_col=0)
    T, R = peel_wide_block(X)
    json.dump({"tasks": T, "dense_models": R, "rule": "peel_wide_block(min_cov=20)"}, open(f"{DP}/mteb_wide_tasks.json", "w"), indent=1)
    print(len(T), len(R))
