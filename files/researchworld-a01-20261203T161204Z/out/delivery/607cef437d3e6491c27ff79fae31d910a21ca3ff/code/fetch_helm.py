"""Download the HELM-MMLU release v1.13.0 summary JSONs (groups/json, groups/*.json, top-level json).

Usage: python fetch_helm.py OUT_DIR
Skips the groups/latex tables (not needed). Writes OUT_DIR/MANIFEST.sha256.
"""
import hashlib, json, os, sys, urllib.parse, urllib.request

BUCKET = "crfm-helm-public"
PREFIX = "mmlu/benchmark_output/releases/v1.13.0/"
API = f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o"


def list_objects():
    tok, out = None, []
    while True:
        url = f"{API}?prefix={urllib.parse.quote(PREFIX)}&maxResults=1000"
        if tok:
            url += "&pageToken=" + urllib.parse.quote(tok)
        d = json.load(urllib.request.urlopen(url))
        out += [(i["name"], int(i["size"])) for i in d.get("items", [])]
        tok = d.get("nextPageToken")
        if not tok:
            return out


def main(out_dir):
    objs = [(n, s) for n, s in list_objects() if "/groups/latex/" not in n]
    lines = []
    for name, _ in sorted(objs):
        rel = name[len(PREFIX):]
        dst = os.path.join(out_dir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst):
            url = f"https://storage.googleapis.com/{BUCKET}/" + urllib.parse.quote(name)
            with urllib.request.urlopen(url) as r, open(dst, "wb") as f:
                f.write(r.read())
        lines.append(hashlib.sha256(open(dst, "rb").read()).hexdigest() + "  " + rel)
    open(os.path.join(out_dir, "MANIFEST.sha256"), "w").write("\n".join(lines) + "\n")
    print(len(lines), "files")


if __name__ == "__main__":
    main(sys.argv[1])
