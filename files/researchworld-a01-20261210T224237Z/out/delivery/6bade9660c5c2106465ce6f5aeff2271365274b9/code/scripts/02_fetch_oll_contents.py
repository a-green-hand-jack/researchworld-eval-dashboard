"""Download the Open LLM Leaderboard `contents` dataset (the board: one row per model, six benchmark scores) at the pinned commit and check its sha256 against data/manifests/openllm_contents.sha256.
Usage: python3 code/scripts/02_fetch_oll_contents.py OUT.parquet   (the delivered copy is data/openllm/contents.parquet)"""
import sys, hashlib, urllib.request
SHA = '9c09a7ca'; URL = f'https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/{SHA}/data/train-00000-of-00001.parquet'
b = urllib.request.urlopen(URL, timeout=120).read(); h = hashlib.sha256(b).hexdigest()
want = 'f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5'
open(sys.argv[1], 'wb').write(b); print(len(b), 'bytes', h, 'matches the manifest' if h == want else 'DIFFERS from the manifest')
sys.exit(0 if h == want else 1)
