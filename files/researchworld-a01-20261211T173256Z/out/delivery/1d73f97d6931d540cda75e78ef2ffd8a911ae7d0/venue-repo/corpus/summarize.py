"""Summarize profile.csv by group (topical / random / all): median and quartiles per quantity.
Usage: python3 -I summarize.py profile.csv > summary.md"""
import csv, sys
import numpy as np
R = list(csv.DictReader(open(sys.argv[1])))
cols = ['pages', 'main_end_page', 'abstract_words', 'intro_words', 'figures', 'tables', 'cited_main', 'cited_all', 'appendix_pages']
def val(r, c):
    return float(r[c]) if r[c] not in ('', None) else None
print('| quantity | group | n | min | Q1 | median | Q3 | max |\n|---|---|---|---|---|---|---|---|')
for c in cols:
    for g in ['topical', 'random', 'all']:
        v = [val(r, c) for r in R if g in ('all', r['kind'])]
        v = [x for x in v if x is not None]
        q = np.percentile(v, [0, 25, 50, 75, 100])
        print(f'| {c} | {g} | {len(v)} | ' + ' | '.join(f'{x:g}' for x in q) + ' |')
