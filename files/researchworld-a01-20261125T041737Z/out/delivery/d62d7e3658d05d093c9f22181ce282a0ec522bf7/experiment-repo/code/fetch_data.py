"""Download pinned public data into DATA_DIR (default /hutian/cache) and write checksums.
HELM: crfm-helm-public bucket, mmlu/benchmark_output/releases/v1.13.0/ (summary date 2025-01-10).
OLL: HF datasets open-llm-leaderboard/contents @ 9c09a7ca..., results @ aa81ecc3... (only contents is needed).
"""
import hashlib, json, os, re, sys, urllib.request, urllib.parse
D = sys.argv[1] if len(sys.argv) > 1 else "/hutian/cache"
B = "https://storage.googleapis.com/crfm-helm-public"
PFX = "mmlu/benchmark_output/releases/v1.13.0/"
def get(u):
    return urllib.request.urlopen(u, timeout=120).read()
keys, marker = [], ""
while True:
    x = get(f"{B}/?prefix={PFX}&marker={urllib.parse.quote(marker)}").decode()
    ks = re.findall(r"<Key>([^<]+)</Key>", x); keys += ks
    if "<IsTruncated>true" in x: marker = ks[-1]
    else: break
sums = {}
for k in keys:
    p = os.path.join(D, "helm", k)
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(get(f"{B}/{k}"))
    sums[k] = hashlib.sha256(open(p, "rb").read()).hexdigest()
print("HELM files", len(keys))
OLL = "https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet"
p = os.path.join(D, "oll", "contents.parquet")
os.makedirs(os.path.dirname(p), exist_ok=True)
if not os.path.exists(p): open(p, "wb").write(get(OLL))
sums["oll/contents.parquet"] = hashlib.sha256(open(p, "rb").read()).hexdigest()
json.dump(sums, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "data_checksums.json"), "w"), indent=1, sort_keys=True)
