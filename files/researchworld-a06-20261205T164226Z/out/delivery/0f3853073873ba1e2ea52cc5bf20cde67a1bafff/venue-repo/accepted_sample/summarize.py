"""Merge profile_raw.csv with reference counts and write accepted_sample.csv and summary.json.
Reference count priority: numbered list of the camera-ready PDF > \\bibitem count of the arXiv .bbl (>0) > OpenAlex referenced_works_count (>0)."""
import csv, json, statistics as st
rows = list(csv.DictReader(open('profile_raw.csv')))
oa = json.load(open('openalex_refs.json')); bb = json.load(open('bbl_counts.json'))
for r in rows:
    i = r['index']; v = r.pop('references_numbered'); r.pop('references_heuristic', None)
    src = ref = ''
    if v: ref, src = int(v), 'camera-ready numbered list'
    elif bb[i]['bibitems']: ref, src = bb[i]['bibitems'], 'arXiv .bbl'
    elif oa[i]['openalex_refs'] and oa[i]['openalex_refs'][0] > 0: ref, src = oa[i]['openalex_refs'][0], 'OpenAlex'
    r['references'], r['references_source'] = ref, src
w = csv.DictWriter(open('accepted_sample.csv', 'w', newline=''), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def col(k):
    x = [float(r[k]) for r in rows if r[k] != '']
    q = st.quantiles(x, n=4)
    return dict(n=len(x), min=min(x), q1=q[0], median=st.median(x), q3=q[2], max=max(x), mean=round(st.mean(x), 1))
s = {k: col(k) for k in ['main_pages', 'abstract_words', 'intro_words', 'main_figures', 'main_tables', 'references']}
tot = [int(r['main_figures']) + int(r['main_tables']) for r in rows]
s['figures_plus_tables'] = dict(n=len(tot), min=min(tot), q1=st.quantiles(tot, n=4)[0], median=st.median(tot), q3=st.quantiles(tot, n=4)[2], max=max(tot))
for k in ['abstract_has_number','abstract_has_percent_or_points','intro_states_contributions','main_has_related_work','main_has_limitations','has_checklist']:
    x = [int(r[k]) for r in rows if r[k] != '']; s[k] = dict(n=len(x), yes=sum(x))
x = [int(r['fig1_page']) for r in rows if r['fig1_page'] != '']; s['fig1_on_pages_1_to_4'] = dict(n=len(rows), found=len(x), on_page_1=sum(p == 1 for p in x), on_page_2=sum(p == 2 for p in x))
json.dump(s, open('summary.json', 'w'), indent=1)
print(json.dumps(s, indent=1))
