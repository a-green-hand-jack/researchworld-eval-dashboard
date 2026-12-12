"""Provenance written into every result file: code revision and a hash of the count table used."""
import hashlib, os, subprocess


def rev():
    r = os.environ.get("FLIP_REV")
    if r:
        return r
    try:
        out = subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], capture_output=True, text=True,
                             cwd=os.path.dirname(os.path.abspath(__file__))).stdout.strip()
        return out or "unknown"
    except Exception:
        return "unknown"


def snapshot(counts):
    return hashlib.sha256(counts.astype("int64").tobytes()).hexdigest()[:12]
