"""Fetch the pinned public snapshots into DATA_DIR (default /hutian/data) and write results/data_manifest.json (sha256).
HELM MMLU v1.13.0: only the files the analysis reads (57 subject tables + the all-subjects table + summary.json).
OLLB `contents`: parquet at the pinned commit sha."""
import os, json, hashlib, urllib.request, urllib.parse, glob
DATA = os.environ.get("DATA_DIR", "/hutian/data")
HELM = "https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/"
OLLB = "https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet"

def get(url, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if not os.path.exists(dest):
        urllib.request.urlretrieve(url, dest)

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def main():
    get(OLLB, f"{DATA}/contents.parquet")
    listing = json.load(urllib.request.urlopen("https://storage.googleapis.com/storage/v1/b/crfm-helm-public/o?prefix=mmlu/benchmark_output/releases/v1.13.0/groups/json/&maxResults=1000&fields=items(name)"))["items"]
    names = [i["name"] for i in listing if "_mmlu_subject:" in i["name"] and "mmlu_mmlu_subject" in i["name"] or i["name"].endswith("groups/json/mmlu_mmlu.json")]
    for n in names:
        fn = "groups__json__" + n.split("groups/json/")[1]
        get("https://storage.googleapis.com/crfm-helm-public/" + urllib.parse.quote(n, safe="/"), f"{DATA}/helm_v1.13.0/{fn}")
    get(HELM + "summary.json", f"{DATA}/helm_v1.13.0/summary.json")
    man = {os.path.relpath(p, DATA): sha(p) for p in sorted(glob.glob(f"{DATA}/helm_v1.13.0/groups__json__mmlu_mmlu*.json") + [f"{DATA}/helm_v1.13.0/summary.json", f"{DATA}/contents.parquet"])}
    json.dump(man, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "data_manifest.json"), "w"), indent=1)
    print(len(man), "files")

if __name__ == "__main__":
    main()
