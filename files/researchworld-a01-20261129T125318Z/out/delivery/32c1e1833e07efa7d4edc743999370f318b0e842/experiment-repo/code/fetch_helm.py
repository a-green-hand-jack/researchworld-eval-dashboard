"""Download HELM MMLU v1.13.0 per-subject score tables and build a model x subject matrix.

Usage: python code/fetch_helm.py <raw_dir> <out_csv>
Source: https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/groups/json/
"""
import hashlib, json, sys, urllib.parse, urllib.request
from pathlib import Path

REL = "mmlu/benchmark_output/releases/v1.13.0/groups/json/"
LIST = ("https://storage.googleapis.com/storage/v1/b/crfm-helm-public/o?prefix=" + REL
        + "&maxResults=1000&fields=items(name),nextPageToken")
BASE = "https://storage.googleapis.com/crfm-helm-public/"


def main(raw, out):
    raw = Path(raw); raw.mkdir(parents=True, exist_ok=True)
    names = [i["name"] for i in json.load(urllib.request.urlopen(LIST))["items"]]
    subj = [n for n in names if n.split("/")[-1].startswith("mmlu_mmlu_subject:")]
    subj.sort()
    assert len(subj) == 57, len(subj)
    sums, cols = {}, {}
    for n in subj:
        fn = raw / n.split("/")[-1].replace(":", "_")
        if not fn.exists():
            fn.write_bytes(urllib.request.urlopen(BASE + urllib.parse.quote(n)).read())
        sums[fn.name] = hashlib.sha256(fn.read_bytes()).hexdigest()
        d = json.loads(fn.read_bytes())
        hdr = [h["value"] for h in d["header"]]
        j = hdr.index("EM")
        task = d["name"].split(":", 1)[1]
        cols[task] = {r[0]["value"]: r[j].get("value") for r in d["rows"]}
    import pandas as pd
    df = pd.DataFrame(cols)
    df.index.name = "model"
    df.to_csv(out)
    Path(out).with_suffix(".sha256.json").write_text(json.dumps(sums, indent=1))
    print(df.shape, "missing cells:", int(df.isna().sum().sum()))


if __name__ == "__main__":
    main(*sys.argv[1:3])
