"""Download HELM-MMLU release v1.13.0 summary JSON (groups/json + metadata), record sha256 manifest.
Usage: python3 code/scripts/00_fetch_helm.py OUTDIR"""
import sys, os, json, hashlib, urllib.parse, urllib.request
out = sys.argv[1]; rel = "mmlu/benchmark_output/releases/v1.13.0/"
api = "https://storage.googleapis.com/storage/v1/b/crfm-helm-public/o?prefix=%s&maxResults=1000&fields=items(name,size,md5Hash),nextPageToken" % rel
items = json.load(urllib.request.urlopen(api))["items"]
man = {}
for it in items:
    rp = it["name"][len(rel):]
    if rp.startswith("groups/latex/") or rp == "runs.json": continue   # not needed
    dst = os.path.join(out, rp); os.makedirs(os.path.dirname(dst) or out, exist_ok=True)
    url = "https://storage.googleapis.com/crfm-helm-public/" + urllib.parse.quote(it["name"])
    b = urllib.request.urlopen(url).read()
    open(dst, "wb").write(b); man[rp] = hashlib.sha256(b).hexdigest()
json.dump(man, open(os.path.join(out, "MANIFEST.sha256.json"), "w"), indent=0, sort_keys=True)
print(len(man), "files")
