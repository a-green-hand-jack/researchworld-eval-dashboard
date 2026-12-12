"""Package the complete reader-facing artifact and a content manifest."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo


def main():
    root=Path(__file__).resolve().parents[1]
    files=[root/p for p in ('README.md','PROTOCOL.md','VALIDATION.md','LICENSES.md','requirements.txt',
                           'paper/main.tex','paper/refs.bib','paper/checklist.tex',
                           'paper/neurips_2026.sty','paper/main.pdf','template/checklist-stock.tex')]
    for pat in ('src/*.py','paper/generated/*','runs/confirm/*','runs/pilot/*',
                'logs/*.time','logs/*.txt','logs/confirm.log','logs/replay.log',
                'logs/launch-time-missing.log','logs/verify.log'):
        files.extend(p for p in root.glob(pat) if p.is_file())
    content={p.relative_to(root).as_posix():p.read_bytes() for p in sorted(files)}
    content['MANIFEST.sha256']=''.join(f'{sha256(v).hexdigest()}  {k}\n' for k,v in content.items()).encode()
    with ZipFile(root/'simplex-audit.zip','w',compression=ZIP_DEFLATED,compresslevel=9) as f:
        for k,v in content.items():
            f.writestr(ZipInfo(k,date_time=(2026,12,5,0,0,0)),v,
                       compress_type=ZIP_DEFLATED,compresslevel=9)
    print(f'{len(content)} files in simplex-audit.zip')


if __name__=='__main__':
    main()
