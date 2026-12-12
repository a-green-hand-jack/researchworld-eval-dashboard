"""Rhetorical flags of abstracts and introductions of the corpus (keyword-based), by group.
Usage: python3 -I moves.py PDF_DIR corpus_list.tsv > moves.md"""
import re, sys
import pymupdf
sys.argv_backup = sys.argv
pdf_dir, lst = sys.argv[1:3]
sys.argv = [sys.argv[0], pdf_dir, lst, '/dev/null']
import importlib.util
spec = importlib.util.spec_from_file_location('prof', __file__.replace('moves.py', 'profile.py'))
src = open(spec.origin).read().split('pdf_dir, lst, out')[0]   # reuse analyse helpers without running the main block
ns = {}
exec(src, ns)

def parts(path):
    doc = pymupdf.open(path)
    full = '\n'.join(p.get_text() for p in doc)
    ma = re.search(r'\bAbstract\b\s*\n', full); mi = re.search(r'^\s*1\.?\s+Introduction\s*$', full, re.M | re.I)
    ab = ''
    if ma and mi and ma.end() < mi.start():
        ab = re.sub(r'\n(?:\d\s?[A-Z]|\*)[^\n]*(?:\n.*?)*?by the author\(s\)\.?', '\n', full[ma.end():mi.start()])
    return ab.replace('-\n', '').replace('\n', ' '), ns['intro_text'](doc).replace('- ', '')

flags = {
    'abstract: names a method/result with a number': lambda a, i: bool(re.search(r'\d+(\.\d+)?\s?(%|x|×|\\times)|\b\d+\.\d+\b', a)),
    'abstract: "we propose/introduce/present/study/show/prove"': lambda a, i: bool(re.search(r'\bwe (propose|introduce|present|study|show|prove|develop|formali[sz]e|analy[sz]e|consider|provide|derive|establish)', a, re.I)),
    'abstract: states a theorem/guarantee/bound': lambda a, i: bool(re.search(r'\b(provabl|guarantee|bound|theorem|theoretic)', a, re.I)),
    'abstract: code/data release': lambda a, i: bool(re.search(r'github|open[- ]sourc|code (is|will be)|publicly available', a, re.I)),
    'intro: explicit "contribution(s)"': lambda a, i: bool(re.search(r'contribution', i, re.I)),
    'intro: numbered/bulleted contribution list': lambda a, i: bool(re.search(r'(^|\s)(•|1\.|\(1\)|\(i\))\s*We ', i)) or i.count('•') >= 2,
    'intro: related-work discussion inside the intro': lambda a, i: bool(re.search(r'related work|prior work|previous work|existing (work|approaches|methods)', i, re.I)),
    'intro: roadmap sentence ("Section N", "organized")': lambda a, i: bool(re.search(r'\b(Section|Sec\.)\s*\d|organi[sz]ed as|paper is structured', i)),
}
rows = [l.rstrip('\n').split('\t') for l in open(lst)]
data = []
for n, (kind, vol, title, _) in enumerate(rows, 1):
    a, i = parts(f'{pdf_dir}/{n:02d}.pdf')
    data.append((kind, a, i))
print('| flag | topical (n=%d) | random (n=%d) |\n|---|---|---|' % (sum(d[0] == 'topical' for d in data), sum(d[0] == 'random' for d in data)))
for name, f in flags.items():
    out = []
    for g in ['topical', 'random']:
        sel = [d for d in data if d[0] == g and (d[2] or not name.startswith('intro'))]
        out.append(f'{sum(f(d[1], d[2]) for d in sel)}/{len(sel)}')
    print(f'| {name} | {out[0]} | {out[1]} |')
