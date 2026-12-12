"""Loading helpers shared by figure scripts: canonical result files + provenance hash."""
import hashlib, json, os
import pandas as pd

SRC_LABEL = {"ollb1": "Open LLM Leaderboard v1", "mteb": "MTEB"}


def load(resdir, name):
    p = os.path.join(resdir, name)
    return pd.read_csv(p), p


def norm_source(df):
    """Files keyed by the older `data` column (mteb|ollb) get the `source` key (mteb|ollb1)."""
    if "source" not in df:
        df = df.rename(columns={"data": "source"})
        df["source"] = df["source"].replace({"ollb": "ollb1"})
    return df


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]


def write_prov(outdir, fig_id, script, paths):
    """Record which result files (hash) a figure was made from, beside the output."""
    rec = {"figure": fig_id, "script": script, "inputs": {os.path.basename(p): sha(p) for p in paths}}
    try:
        rec["results_manifest"] = json.load(open(os.path.join(os.path.dirname(paths[0]), "MANIFEST.json")))["code_commit"]
    except Exception:
        pass
    json.dump(rec, open(os.path.join(outdir, f"{fig_id}.prov.json"), "w"), indent=1)
