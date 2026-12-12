"""Shared helpers for the result-driven floats: read tidy tables, write a sidecar.

The tidy tables live in `experiment-repo` (`results/tidy/`); every script takes that
directory as an argument and records, in a JSON sidecar next to the float, the file
names, their sha256, row counts and the producing commit (read from the directory's
git checkout when there is one). Nothing is typed in by hand.
"""
import hashlib, json, os, subprocess
import pandas as pd
import numpy as np

FAMILY_ORDER = ["metric", "log-ratio", "density", "modifier", "external"]
FAMILY_LABEL = {"metric": "metric", "log-ratio": "log-ratio", "density": "density",
                "modifier": "modifier", "external": "external"}


def read(results, name, **kw):
    path = os.path.join(results, name)
    df = pd.read_csv(path, **kw)
    return df


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def commit_of(results):
    try:
        top = subprocess.check_output(["git", "-C", results, "rev-parse", "--show-toplevel"],
                                      text=True, stderr=subprocess.DEVNULL).strip()
        return subprocess.check_output(["git", "-C", top, "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return None


def sidecar(out_prefix, results, files, extra=None):
    info = {"results_dir": os.path.abspath(results), "results_commit": commit_of(results),
            "inputs": {f: {"sha256": _sha(os.path.join(results, f))} for f in files}}
    info.update(extra or {})
    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if hasattr(o, "item"):
            o = o.item()
        return None if isinstance(o, float) and o != o else o
    with open(out_prefix + ".json", "w") as f:
        json.dump(clean(info), f, indent=1)
