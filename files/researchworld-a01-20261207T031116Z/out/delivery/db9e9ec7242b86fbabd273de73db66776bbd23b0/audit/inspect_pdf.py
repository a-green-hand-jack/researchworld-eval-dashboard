"""Index the physical pages of the workflow-built manuscript (requires PyMuPDF).

Run against the matching checkout and workflow artifact. The inventory maps
numbered captions to literal float labels. It complements, but does not
replace, opening the rendered pages and inspecting their layout.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

import pymupdf


INPUT = re.compile(r'\\input\{(manuscript/[^}]+)\}')
FLOAT = re.compile(r'\\begin\{(figure|table)\*?\}(.*?)\\end\{\1\*?\}', re.S)
LABEL = re.compile(r'\\label\{([^}]+)\}')


def sources(path):
    text = path.read_text()
    for m in INPUT.finditer(text):
        name = Path(m[1])
        yield from sources(name if name.suffix else name.with_suffix('.tex'))
    yield path


def expanded(path):
    def include(m):
        name = Path(m[1])
        return expanded(name if name.suffix else name.with_suffix('.tex'))
    return INPUT.sub(include, path.read_text())


def sole_page(text_by_page, pat):
    result = [i for i, t in text_by_page.items() if re.search(pat, t, re.M)]
    if len(result) != 1:
        raise ValueError(f'Expected one page for {pat!r}, found {result}')
    return result[0]


def link_inventory(file):
    destinations = file.resolve_names()
    uris, internal = set(), 0
    for page in file:
        for xref, kind, _ in page.annot_xrefs():
            if kind != pymupdf.PDF_ANNOT_LINK:
                continue
            _, action = file.xref_get_key(xref, 'A/S')
            if action == '/GoTo':
                kind, target = file.xref_get_key(xref, 'A/D')
                if kind != 'string' or target not in destinations:
                    raise ValueError(f'Unresolved internal destination on p. {page.number + 1}: {target}')
                internal += 1
            elif action == '/URI':
                kind, target = file.xref_get_key(xref, 'A/URI')
                uri = urlsplit(target)
                if kind != 'string' or uri.scheme != 'https' or not uri.hostname:
                    raise ValueError(f'Not an absolute HTTPS link on p. {page.number + 1}: {target}')
                uris.add(target)
            else:
                raise ValueError(f'Unexpected link action on p. {page.number + 1}: {action}')
    return dict(internal=internal, external=sorted(uris))


def run(pdf, main):
    with pymupdf.open(pdf) as file:
        links = link_inventory(file)
        text = {}
        for i, p in enumerate(file, 1):
            if (p.rect.width, p.rect.height) != (612, 792):
                raise ValueError(f'Non-Letter media on page {i}')
            text[i] = p.get_text('text', sort=True)
    bib = sole_page(text, r'^\s*(?:\d+\s+)?References\s*$')
    app = sole_page(text, r'^\s*(?:\d+\s+)?A\s+Exact support conditions\s*$')
    check = sole_page(text, r'^\s*(?:\d+\s+)?NeurIPS Paper Checklist\s*$')
    assert 1 < bib < app < check <= len(text)
    blocks = [
        dict(id='main', kind='body', counted=True, start=1, end=bib - 1),
        dict(id='bibliography', kind='references', counted=False, start=bib, end=app - 1),
        dict(id='appendices', kind='supplement', counted=False, start=app, end=check - 1),
        dict(id='checklist', kind='declarations', counted=False, start=check, end=len(text)),
    ]
    counters = defaultdict(int)
    for kind, body in FLOAT.findall(expanded(main)):
        parts = LABEL.findall(body)
        if len(parts) != 1:
            raise ValueError(f'Expected one label in {kind}: {parts}')
        counters[kind] += 1
        q = sole_page(text, rf'^\s*{kind.title()}\s+{counters[kind]}\s*:')
        blocks.append(dict(id=parts[0], kind=kind, counted=q < bib, start=q, end=q))
    return dict(total_pages=len(text), cap=9, blocks=blocks, links=links,
                pdf_sha256=sha256(pdf.read_bytes()).hexdigest())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pdf', type=Path)
    p.add_argument('--main', type=Path, default=Path('manuscript/main.tex'))
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    args.out.write_text(json.dumps(run(args.pdf, args.main), indent=2) + '\n')
    print(' '.join(f'--tex {p}' for p in sorted(set(sources(args.main)))))


if __name__ == '__main__':
    main()
