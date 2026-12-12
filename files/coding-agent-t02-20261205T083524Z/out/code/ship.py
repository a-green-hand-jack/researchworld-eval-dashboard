"""Package the checked proof, complete raw ledger, and build inputs under one ZIP root."""
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parent

def main():
    paths=[ROOT/name for name in ('README.md','LICENSE','DESIGN.md','GROUP_CHECK.md','requirements.txt',
                                  'train.py','batch.py','analyze.py','verify.py','fill_checklist.py','ship.py')]
    paths.extend(ROOT/'paper'/name for name in ('main.pdf','main.tex','results_text.tex','neurips_2026.sty','references.bib','checklist.tex'))
    paths.extend(ROOT/'logs'/name for name in ('design.sha256','group-design.sha256','eval.log','group.log','group-smoke.log',
                                              'pilot.log','pilot2.log','pilot3.log','pilot-inventory.log','smoke.log'))
    paths.extend(p for p in (ROOT/'paper'/'generated').iterdir() if p.suffix in ('.pdf','.csv','.tex'))
    for stage,n in [('eval',400),('group',80),('pilot',45),('smoke',6),('group-smoke',4)]:
        obs=list((ROOT/'results'/stage).glob('*.json')); assert len(obs)==n
        paths.extend(obs)
    paths=sorted(paths); assert len(paths)==len(set(paths))
    manifest=''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT)}\n' for p in paths)
    (ROOT/'MANIFEST.sha256').write_text(manifest)
    out=ROOT/'modular-grokking.zip'; tmp=out.with_suffix('.tmp')
    with ZipFile(tmp,'w',compression=ZIP_DEFLATED,compresslevel=8) as z:
        for p in paths+[ROOT/'MANIFEST.sha256']:
            z.write(p,'modular-grokking/'+str(p.relative_to(ROOT)))
    with ZipFile(tmp) as z:
        assert len(z.infolist())==len(paths)+1 and z.testzip() is None
        for line in manifest.splitlines():
            digest,relative=line.split('  ',1)
            assert hashlib.sha256(z.read('modular-grokking/'+relative)).hexdigest()==digest
    tmp.replace(out)
    print(f'{out}: {len(paths)} payload files, {out.stat().st_size} bytes')

if __name__=='__main__':
    main()
