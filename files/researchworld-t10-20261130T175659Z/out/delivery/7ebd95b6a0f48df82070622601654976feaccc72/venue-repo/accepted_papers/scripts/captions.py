import sys, re, pymupdf
for path in sys.argv[1:]:
    doc = pymupdf.open(path)
    print("==", path.split('/')[-1], len(doc), "pages")
    for i, p in enumerate(doc):
        t = p.get_text()
        for m in re.finditer(r'^\s*((?:Figure|Fig\.|Table|Algorithm|References|REFERENCES|Appendix|APPENDIX|[A-Z]\.?\s+[A-Z][a-z]+.*Appendix)\s*[A-Z0-9]*[:.|]?.{0,50})$', t, re.M):
            s = m.group(1).strip()
            if re.match(r'(Figure|Fig\.|Table|Algorithm)\s+\d+\s*[:.|]', s) or re.match(r'(References|REFERENCES|Appendix|APPENDIX)', s):
                print(i+1, s[:70])
