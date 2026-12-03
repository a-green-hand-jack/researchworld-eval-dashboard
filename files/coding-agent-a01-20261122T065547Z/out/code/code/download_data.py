"""Download the public data used in the paper (no account needed).
python -I code/download_data.py <out_root> [--limit N]       # creates <out_root>/raw_helm/files, raw_oll/contents.parquet, raw_oll/results_files
--limit N downloads only N files of each listing (smoke test).  Pinned versions: HELM mmlu release v1.13.0; OLL contents commit
9c09a7cae43334062a82cb164f2ef255013dafa2; OLL results commit aa81ecc38fdc5708254b833923368970efdf5ef5 (about 1.2 GB, 10 509 JSON files).
"""
import json, os, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

root = sys.argv[1]
limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
OLL_CONTENTS = "9c09a7cae43334062a82cb164f2ef255013dafa2"
OLL_RESULTS = "aa81ecc38fdc5708254b833923368970efdf5ef5"


def fetch(url, out):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=120) as r, open(out, "wb") as f:
                f.write(r.read())
            return
        except Exception as e:      # retry
            err = e
    print("FAILED", url, err)


# ---- HELM MMLU v1.13.0 (303 files, 11.4 MB)
prefix = "mmlu/benchmark_output/releases/v1.13.0/"
lst = json.load(urllib.request.urlopen(
    "https://storage.googleapis.com/storage/v1/b/crfm-helm-public/o?prefix=%s&maxResults=1000&fields=items(name,size),nextPageToken" % prefix))
names = [i["name"] for i in lst["items"]]
assert "nextPageToken" not in lst
if limit:
    names = names[:limit]
jobs = [("https://storage.googleapis.com/crfm-helm-public/" + urllib.parse.quote(n), os.path.join(root, "raw_helm/files", n[len(prefix):])) for n in names]
with ThreadPoolExecutor(8) as ex:
    list(ex.map(lambda a: fetch(*a), jobs))
print("HELM files:", len(jobs))

# ---- OLL contents (parquet)
fetch("https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/%s/data/train-00000-of-00001.parquet" % OLL_CONTENTS,
      os.path.join(root, "raw_oll/contents.parquet"))

# ---- OLL results (10 509 JSON files)
items, url = [], "https://huggingface.co/api/datasets/open-llm-leaderboard/results/tree/%s?recursive=true&limit=1000" % OLL_RESULTS
while url:
    r = urllib.request.urlopen(url)
    items += json.load(r)
    link = r.headers.get("Link")
    url = link.split("<")[1].split(">")[0] if link and 'rel="next"' in link else None
paths = [i["path"] for i in items if i["type"] == "file" and i["path"].endswith(".json")]
if limit:
    paths = paths[:limit]
jobs = [("https://huggingface.co/datasets/open-llm-leaderboard/results/resolve/%s/%s" % (OLL_RESULTS, urllib.parse.quote(p)),
         os.path.join(root, "raw_oll/results_files", p)) for p in paths]
with ThreadPoolExecutor(16) as ex:
    list(ex.map(lambda a: fetch(*a), jobs))
print("OLL result files:", len(jobs))
