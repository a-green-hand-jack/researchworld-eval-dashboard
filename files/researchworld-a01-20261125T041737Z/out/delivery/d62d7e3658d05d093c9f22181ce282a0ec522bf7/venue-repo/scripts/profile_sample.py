"""Profile a sample of accepted NeurIPS main-track papers from their camera-ready PDFs.

Usage: python3 -I scripts/profile_sample.py data/sample.json OUT_DIR
Downloads each PDF from proceedings.neurips.cc into OUT_DIR/pdf/, counts per paper:
  main-text pages (page on which the References heading sits), main-text words, figures and tables
  (distinct "Figure N:" / "Table N:" captions up to the References heading), references
  (largest [n] index in the reference pages when numbered, otherwise year mentions on the
  reference pages), abstract and introduction words. Writes OUT_DIR/profile.csv and prints medians (data/sample.json says which papers are 'empirical' or 'theory' by reading their abstracts).
Counts are text heuristics: references of unnumbered styles are +-3, intro words +-5%.
"""
import csv, json, os, re, statistics as st, subprocess, sys
import pymupdf

sample, out = sys.argv[1], sys.argv[2]
os.makedirs(f'{out}/pdf', exist_ok=True)
H = re.compile(r'^\s*(References|REFERENCES|Bibliography)\s*$', re.M)
YEAR = re.compile(r'\b(?:19|20)\d\d[a-z]?\b')
rows = []
for i, (year, title, page, pdf, group) in enumerate(json.load(open(sample))):
    fn = f'{out}/pdf/{i:02d}_{year}.pdf'
    if not os.path.exists(fn):
        subprocess.run(['curl', '-sfL', '-o', fn, pdf], check=True)
    d = pymupdf.open(fn)
    pages = [p.get_text() for p in d]
    s = next(n for n, t in enumerate(pages) if H.search(t))
    main = '\n'.join(pages[:s]) + pages[s][:H.search(pages[s]).start()]
    figs = {int(x) for x in re.findall(r'^\s*(?:Figure|Fig\.)\s+(\d+)\s*:', main, re.M)}
    tabs = {int(x) for x in re.findall(r'^\s*Table\s+(\d+)\s*:', main, re.M)}
    # reference pages: from the heading while pages still carry years; stop at an appendix heading
    ref, nums = [], []
    for n in range(s, len(pages)):
        t = pages[n]
        if n > s and not YEAR.search(t):
            break
        t = t[H.search(t).end():] if n == s else t
        m = re.search(r'^(Appendix|APPENDIX)\b|^A\n[A-Z]|^NeurIPS Paper Checklist', t, re.M)
        if m and n > s:
            t = t[:m.start()]
        ref.append(t)
        nums += [int(x) for x in re.findall(r'^\s*\[(\d+)\]', t, re.M)]
        if m and n > s:
            break
    reftext = '\n'.join(ref)
    nref = max(nums) if nums else len(YEAR.findall(reftext))
    a = re.search(r'Abstract\s*\n(.*?)\n\s*1\s*\n?\s*(Introduction|Fair clustering)', '\n'.join(pages[:s + 1]), re.S)
    j = re.search(r'\n\s*1\s*\n\s*(?:Introduction|Fair clustering)\s*\n(.*?)\n\s*2\s*\n\s*[A-Z]', '\n'.join(pages[:s + 1]), re.S)
    rows.append(dict(idx=i, year=year, group=group, title=title, ref_heading_page=s + 1, figures=len(figs), tables=len(tabs),
                     references=nref, ref_style='numbered' if nums else 'author-year',
                     main_words=len(main.split()), abstract_words=len(a.group(1).split()) if a else '', intro_words=len(j.group(1).split()) if j else ''))
with open(f'{out}/profile.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for g in ['all', 'empirical', 'theory']:
    print('==', g)
    for k in ['ref_heading_page', 'figures', 'tables', 'references', 'main_words', 'abstract_words', 'intro_words']:
        v = [r[k] for r in rows if r[k] != '' and g in ('all', r['group'])]
        print(' ', k, 'median', st.median(v), 'min', min(v), 'max', max(v), 'n', len(v))
