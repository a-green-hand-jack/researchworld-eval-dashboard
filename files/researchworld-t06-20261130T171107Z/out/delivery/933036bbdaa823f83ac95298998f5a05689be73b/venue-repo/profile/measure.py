"""Measure structure of sampled NeurIPS main-track papers from their proceedings PDFs.
usage: python3 -I measure.py sample.json out.json
Counts are automatic text heuristics; verify.csv records manual checks."""
import json, re, sys, fitz

def pages_text(path):
    d = fitz.open(path)
    return [p.get_text() for p in d]

REF = re.compile(r'^\s*(references|bibliography|r\s?e\s?f\s?e\s?r\s?e\s?n\s?c\s?e\s?s)\s*$', re.I | re.M)
CAP = {'Figure': re.compile(r'^\s*(Figure|Fig\.)\s+(\d+)\s*[:.]', re.M),
       'Table': re.compile(r'^\s*Table\s+(\d+)\s*[:.]', re.M)}

def measure(path):
    pg = pages_text(path)
    full = "\n".join(pg)
    # references heading: last page whose text has a bare 'References' heading before appendix; take first occurrence after page 3
    ref_page = None
    for i, t in enumerate(pg):
        if i >= 2 and REF.search(t):
            ref_page = i; break
    main = "\n".join(pg[:ref_page]) + "\n" + (pg[ref_page][:REF.search(pg[ref_page]).start()] if ref_page is not None else "")
    out = {"total_pages": len(pg), "ref_start_page": None if ref_page is None else ref_page + 1}
    figs = {int(m.group(2)) for m in CAP['Figure'].finditer(main)}
    tabs = {int(m.group(1)) for m in CAP['Table'].finditer(main)}
    out["main_figures"] = max(figs) if figs else 0
    out["main_tables"] = max(tabs) if tabs else 0
    # abstract and intro
    m = re.search(r'\bAbstract\b(.*?)(?:\n\s*1\s*\n?\s*Introduction|\n\s*1\.?\s+Introduction|\n\s*Introduction\b)', main, re.S | re.I)
    out["abstract_words"] = len(m.group(1).split()) if m else None
    m1 = re.search(r'\n\s*1\.?\s*\n?\s*Introduction\s*\n(.*?)\n\s*2\.?\s*\n?\s*[A-Z][^\n]{2,60}\n', main, re.S)
    out["intro_words"] = len(m1.group(1).split()) if m1 else None
    out["main_words"] = len(main.split())
    # references: numeric index max, else count of 'YYYY' tokens ending an entry
    refs = full[full.find(REF.search(pg[ref_page]).group(0), sum(len(t) for t in pg[:ref_page])):] if ref_page is not None else ""
    nums = [int(x) for x in re.findall(r'^\s*\[(\d+)\]', refs, re.M)]
    out["ref_numeric_max"] = max(nums) if nums else None
    out["ref_year_tokens"] = len(re.findall(r'\b(?:19|20)\d\d[a-z]?\s*[\.\)]', refs))
    out["contribution_bullets_hint"] = len(re.findall(r'contribution', m1.group(1), re.I)) if m1 else None
    return out

if __name__ == "__main__":
    s = json.load(open(sys.argv[1])); res = []
    for p in s:
        r = measure(p["file"]); r.update(title=p["title"], year=p["year"]); res.append(r)
        print(json.dumps(r))
    json.dump(res, open(sys.argv[2], "w"), indent=1)
