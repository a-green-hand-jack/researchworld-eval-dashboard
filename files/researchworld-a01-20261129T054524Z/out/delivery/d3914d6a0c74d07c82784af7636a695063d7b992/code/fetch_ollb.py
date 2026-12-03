"""Download the Open LLM Leaderboard `contents` table (one parquet file) at a pinned dataset commit.

Source: Hugging Face dataset open-llm-leaderboard/contents at sha 9c09a7cae43334062a82cb164f2ef255013dafa2
(last modified 2025-03-20; no account). Writes the parquet and a MANIFEST.json with SHA-256 and access date.
"""
import argparse
import datetime
import hashlib
import json
import os
import urllib.request

SHA = "9c09a7cae43334062a82cb164f2ef255013dafa2"
URL = "https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/%s/data/train-00000-of-00001.parquet" % SHA


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/hutian/work/data/contents_train.parquet")
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with urllib.request.urlopen(URL, timeout=300) as r:
        data = r.read()
    with open(args.out, "wb") as f:
        f.write(data)
    manifest = {"source": URL, "dataset_sha": SHA, "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "accessed": datetime.date.today().isoformat()}
    with open(os.path.join(os.path.dirname(args.out), "contents_MANIFEST.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    print("wrote", args.out, manifest["bytes"], "bytes", manifest["sha256"])


if __name__ == "__main__":
    main()
