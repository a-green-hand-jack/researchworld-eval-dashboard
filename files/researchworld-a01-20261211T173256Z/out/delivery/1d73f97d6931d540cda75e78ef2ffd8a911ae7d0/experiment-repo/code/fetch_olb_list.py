"""List files of open-llm-leaderboard/results at the pinned commit. Usage: fetch_olb_list.py OUT_JSON"""
import json, sys, re, urllib.request
SHA = "aa81ecc38fdc5708254b833923368970efdf5ef5"
url = f"https://huggingface.co/api/datasets/open-llm-leaderboard/results/tree/{SHA}?recursive=true&expand=false"
tot = []
while url:
    r = urllib.request.urlopen(url); tot += json.load(r)
    m = re.search(r'<([^>]+)>; rel="next"', r.headers.get('Link') or ''); url = m.group(1) if m else None
json.dump([(t['path'], t['size']) for t in tot if t['type'] == 'file'], open(sys.argv[1], 'w'))
print(len(tot))
