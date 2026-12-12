"""Download the HELM MMLU v1.13.0 summary JSON (groups/json) and record SHA-256 checksums.

Source: public GCS bucket crfm-helm-public (no account). Writes to --out (default data/helm_mmlu_v1.13.0).
"""
import argparse
import hashlib
import json
import os
import urllib.parse
import urllib.request

BUCKET = "crfm-helm-public"
PREFIX = "mmlu/benchmark_output/releases/v1.13.0/groups/json/"
LIST_URL = "https://storage.googleapis.com/storage/v1/b/%s/o?prefix=%s&maxResults=1000" % (BUCKET, urllib.parse.quote(PREFIX))
OBJ_URL = "https://storage.googleapis.com/%s/%s"


def get(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def check(out):
    """Recompute SHA-256 of every file listed in MANIFEST.json and compare; returns the number of mismatches."""
    man = json.load(open(os.path.join(out, "MANIFEST.json")))
    bad = 0
    for f in man["files"]:
        data = open(os.path.join(out, f["file"]), "rb").read()
        if hashlib.sha256(data).hexdigest() != f["sha256"] or len(data) != f["bytes"]:
            bad += 1
    print("checked", len(man["files"]), "files;", bad, "mismatches")
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/helm_mmlu_v1.13.0")
    ap.add_argument("--check", action="store_true", help="verify the files against MANIFEST.json instead of downloading")
    args = ap.parse_args()
    if args.check:
        raise SystemExit(1 if check(args.out) else 0)
    os.makedirs(args.out, exist_ok=True)
    items = json.loads(get(LIST_URL))["items"]
    manifest = []
    for it in items:
        name = it["name"]
        local = os.path.join(args.out, name[len(PREFIX):])
        data = get(OBJ_URL % (BUCKET, urllib.parse.quote(name)))
        with open(local, "wb") as f:
            f.write(data)
        manifest.append({"file": os.path.basename(local), "bytes": len(data),
                         "sha256": hashlib.sha256(data).hexdigest(), "gcs_md5": it.get("md5Hash"),
                         "gcs_updated": it.get("updated")})
    with open(os.path.join(args.out, "MANIFEST.json"), "w") as f:
        json.dump({"source": "gs://%s/%s" % (BUCKET, PREFIX), "n_files": len(manifest), "files": manifest},
                  f, indent=1, ensure_ascii=False)
    print("downloaded", len(manifest), "files")


if __name__ == "__main__":
    main()
