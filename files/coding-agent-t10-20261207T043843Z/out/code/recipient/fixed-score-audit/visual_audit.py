"""Render and inspect final PDF pages; needs optional pymupdf and Pillow."""
import re, json, hashlib
from pathlib import Path
import pymupdf
from PIL import Image, ImageOps, ImageDraw

pdf=Path('paper/paper.pdf'); out=Path('audit/render'); out.mkdir(parents=True,exist_ok=True)
sha=hashlib.sha256(pdf.read_bytes()).hexdigest()
manifest={}
with pymupdf.open(pdf) as f:
    assert not f.is_encrypted and len(f)>=12
    for i,p in enumerate(f,1):
        t=p.get_text().replace(chr(0),' ')
        assert len(t)>200 and p.rect.width==612 and p.rect.height==792
        (out/f'{i:02}.txt').write_text(t)
        # 144 DPI files for letter-size individual visual inspection.
        p.get_pixmap(matrix=pymupdf.Matrix(2,2),alpha=False).save(out/f'{i:02}.png')
        all_text=' '.join(t.split())
        for x in ('References','NeurIPS Paper Checklist','Figure 1:','Table 1:','Table 2:','Table 3:','Table 4:','Discussion and limitations'):
            if re.match(r'^(?:\d+\s+)?'+re.escape(x),all_text) or x in all_text and (x.startswith('Table ') or x.startswith('Figure ')):
                assert x not in manifest; manifest[x]=i
    assert manifest['NeurIPS Paper Checklist']>manifest['Table 4:']>manifest['References']
    assert manifest['Discussion and limitations']<manifest['References']
    assert manifest['Figure 1:']<manifest['References'] and manifest['Table 2:']<manifest['References']
    assert f.metadata['author'] in ('','Anonymous Authors')
for start in (1,7,13):
    pictures=[]
    for i in range(start,start+6):
        p=out/f'{i:02}.png'
        if p.is_file():
            im=Image.open(p).convert('RGB').resize((306,396),Image.Resampling.LANCZOS)
            dst=Image.new('RGB',(318,426),'#e4e4e4'); dst.paste(im,(6,20)); ImageDraw.Draw(dst).text((9,3),str(i),fill='black'); pictures.append(dst)
    x=Image.new('RGB',(3*318,2*426),'#e4e4e4')
    for j,i in enumerate(pictures): x.paste(i,(318*(j%3),426*(j//3)))
    x.save(out/f'spread-{start:02}.png')

def anchor(page,needle):
    p=out/f'{page:02}.txt'; all_lines=p.read_text().split('\n')
    i=next(i for i,line in enumerate(all_lines,1) if needle in line)
    return dict(path=p.as_posix(),locator=f'paper/paper.pdf p. {page}',start=i,end=i,quote=all_lines[i-1])

a=anchor(2,'finite-population'); s=anchor(manifest['Discussion and limitations'],'rows are split by row')
r=dict(revision=sha,scope='Exact-vs-exact, numerical, statistical-design, and staged-PDF review; conditional on fixed frames',disposition='ready',findings=[
    dict(id='MISSING_COMPETITIVE_PPI',claim='F4 against a published exact score-adjusted alternative',issue='Initial sweep did not include the published finite-population PPI betting baseline.',
         severity='major',evidence='confirmed',status='closed',impact='HG alone would not establish the largest score adjustment comparison.',owner='experiment',
         repair='Add PPI B/E.3 on all original audit draws and flag late comparator.',acceptance='Identical audit replay and complete Bet grid with uncertainty and negative result.',anchors=[a],
         closure=dict(revision=sha,result='Bet ran in every cell; all audited bin sufficient statistics replayed on paired seeds and the Bet grid is rendered.')),
    dict(id='NO_NOVEL_PATTERN_CLAIM',claim='Wine replay is conditional on fixed rows, not novel-pattern predictor transfer',issue='Predictor-identical input groups cross fit and evaluation row subsets.',
         severity='minor',evidence='confirmed',status='open',impact='Blocks extrapolation to independent feature patterns; does not break audit randomization on the frame.',owner='followup',
         repair='For a future transfer claim, train one predictor on a group-separated split and repeat the fixed-frame audit.',
         acceptance='A unique predictors+color key occurs in at most one of training and assessment, with the audited frame still fixed.',anchors=[s])])
Path('audit/review.json').write_text(json.dumps(r,indent=2)+'\n')
print(sha,manifest)
