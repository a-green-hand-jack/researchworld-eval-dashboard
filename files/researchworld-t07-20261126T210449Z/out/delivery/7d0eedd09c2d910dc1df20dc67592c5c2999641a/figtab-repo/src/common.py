"""Readers for the released result files of experiment-repo (CSV with '#' header lines) and provenance sidecars."""
import json, os, re, hashlib
import pandas as pd

RELEASE = "experiment-repo " + os.environ.get("RELEASE_TAG", "data-v0.2")
POOLED = "pooled (equal weight per benchmark)"


def read(data_dir, name):
    return pd.read_csv(os.path.join(data_dir, name), comment="#")


def code_commit(data_dir, name):
    with open(os.path.join(data_dir, name)) as f:
        for line in f:
            m = re.match(r"# code commit: (\w+)", line)
            if m:
                return m.group(1)
            if not line.startswith("#"):
                return None


def write_provenance(out_pdf, data_dir, files, subset, script, note=""):
    """Sidecar next to a figure/table: data files (sha256, experiment-repo code commit), subset, settings."""
    rec = dict(output=os.path.basename(out_pdf), script=script, release=RELEASE,
               data=[dict(file=f, sha256=hashlib.sha256(open(os.path.join(data_dir, f), "rb").read()).hexdigest(),
                          code_commit=code_commit(data_dir, f)) for f in files],
               subset=subset, note=note)
    with open(os.path.splitext(out_pdf)[0] + ".provenance.json", "w") as f:
        json.dump(rec, f, indent=1)
