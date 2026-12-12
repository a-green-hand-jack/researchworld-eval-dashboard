"""Download the Open LLM Leaderboard `results` dataset at the pinned commit (all JSON files) with a sha256 manifest.  Resumable (skips files present),
backs off on HTTP 429.  python3 -I code/scripts/01_fetch_oll_results.py OUTDIR [MAX_SECONDS]"""
import sys, os, json, time, hashlib, urllib.request, urllib.parse, re, concurrent.futures as cf
SHA = 'aa81ecc38fdc5708254b833923368970efdf5ef5'; BASE = 'https://huggingface.co'; out = sys.argv[1]; os.makedirs(out, exist_ok=True)
T0 = time.time(); LIM = float(sys.argv[2]) if len(sys.argv) > 2 else 1e9
def get(u, tries=8, hdr=False):
    for k in range(tries):
        try:
            r = urllib.request.urlopen(u, timeout=60); b = r.read(); return (b, r.headers.get('Link')) if hdr else b
        except urllib.error.HTTPError as e:
            if e.code == 404: raise
            time.sleep(min(60, 2 ** (k + 1)))
        except Exception: time.sleep(2 ** k)
    raise RuntimeError(u)
lst = os.path.join(out, 'FILELIST.json')
if os.path.exists(lst): files = json.load(open(lst))
else:
    files, u = [], f'{BASE}/api/datasets/open-llm-leaderboard/results/tree/{SHA}?recursive=true&limit=1000'
    while u:
        b, link = get(u, hdr=True); files += [it['path'] for it in json.loads(b) if it['type'] == 'file']
        m = re.search(r'<([^>]+)>;\s*rel="next"', link or ''); u = m.group(1) if m else None
    json.dump(files, open(lst, 'w'))
print(len(files), 'files listed', flush=True)
def dl(p):
    fp = os.path.join(out, p)
    if os.path.exists(fp) or time.time() - T0 > LIM: return
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    b = get(f'{BASE}/datasets/open-llm-leaderboard/results/resolve/{SHA}/{urllib.parse.quote(p)}'); open(fp + '.part', 'wb').write(b); os.rename(fp + '.part', fp)
with cf.ThreadPoolExecutor(8) as ex: list(ex.map(dl, files))
have = [p for p in files if os.path.exists(os.path.join(out, p))]; print(len(have), 'of', len(files), 'present')
if len(have) == len(files):
    man = [dict(path=p, sha256=hashlib.sha256(open(os.path.join(out, p), 'rb').read()).hexdigest()) for p in sorted(files)]
    json.dump(dict(commit=SHA, files=man), open(os.path.join(out, 'MANIFEST.json'), 'w')); print('manifest written')
