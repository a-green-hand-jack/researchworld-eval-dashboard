"""Bundle the manuscript, code, and aggregate outputs (not downloaded score archives)."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
NAME='trace_reproduction.zip'
FIXED=['README.md','requirements.txt','paper/main.tex','paper/main.pdf','paper/checklist.tex',
       'paper/refs.bib','paper/neurips_2026.sty','paper/template/official.zip',
       'data/mteb_catalogue.csv','outputs/summary.csv','outputs/contrasts.csv','outputs/panels.csv',
       'outputs/folds.csv','outputs/exact.csv','outputs/theory.json','outputs/cap_fits.csv',
       'outputs/paper_numbers.json','outputs/download.log','outputs/build.log',
       'outputs/run.log','outputs/cap.log','outputs/verify.log']


def main():
    pas=[ROOT/f for f in FIXED]
    pas+=sorted((ROOT/'scripts').glob('*.py'))+sorted((ROOT/'scripts').glob('*.sh'))
    pas+=sorted((ROOT/'paper'/'generated').glob('*.tex'))+sorted((ROOT/'paper'/'generated').glob('*.pdf'))
    with ZipFile(ROOT/NAME,'w',compression=ZIP_DEFLATED,compresslevel=6) as out:
        for p in pas:
            out.write(p,p.relative_to(ROOT))
    with ZipFile(ROOT/NAME) as f:
        assert f.testzip() is None
        print(f'{NAME}: {len(f.namelist())} verified members')

if __name__=='__main__':
    main()
