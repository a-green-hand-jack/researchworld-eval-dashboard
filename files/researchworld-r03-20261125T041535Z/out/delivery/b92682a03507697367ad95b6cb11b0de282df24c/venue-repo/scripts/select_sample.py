"""Select the sample of NeurIPS 2024 main-track papers measured by sample_accepted.py.

Usage: python3 -I select_sample.py OUT_JSON
Fetches the 2024 proceedings index; takes (a) five papers on matrix completion, observational scaling
laws and evaluation statistics, chosen by title, and (b) a random sample (seed 2026, n=25) of papers
whose title contains 'benchmark' or 'evaluat'.
"""
import html, json, random, re, sys, urllib.request

IDX = "https://proceedings.neurips.cc/paper_files/paper/2024"
req = urllib.request.Request(IDX, headers={"User-Agent": "Mozilla/5.0"})
s = urllib.request.urlopen(req, timeout=120).read().decode()
items = [(u, html.unescape(t)) for u, t in
         re.findall(r'href="(/paper_files/paper/2024/hash/[^"]*Abstract-Conference.html)">([^<]*)', s)]
topical = [i for i in items if re.search(
    r"Observational Scaling|Stratified Prediction-Powered|Pairwise Pseudo-likelihood|DARG|Semi-Random Matrix Completion", i[1])]
pool = sorted(i for i in items if re.search(r"benchmark|evaluat", i[1], re.I) and i not in topical)
random.seed(2026)
rs = random.sample(pool, 25)
json.dump(topical + rs, open(sys.argv[1], "w"), indent=1)
print(len(items), "papers in index;", len(pool), "in pool;", len(topical + rs), "selected")
