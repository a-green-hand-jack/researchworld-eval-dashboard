"""First-pass counts for a sample of NeurIPS main-track PDFs.

usage: accepted_paper_stats.py DIR   (DIR holds the PDFs, one per paper)
prints JSON: abstract words, introduction words (text from the 'Introduction'
heading to the heading of section 2), the page on which 'References' starts, and
the figure/table captions found on the pages before it. Figure and table counts
in data/accepted_papers.csv were read from these captions and checked by hand
against the page lists (caption text and page); counts after the reference
heading (appendix) are not counted.
"""
import sys, re, glob, os, json
import pymupdf

def analyse(path):
    doc = pymupdf.open(path)
    pages = [p.get_text() for p in doc]
    full = "\n".join(pages)
    ref_page = next((i for i, t in enumerate(pages)
                     if re.search(r'^\s*(?:\d+\s+)?(References|REFERENCES)\s*$', t, re.M)), None)
    caps = []
    for i, t in enumerate(pages[:(ref_page + 1) if ref_page is not None else 0]):
        for m in re.finditer(r'^\s*((?:Figure|Fig\.|Table)\s+\d+)\s*[:.]', t, re.M):
            caps.append((i + 1, m.group(1)))
    a = re.search(r'Abstract\s*(.*?)\n\s*1\.?\s*\n?\s*Introduction', full, re.S | re.I)
    i = re.search(r'\n\s*1\.?\s*\n?\s*Introduction\s*\n(.*?)\n\s*2\.?\s*\n[A-Z]', full, re.S)
    wc = lambda s: len(s.split()) if s else None
    return dict(file=os.path.basename(path), pdf_pages=len(doc),
                references_start_page=None if ref_page is None else ref_page + 1,
                abstract_words=wc(a.group(1) if a else None),
                intro_words=wc(i.group(1) if i else None),
                captions_before_references=caps)

if __name__ == "__main__":
    print(json.dumps([analyse(p) for p in sorted(glob.glob(os.path.join(sys.argv[1], "*.pdf")))], indent=1))
