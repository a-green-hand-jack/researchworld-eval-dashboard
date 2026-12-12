"""Measure structure of accepted-paper PDFs: main-text pages, abstract, introduction, figures/tables, references.

usage: python3 -I analyze.py PDF_DIR SAMPLE_JSON OUT_JSON
Counts are heuristic (text extraction of PDFs); `ref_method` says how references were counted.
"""
import json, re, sys, os
import pymupdf as fitz

pdf_dir, sample_json, out_json = sys.argv[1:4]
sample = json.load(open(sample_json))

REF_H = re.compile(r'^\s*(references|bibliography)\s*$', re.I)
APP_H = re.compile(r'^\s*(appendix|appendices|supplementary material|[A-Z]\s+(appendix|additional|proofs?|details|experimental|implementation|extended|further|related work|limitations?|broader|societal|ethic|notation|derivation|proof)\b.*)', re.I)
CHK_H = re.compile(r'neurips paper checklist', re.I)
FIG = re.compile(r'^\s*(Figure|Fig\.)\s*(\d+)\s*[:.]')
TAB = re.compile(r'^\s*Table\s*(\d+)\s*(?:[:.|]|$)')


def lines_of(doc):
    out = []  # (page_no 1-based, line text)
    for pno, page in enumerate(doc, 1):
        for ln in page.get_text("text").split("\n"):
            out.append((pno, ln))
    return out


def words(s):
    return len(re.findall(r"\b[\w'’-]+\b", s))


res = []
for y, h, title in sample:
    base = h.split('/')[-1].replace('-Abstract-Conference.html', '')
    path = os.path.join(pdf_dir, f"{y}_{base[:8]}.pdf")
    doc = fitz.open(path)
    L = lines_of(doc)
    n_pages = len(doc)
    # first heading "References" after page 2
    ref_i = next((i for i, (p, t) in enumerate(L) if p >= 2 and REF_H.match(t)), None)
    ref_page = L[ref_i][0] if ref_i is not None else None
    main_lines = L[:ref_i] if ref_i is not None else L
    main_text = "\n".join(t for _, t in main_lines)
    # abstract
    m = re.search(r'\bAbstract\b\s*(.*?)(?=\n\s*1\s*\n?\s*Introduction|\n\s*1\.?\s+Introduction|\n\s*Introduction\s*\n)', main_text, re.S)
    abstract = m.group(1) if m else ''
    # introduction
    mi = re.search(r'\n\s*1\.?\s*\n?\s*Introduction\s*\n(.*?)(?=\n\s*2\.?\s*\n?\s*[A-Z][^\n]{2,60}\n)', main_text, re.S)
    intro = mi.group(1) if mi else ''
    # figures/tables on main-text pages only
    figs, tabs = set(), set()
    for p, t in main_lines:
        mf = FIG.match(t)
        if mf: figs.add(int(mf.group(2)))
        mt = TAB.match(t)
        if mt: tabs.add(int(mt.group(1)))
    # references
    ref_text, end_p = '', None
    if ref_i is not None:
        rest = L[ref_i + 1:]
        j = next((k for k, (p, t) in enumerate(rest) if APP_H.match(t) and len(t) < 80 or CHK_H.search(t)), len(rest))
        ref_lines = rest[:j]
        ref_text = "\n".join(t for _, t in ref_lines)
        end_p = ref_lines[-1][0] if ref_lines else ref_page
    nref_year = len(re.findall(r'(?<![\d:–-])(?:19|20)\d\d[a-z]?\b(?![–-]\d)', re.sub(r'arXiv:\d{4}\.\d+|pages? \d+[–-]\d+|\d+\(\d+\):\d+[–-]\d+', '', ref_text)))
    nums = [int(x) for x in re.findall(r'^\s*\[(\d{1,3})\]', ref_text, re.M)]
    if nums and max(nums) >= 5:
        nref, meth = max(nums), 'bracket-max'
    else:
        # author-year / unnumbered: an entry ends with a year at the end of a line
        nref, meth = nref_year, 'year-token'
    main_pages_txt = "\n".join(doc[i].get_text() for i in range(ref_page or n_pages))
    ment = set(int(n) for n in re.findall(r'\bTable\s+(\d+)\b', main_pages_txt))
    k = 0
    while (k + 1) in ment: k += 1
    n_ack = bool(re.search(r'\bAcknowledg', main_text))
    has_rw = bool(re.search(r'\n\s*(\d+\.?\s*)?(Related Work|Background and Related Work|Related work)', main_text))
    has_lim = bool(re.search(r'\n\s*(\d+\.?\s*)?(Limitations?|Discussion and Limitations|Limitations and Future Work)', main_text))
    has_check = any(CHK_H.search(t) for _, t in L)
    res.append(dict(year=y, title=title, file=os.path.basename(path), pages=n_pages, ref_heading_page=ref_page,
                    refs_end_page=end_p, abstract_words=words(abstract), intro_words=words(intro),
                    abstract_has_number=bool(re.search(r'\d', abstract)), abstract_first_person=bool(re.search(r'\b(we|our)\b', abstract, re.I)),
                    intro_found=bool(intro), abstract_found=bool(abstract),
                    n_figures=len(figs), n_tables=len(tabs), n_tables_consecutive_mentions=k, n_refs=nref, n_refs_year_heuristic=nref_year, ref_method=meth,
                    has_related_work_heading=has_rw, has_limitations_heading=has_lim, has_checklist=has_check,
                    intro_mentions_contributions=bool(re.search(r'contribution', intro, re.I)),
                    intro_mentions_figure1=bool(re.search(r'Fig(ure|\.)\s*1\b', intro))))
json.dump(res, open(out_json, 'w'), indent=1)
for r in res:
    print(r['year'], r['pages'], r['ref_heading_page'], r['refs_end_page'], 'abs', r['abstract_words'], 'intro', r['intro_words'],
          'F', r['n_figures'], 'T', r['n_tables'], 'refs', r['n_refs'], r['ref_method'][:3], r['title'][:45])
