"""Download the public data used in the study into DATA_DIR (default ./data) and write checksums.

HELM MMLU release v1.13.0 (all summary JSON files, ~11 MB) from the public GCS bucket,
and the Open LLM Leaderboard `contents` parquet at a pinned commit.
"""
import hashlib, json, os, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

DATA = sys.argv[1] if len(sys.argv) > 1 else "data"
BUCKET = "crfm-helm-public"
PREFIX = "mmlu/benchmark_output/releases/v1.13.0/"
OLB_SHA = "9c09a7cae43334062a82cb164f2ef255013dafa2"
OLB_RESULTS_SHA = "aa81ecc38fdc5708254b833923368970efdf5ef5"
OLB_URL = f"https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/{OLB_SHA}/data/train-00000-of-00001.parquet"

def get(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()

def list_helm():
    items, tok = [], None
    while True:
        u = f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o?prefix={urllib.parse.quote(PREFIX)}&maxResults=500"
        if tok: u += "&pageToken=" + urllib.parse.quote(tok)
        d = json.loads(get(u)); items += d.get("items", []); tok = d.get("nextPageToken")
        if not tok: return items

def dl(it):
    rel = it["name"][len(PREFIX):]
    p = os.path.join(DATA, "helm_mmlu_v1.13.0", rel)
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(get(f"https://storage.googleapis.com/{BUCKET}/" + urllib.parse.quote(it["name"])))
    return p

if __name__ == "__main__":
    items = [i for i in list_helm() if not i["name"].endswith("/")]
    print(len(items), "HELM files,", sum(int(i["size"]) for i in items), "bytes")
    with ThreadPoolExecutor(8) as ex: paths = list(ex.map(dl, items))
    os.makedirs(os.path.join(DATA, "olb"), exist_ok=True)
    op = os.path.join(DATA, "olb", "contents.parquet")
    if not os.path.exists(op): open(op, "wb").write(get(OLB_URL))
    sums = {p: hashlib.sha256(open(p, "rb").read()).hexdigest() for p in sorted(paths + [op])}
    json.dump(sums, open(os.path.join(DATA, "SHA256SUMS.json"), "w"), indent=1)
    print("done", len(sums))
    # Open LLM Leaderboard `results` (per-model raw result JSONs, ~1.3 GB): git clone pinned to OLB_RESULTS_SHA; needs `git`; set SKIP_OLB_RESULTS=1 to skip.
    # Afterwards `python3 build_olb_subtasks.py` builds data/olb_subtasks.parquet (sub-task board used for E2/olb_sub).
    if not os.environ.get("SKIP_OLB_RESULTS"):
        import subprocess
        rp = os.path.join(DATA, "olb_results")
        if not os.path.exists(rp):
            subprocess.check_call(["git", "clone", "-q", "https://huggingface.co/datasets/open-llm-leaderboard/results", rp])
            subprocess.check_call(["git", "-C", rp, "checkout", "-q", OLB_RESULTS_SHA])
        print("olb_results at", subprocess.check_output(["git", "-C", rp, "rev-parse", "HEAD"], text=True).strip())
