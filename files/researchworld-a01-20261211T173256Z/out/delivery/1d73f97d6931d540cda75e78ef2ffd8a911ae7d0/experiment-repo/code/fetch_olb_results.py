"""Download the latest per-model result JSON (pinned commit) of open-llm-leaderboard/results and
extract subtask scores into one parquet.  Usage: fetch_olb_results.py FILELIST_JSON RAW_DIR OUT_PARQUET
FILELIST_JSON is the HF tree listing [(path,size),...] saved by fetch_olb_list.py."""
import json, sys, os, urllib.request, urllib.parse, concurrent.futures as cf, time, re
import pandas as pd
SHA = "aa81ecc38fdc5708254b833923368970efdf5ef5"
listing, raw, out = sys.argv[1:4]
os.makedirs(raw, exist_ok=True)
files = [p for p, s in json.load(open(listing)) if p.endswith('.json') and p.count('/') == 2]
latest = {}
for p in files:
    org, mod, fn = p.split('/')
    k = (org, mod)
    if k not in latest or fn > latest[k].split('/')[-1]:
        latest[k] = p
print(len(files), 'files;', len(latest), 'models', flush=True)

def get(p):
    dst = os.path.join(raw, p.replace('/', '__'))
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return dst
    u = f"https://huggingface.co/datasets/open-llm-leaderboard/results/resolve/{SHA}/" + urllib.parse.quote(p)
    for a in range(8):
        try:
            b = urllib.request.urlopen(u, timeout=60).read()
            open(dst, 'wb').write(b); return dst
        except Exception as e:
            time.sleep(3 * (a + 1))
    return None

def parse(p, dst):
    try:
        d = json.load(open(dst))
    except Exception:
        return None
    r = d['results']; row = {'path': p, 'model': d.get('model_name'), 'date': d.get('date')}
    for k, v in r.items():
        if not k.startswith('leaderboard'): continue
        if k == 'leaderboard_ifeval':
            row[k] = v.get('prompt_level_strict_acc,none')
            row['ifeval_inst_strict'] = v.get('inst_level_strict_acc,none')
        else:
            row[k] = v.get('acc_norm,none', v.get('acc,none', v.get('exact_match,none')))
    ns = d.get('n-samples', {})
    for k, v in ns.items():
        row['n__' + k] = v.get('effective')
    return row

paths = list(latest.values())
rows = []
with cf.ThreadPoolExecutor(8) as ex:
    for i, (p, dst) in enumerate(zip(paths, ex.map(get, paths))):
        if dst is None: print('FAILED', p); continue
        r = parse(p, dst)
        if r: rows.append(r)
        if i % 500 == 0: print(i, flush=True)
pd.DataFrame(rows).to_parquet(out)
print('done', len(rows))
