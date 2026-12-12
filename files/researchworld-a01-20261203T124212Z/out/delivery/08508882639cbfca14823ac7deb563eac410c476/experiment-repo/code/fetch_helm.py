"""Download the HELM-MMLU v1.13.0 release summaries (groups/json etc.) from the public GCS bucket.
Usage: python fetch_helm.py OUTDIR
Writes every object under mmlu/benchmark_output/releases/v1.13.0/ (about 11 MB) and a sha256 manifest."""
import sys, os, json, hashlib, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
BUCKET = "crfm-helm-public"
PREFIX = "mmlu/benchmark_output/releases/v1.13.0/"
out = sys.argv[1]

def listing():
    token, items = None, []
    while True:
        q = {"prefix": PREFIX}
        if token: q["pageToken"] = token
        u = f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o?" + urllib.parse.urlencode(q)
        d = json.load(urllib.request.urlopen(u))
        items += d.get("items", [])
        token = d.get("nextPageToken")
        if not token: return items

def get(it):
    name = it["name"]; dst = os.path.join(out, name[len(PREFIX):])
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    url = f"https://storage.googleapis.com/{BUCKET}/" + urllib.parse.quote(name)
    data = urllib.request.urlopen(url).read()
    open(dst, "wb").write(data)
    return name[len(PREFIX):], len(data), hashlib.sha256(data).hexdigest()

items = listing()
print(len(items), "objects")
with ThreadPoolExecutor(8) as ex: res = list(ex.map(get, items))
with open(os.path.join(out, "MANIFEST.sha256"), "w") as f:
    for n, s, h in sorted(res): f.write(f"{h}  {s}  {n}\n")
print("bytes", sum(r[1] for r in res))
