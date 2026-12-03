"""Fetch the frozen public inputs (no account needed) into $LB_DATA (default ./data), at the versions used:
  HELM MMLU v1.13.0 release summaries (GCS bucket crfm-helm-public, mmlu/benchmark_output/releases/v1.13.0/, 303 files, ~11.4 MB;
      each object stored as one file with '/' replaced by '__')
  Open LLM Leaderboard `contents` @ 9c09a7cae43334062a82cb164f2ef255013dafa2 (one parquet)
  Open LLM Leaderboard `results`  @ aa81ecc38fdc5708254b833923368970efdf5ef5 (git clone at that commit; 10,510 JSON files)
then writes data_checksums.sha256. Parsing of `results` into oll_results_parsed.parquet is scripts/parse_oll_results.py.
Usage: fetch_data.py [outdir]"""
import hashlib, json, os, subprocess, sys, urllib.parse, urllib.request

OUT = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("LB_DATA", "data")
GCS = "https://storage.googleapis.com"
BUCKET, PREFIX = "crfm-helm-public", "mmlu/benchmark_output/releases/v1.13.0/"
HF = "https://huggingface.co/datasets/open-llm-leaderboard"
CONTENTS_SHA = "9c09a7cae43334062a82cb164f2ef255013dafa2"
RESULTS_SHA = "aa81ecc38fdc5708254b833923368970efdf5ef5"


def get(url):
    return urllib.request.urlopen(url, timeout=120).read()


def helm():
    d = os.path.join(OUT, "helm"); os.makedirs(d, exist_ok=True)
    tok, names = None, []
    while True:
        q = f"{GCS}/storage/v1/b/{BUCKET}/o?prefix={urllib.parse.quote(PREFIX)}&maxResults=1000" + (f"&pageToken={tok}" if tok else "")
        j = json.loads(get(q)); names += [i["name"] for i in j.get("items", [])]
        tok = j.get("nextPageToken")
        if not tok:
            break
    print("HELM objects:", len(names))
    for n in names:
        rel = n[len(PREFIX):]
        if not rel:
            continue
        p = os.path.join(d, rel.replace("/", "__"))
        if not os.path.exists(p):
            open(p, "wb").write(get(f"{GCS}/{BUCKET}/{urllib.parse.quote(n)}"))


def contents():
    d = os.path.join(OUT, "oll_contents", "data"); os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "train-00000-of-00001.parquet")
    if not os.path.exists(p):
        open(p, "wb").write(get(f"{HF}/contents/resolve/{CONTENTS_SHA}/data/train-00000-of-00001.parquet"))


def results():
    d = os.path.join(OUT, "oll_results")
    if not os.path.exists(d):
        subprocess.run(["git", "clone", "-q", f"{HF}/results", d], check=True)
    subprocess.run(["git", "-C", d, "checkout", "-q", RESULTS_SHA], check=True)


def checksums():
    lines = []
    for root, _, fs in sorted(os.walk(OUT)):
        if "/.git" in root or "oll_results" in root:
            continue
        for f in sorted(fs):
            p = os.path.join(root, f)
            lines.append(f"{hashlib.sha256(open(p, 'rb').read()).hexdigest()}  {os.path.relpath(p, OUT)}")
    open(os.path.join(OUT, "data_checksums.sha256"), "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    helm(); contents(); results(); checksums()
    print("done ->", OUT)
