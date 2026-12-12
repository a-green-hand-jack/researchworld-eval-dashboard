"""Dataset loaders: each returns dict(name, X [M x N raw score points, NaN missing], models, tasks, groups, types, dates)."""
import json, os, re, numpy as np, pandas as pd

DATA = os.environ.get("HBP_DATA", "/hutian/data")   # data root: olb/olb.parquet, helm/core_scenarios.json, derived/mteb_full.parquet
DERIVED = f"{DATA}/derived"


def _mteb_full():
    return pd.read_parquet(f"{DERIVED}/mteb_full.parquet")


def mteb_block(bench, min_cov=0.8, min_models=0):
    import mteb
    M = _mteb_full()
    b = mteb.get_benchmark(bench)
    tasks = [t.metadata.name for t in b.tasks if t.metadata.name in M.columns]
    types = {t.metadata.name: t.metadata.type for t in b.tasks}
    S = M[tasks]
    keep = S.index[S.notna().mean(axis=1) >= min_cov]
    S = S.loc[keep]
    S = S.loc[:, S.notna().sum() >= max(min_models, 5)]
    X = S.values.astype(float) * 100.0
    return dict(name=bench, X=X, models=list(S.index), tasks=list(S.columns),
                groups=[m.split("__")[0] for m in S.index],
                types=[types[t] for t in S.columns], dates=None)


def mteb_sparse(min_task_models=40, min_model_tasks=15):
    M = _mteb_full()
    M = M.loc[:, M.notna().sum() >= min_task_models]
    M = M.loc[M.notna().sum(axis=1) >= min_model_tasks]
    M = M.loc[:, M.notna().sum() >= min_task_models]
    return dict(name="mteb_sparse", X=M.values.astype(float) * 100.0, models=list(M.index), tasks=list(M.columns),
                groups=[m.split("__")[0] for m in M.index], types=None, dates=None)


def olb():
    d = pd.read_parquet(f"{DATA}/olb/olb.parquet")
    cols = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]
    d = d[~d["Flagged"]].copy()
    d["date"] = pd.to_datetime(d["Submission Date"], errors="coerce")
    d = d.sort_values("date").drop_duplicates("fullname", keep="last")
    d = d.dropna(subset=cols)
    return dict(name="olb", X=d[cols].values.astype(float), models=list(d.fullname), tasks=cols,
                groups=[m.split("/")[0] for m in d.fullname], types=None, dates=d.date.values)


def helm_lite():
    j = json.load(open(f"{DATA}/helm/core_scenarios.json"))
    t = j[0]
    hdr = [h["value"] for h in t["header"]]
    rows, models, groups = [], [], []
    for r in t["rows"]:
        name = r[0]["value"]
        vals = [c.get("value") if isinstance(c, dict) else c for c in r[2:]]  # skip mean win rate
        rn = None
        for c in r[2:]:
            if isinstance(c, dict) and c.get("run_spec_names"):
                rn = c["run_spec_names"][0]; break
        grp = re.search(r"model=([a-z0-9\-.]+?)_", rn).group(1) if rn and re.search(r"model=([a-z0-9\-.]+?)_", rn) else name.split()[0]
        rows.append([np.nan if v is None else float(v) for v in vals]); models.append(name); groups.append(grp)
    X = np.array(rows) * 100.0
    return dict(name="helm_lite", X=X, models=models, tasks=hdr[2:], groups=groups, types=None, dates=None)


LOADERS = {
    "mteb_eng_v2": lambda: mteb_block("MTEB(eng, v2)"),
    "mteb_eng_v1": lambda: mteb_block("MTEB(eng, v1)"),
    "mteb_multi": lambda: mteb_block("MTEB(Multilingual, v2)"),
    "mteb_sparse": mteb_sparse,
    "olb": olb,
    "helm_lite": helm_lite,
}
