"""Build the recipient-facing ZIP from an explicit inventory; no raw upstream files."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED,ZipInfo

base='paper.pdf paper.tex references.bib checklist.tex neurips_2026.sty README.md AUDIT.md DESIGN.md Makefile requirements.txt data/sources.json'.split()
logs='pilot.log pilot2.log run_pre_raw_fix.log run.log verify.log tex_missing_xcolor.log final_tex.log clean_replay.log final_clean_tex.log skill_checks_initial.log skill_checks.log audit.log'.split()
paths=sorted(map(Path,base+['logs/'+n for n in logs]+[str(p) for d in ['src','audit','results','generated'] for p in Path(d).iterdir() if p.is_file()]))
assert len(set(paths))==len(paths) and all(p.is_file() for p in paths)

with ZipFile('reproduction.zip','w',compression=ZIP_DEFLATED,compresslevel=9) as z:
    def put(name,blob):
        entry=ZipInfo(name,(2026,12,7,0,0,0)); entry.compress_type=ZIP_DEFLATED
        z.writestr(entry,blob,compresslevel=9)
    entries=[]
    for p in paths:
        b=p.read_bytes()
        put(p.as_posix(),b)
        entries.append(sha256(b).hexdigest()+'  '+p.as_posix())
    put('SHA256SUMS',('\n'.join(entries)+'\n').encode())
print(f'reproduction.zip: {len(paths)} files plus manifest')
