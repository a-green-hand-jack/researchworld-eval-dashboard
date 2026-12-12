"""Profile camera-ready NeurIPS PDFs: abstract/introduction length, main-text figures and tables, references.
usage: python3 -I profile_papers.py PDF_DIR OUT_CSV"""
import fitz, re, json, sys, os, csv
pdfdir, outcsv = sys.argv[1], sys.argv[2]
meta = json.load(open(os.path.join(pdfdir, 'meta.json')))
W = lambda s: len(re.findall(r"[A-Za-z0-9][\w'\-]*", s))
rows = []
for m in meta:
    doc = fitz.open(os.path.join(pdfdir, m['hash'] + '.pdf'))
    pages = [p.get_text('text') for p in doc]
    n = len(pages)
    # page and relative height of the References heading (last standalone "References" line before appendices)
    ref_p = ref_y = None
    for pi, p in enumerate(doc):
        for b in p.get_text('blocks'):
            if re.fullmatch(r'\s*(\d+\s*)?(References|REFERENCES|Bibliography)\s*', b[4]) and pi >= 3:
                ref_p, ref_y = pi, b[1] / p.rect.height
                break
        if ref_p is not None: break
    main_pages = (ref_p + ref_y) if ref_p is not None else None
    main = '\n'.join(pages[:ref_p + 1]) if ref_p is not None else '\n'.join(pages)
    a = re.search(r'\bAbstract\b(.*?)(?:\n\s*(?:1\.?\s*)?Introduction\b)', pages[0], re.S)
    abstract = a.group(1) if a else ''
    i = re.search(r'\n\s*(?:1\.?\s*)?Introduction\s*\n(.*?)\n\s*2\.?\s*\n?\s*[A-Z][^\n]{2,70}\n', main, re.S)
    intro = i.group(1) if i else ''
    figs = {int(x) for x in re.findall(r'(?m)^\s*(?:Figure|Fig\.)\s+(\d+)\s*[:.]', main)}
    tabs = {int(x) for x in re.findall(r'(?m)^\s*Table\s+(\d+)\s*[:.]', main)}
    # references: text after heading until appendix/checklist
    tail = '\n'.join(pages[ref_p:]) if ref_p is not None else ''
    tail = re.split(r'\n\s*(?:A\s*\n?\s*(?:Appendix|Additional|Proof|Related|Experiment|Implementation)|Appendix|NeurIPS Paper Checklist)', tail)[0]
    nums = [int(x) for x in re.findall(r'(?m)^\s*\[(\d+)\]', tail)]
    refs = max(nums) if nums else None
    heur = len(re.findall(r'(?m)(?:(?:19|20)\d\d[a-z]?|arXiv:\S+|\d{4}\))\.?\s*$', tail))
    fig1_page = next((pi + 1 for pi in range(min(len(pages), 4)) if re.search(r'(?m)^\s*(?:Figure|Fig\.)\s+1\s*[:.]', pages[pi])), '')
    feat = dict(
        abstract_has_number=int(bool(re.search(r'\d', abstract))) if abstract else '',
        abstract_has_percent_or_points=int(bool(re.search(r'\d\s*(%|percent|points|pp\b)', abstract))) if abstract else '',
        intro_states_contributions=int(bool(re.search(r'(?i)\bcontribution', intro))) if intro else '',
        fig1_page=fig1_page,
        main_has_related_work=int(bool(re.search(r'(?mi)^\s*\d+\.?\s*\n?\s*Related Work', main))),
        main_has_limitations=int(bool(re.search(r'(?mi)^\s*(\d+\.?\s*\n?\s*)?(Limitations?|Discussion|Conclusions?,? (and|&) (Limitations?|Discussion)|Limitations and)', main))),
        has_checklist=int('NeurIPS Paper Checklist' in '\n'.join(pages)))
    rows.append(dict(index=m['index'], title=m['title'], pages_total=n,
        main_pages=round(main_pages, 2) if main_pages else '', abstract_words=W(abstract) if abstract else '',
        intro_words=W(intro) if intro else '', main_figures=len(figs), main_tables=len(tabs),
        references_numbered=refs if refs else '', references_heuristic=heur, pdf_url=m['pdf_url'], **feat))
w = csv.DictWriter(open(outcsv, 'w', newline=''), fieldnames=list(rows[0]))
w.writeheader(); w.writerows(rows)
for r in rows: print({k: r[k] for k in r if k not in ('pdf_url',)})
