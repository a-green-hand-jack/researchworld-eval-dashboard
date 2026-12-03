"""Download the arXiv PDF and LaTeX source of every paper in data/sample_ids.csv.
Usage: fetch_sample.py CACHE_DIR   (one request per 4 s, as arXiv asks)."""
import csv, os, sys, time, urllib.request
cache = sys.argv[1]
os.makedirs(cache, exist_ok=True)
def get(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "venue-repo-research/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
                f.write(r.read())
            time.sleep(4)
            return
        except Exception as e:
            print("retry", url, e, file=sys.stderr)
            time.sleep(10 * (i + 1))
for row in csv.DictReader(open(os.path.join(os.path.dirname(__file__), "..", "data", "sample_ids.csv"))):
    a = row["arxiv_id"]
    get(f"https://arxiv.org/pdf/{a}", f"{cache}/{a}.pdf")
    get(f"https://arxiv.org/e-print/{a}", f"{cache}/{a}.tar")
