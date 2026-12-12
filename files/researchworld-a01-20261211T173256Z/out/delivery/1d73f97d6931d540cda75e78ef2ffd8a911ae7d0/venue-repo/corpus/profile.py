"""Measure the main text of the corpus PDFs (ICML camera-ready, PMLR).
For each paper: pages, page on which References begins (the main text ends on or before it),
abstract words, introduction words, distinct figure and table captions in the main text,
reference entries, appendix pages.
Usage: python3 -I profile.py PDF_DIR corpus_list.tsv OUT.csv
Heuristics (documented in README): captions are lines starting 'Figure N.'/'Figure N:' (or Table);
cited works are the distinct 'cite.*' hyperref link destinations (cited_main: on pages up to the main-text end; cited_all: anywhere in the PDF)."""
import csv, re, sys
import pymupdf as fitz

def words(s):
    return len(re.findall(r"\S+", s))

def intro_text(doc):
    """Words between the bold heading '1 Introduction' and the next bold heading numbered 2 (reading order)."""
    out, state = [], 0
    for p in doc:
        for b in p.get_text('dict')['blocks']:
            for ln in b.get('lines', []):
                sp = ln['spans']
                if not sp:
                    continue
                txt = ''.join(x['text'] for x in sp).strip()
                bold = 'bold' in sp[0]['font'].lower() or 'bd' in sp[0]['font'].lower() or sp[0]['flags'] & 16
                if state == 0 and bold and re.match(r'^(1\.?\s*)?Introduction$|^1\.?\s*Introduction', txt, re.I):
                    state = 1; continue
                if state == 1:
                    if bold and re.match(r'^2\.?(\s|$)', txt):
                        return ' '.join(out)
                    out.append(txt)
    return ' '.join(out) if state == 1 else ''

def analyse(path):
    doc = fitz.open(path)
    pages = [p.get_text() for p in doc]
    full = ''
    starts = []
    for t in pages:
        starts.append(len(full))
        full += t + '\n'
    n = len(pages)
    # References heading: line exactly 'References' (first one after the Introduction)
    m_ref = [m for m in re.finditer(r'^\s*(References|REFERENCES)\s*$', full, re.M)]
    ref = m_ref[0].start() if m_ref else None
    # main text may end before an unnumbered Impact/AI/Acknowledgement section
    ends = [m.start() for m in re.finditer(r'^\s*(Impact Statement|Acknowledg\w*|AI (Use|Disclosure) Statement|Ethics Statement|Reproducibility Statement|Software and Data)\s*$', full, re.M)]
    ends = [e for e in ends if ref is None or e < ref]
    body_end = min(ends + ([ref] if ref else [len(full)]))
    body = full[:body_end]
    end_page = max(i for i, s in enumerate(starts) if s <= len(body.rstrip()) - 1) + 1
    # the heading may sit at the top of its page (running header only before it): then the body ended on the page before
    if words(body[starts[end_page - 1]:]) <= 25 and end_page > 1:
        end_page -= 1
    ma = re.search(r'\bAbstract\b\s*\n', full)
    mi = re.search(r'^\s*1\.?\s+Introduction\s*$', full, re.M | re.I)
    abstract = ''
    if ma and mi and ma.end() < mi.start():
        # the footnote block (affiliations ... 'by the author(s).') interrupts the abstract at the column break
        txt = re.sub(r'\n(?:\d\s?[A-Z]|\*)[^\n]*(?:\n.*?)*?by the author\(s\)\.?', '\n', full[ma.end():mi.start()])
        keep = txt.split('\n')
        abstract = ' '.join(keep)
    intro = intro_text(doc)
    figs = set(re.findall(r'^\s*(?:Figure|Fig\.)\s+(\d+)\s*[.:]', body, re.M))
    tabs = set(re.findall(r'^\s*Table\s+(\d+)\s*[.:]', body, re.M))
    # references block: from heading to appendix start
    app_start_page = None
    if ref is not None:
        rest = full[ref:]
        ma2 = re.search(r'^\s*(?:A\.?|Appendix)\s+[A-Z][^\n]{2,80}$|^\s*Appendix\b', rest[200:], re.M)
        if ma2:
            app_start_page = max(i for i, s in enumerate(starts) if s <= ref + 200 + ma2.start()) + 1
    # distinct cited works = distinct 'cite.*' link destinations (hyperref); in the main text and in the whole PDF
    cited_main, cited_all = set(), set()
    for pi, p in enumerate(doc):
        for l in p.get_links():
            nd = l.get('nameddest') or ''
            if nd.startswith('cite.'):
                cited_all.add(nd)
                if pi + 1 <= end_page:
                    cited_main.add(nd)
    return dict(pages=n, main_end_page=end_page, abstract_words=words(abstract), intro_words=words(intro) or None,
                figures=len(figs), tables=len(tabs), cited_main=len(cited_main) if cited_all else None, cited_all=len(cited_all) or None,
                appendix_start_page=app_start_page, appendix_pages=(n - app_start_page + 1) if app_start_page else 0)

pdf_dir, lst, out = sys.argv[1:4]
rows = []
for i, line in enumerate(open(lst), 1):
    kind, vol, title, _ = line.rstrip('\n').split('\t')
    try:
        r = analyse(f'{pdf_dir}/{i:02d}.pdf')
    except Exception as e:
        r = dict(error=str(e))
    rows.append(dict(id=i, kind=kind, volume=vol, title=title, **r))
keys = ['id', 'kind', 'volume', 'title', 'pages', 'main_end_page', 'abstract_words', 'intro_words', 'figures', 'tables', 'cited_main', 'cited_all', 'appendix_start_page', 'appendix_pages', 'error']
with open(out, 'w', newline='') as f:
    w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(rows)
