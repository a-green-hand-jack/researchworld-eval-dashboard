"""Download HELM MMLU v1.13.0 per-subject result tables (public GCS bucket).
Usage: fetch_helm.py OUT_DIR   (writes OUT_DIR/groups/mmlu_<subject>.json, summary.json, groups.json; sha256 in OUT_DIR/SHA256SUMS)"""
import json, sys, os, urllib.request, hashlib
B = "https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0"
out = sys.argv[1]
os.makedirs(out + "/groups", exist_ok=True)
def get(p):
    return urllib.request.urlopen(f"{B}/{p}", timeout=120).read()
for p in ["summary.json", "groups.json"]:
    open(f"{out}/{p}", "wb").write(get(p))
groups = json.load(open(f"{out}/groups.json"))
import re
names = sorted(re.search(r"group=(\w+)", r[0]["href"]).group(1) for t in groups for r in t["rows"])
names = [n for n in names if n not in ("mmlu", "mmlu_subjects")]
print(len(names), "subject groups")
for n in names:
    open(f"{out}/groups/{n}.json", "wb").write(get(f"groups/{n}.json"))
with open(f"{out}/SHA256SUMS", "w") as f:
    for root, _, fs in sorted(os.walk(out)):
        for fn in sorted(fs):
            if fn == "SHA256SUMS": continue
            p = os.path.join(root, fn); f.write(hashlib.sha256(open(p, "rb").read()).hexdigest() + "  " + os.path.relpath(p, out) + "\n")
