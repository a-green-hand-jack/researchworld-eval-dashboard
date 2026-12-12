"""Fetch per-model result files of the two Open LLM Leaderboard result datasets at pinned commits and keep only the
`results` block (task -> metrics), the file date and the model name; the raw files are not kept.
usage: python -m src.fetch_llm v1|v2 OUT_DIR [--threads 16] [--limit N]   (resumable: appends to OUT_DIR/<v>.jsonl, skips done files)
 v2 = open-llm-leaderboard/results @ aa81ecc38fdc5708254b833923368970efdf5ef5 (IFEval, BBH x24, MATH-hard x7, GPQA x3, MUSR x3, MMLU-PRO)
 v1 = open-llm-leaderboard-old/results @ 23474373f8874f9057d23b97e5a41e911d2721c5 (ARC, HellaSwag, MMLU x57, TruthfulQA, Winogrande, GSM8K)"""
import sys, os, json, argparse, time, threading, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed

REPOS = {'v2': ('open-llm-leaderboard/results', 'aa81ecc38fdc5708254b833923368970efdf5ef5'),
         'v1': ('open-llm-leaderboard-old/results', '23474373f8874f9057d23b97e5a41e911d2721c5')}


def get(url, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except Exception as e:
            time.sleep(1 + 2 * i)
    return None


def list_files(v):
    repo, sha = REPOS[v]
    d = json.loads(get(f'https://huggingface.co/api/datasets/{repo}?revision={sha}'))
    assert d['sha'] == sha
    return [s['rfilename'] for s in d['siblings'] if s['rfilename'].endswith('.json') and '/results_' in s['rfilename']]


def fetch_one(v, fn):
    repo, sha = REPOS[v]
    raw = get(f'https://huggingface.co/datasets/{repo}/resolve/{sha}/{urllib.parse.quote(fn)}')
    if raw is None:
        return None
    d = json.loads(raw)
    rec = dict(file=fn, model=fn.rsplit('/', 1)[0], stamp=fn.rsplit('results_', 1)[1][:-5], results=d['results'])
    if v == 'v2':
        rec['n_samples'] = {k: x.get('effective') for k, x in d.get('n-samples', {}).items()}
    return rec


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('v'); ap.add_argument('out'); ap.add_argument('--threads', type=int, default=16)
    ap.add_argument('--limit', type=int, default=0); a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True); path = os.path.join(a.out, f'{a.v}.jsonl')
    files = list_files(a.v)
    json.dump(files, open(os.path.join(a.out, f'{a.v}_files.json'), 'w'))
    done = set()
    if os.path.exists(path):
        for l in open(path):
            try: done.add(json.loads(l)['file'])
            except Exception: pass
    todo = [f for f in files if f not in done]
    if a.limit: todo = todo[:a.limit]
    print(f'{a.v}: {len(files)} files, {len(done)} done, {len(todo)} to fetch', flush=True)
    lock = threading.Lock(); n = 0; fail = 0
    with open(path, 'a') as out, ThreadPoolExecutor(a.threads) as ex:
        futs = {ex.submit(fetch_one, a.v, f): f for f in todo}
        for fu in as_completed(futs):
            try: rec = fu.result()
            except Exception: rec = None
            if rec is None: fail += 1; continue
            with lock: out.write(json.dumps(rec) + '\n'); n += 1
            if n % 500 == 0: out.flush(); print(n, flush=True)
    print(f'fetched {n}, failed {fail}')


if __name__ == '__main__':
    main()
