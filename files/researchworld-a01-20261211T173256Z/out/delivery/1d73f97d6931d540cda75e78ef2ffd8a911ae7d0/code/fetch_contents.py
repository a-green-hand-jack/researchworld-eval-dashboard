"""Download open-llm-leaderboard/contents parquet at the pinned commit. Usage: fetch_contents.py OUT_PARQUET"""
import sys, urllib.request, hashlib
SHA = "9c09a7cae43334062a82cb164f2ef255013dafa2"
u = f"https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/{SHA}/data/train-00000-of-00001.parquet"
b = urllib.request.urlopen(u, timeout=300).read(); open(sys.argv[1], "wb").write(b)
print(len(b), hashlib.sha256(b).hexdigest())
