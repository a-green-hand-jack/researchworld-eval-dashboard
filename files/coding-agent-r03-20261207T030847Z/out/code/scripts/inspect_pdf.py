"""Render a PDF contact sheet and selected page previews for manual placed-figure review."""
import argparse
from hashlib import sha256
from pathlib import Path
import fitz
from PIL import Image, ImageDraw

p=argparse.ArgumentParser(description=__doc__); p.add_argument('pdf',type=Path); p.add_argument('output',type=Path); p.add_argument('--pages',type=int,nargs='*'); a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=True)
with fitz.open(a.pdf) as doc:
    h=(len(doc)+3)//4; contact=Image.new('RGB',(880,292*h),'#dce0e2'); draw=ImageDraw.Draw(contact); texts=[]
    for i,page in enumerate(doc):
        pix=page.get_pixmap(matrix=fitz.Matrix(.33,.33),alpha=False)
        img=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
        x,y=(i%4)*220,(i//4)*292; contact.paste(img,(x+8,y+7)); draw.text((x+9,y+271),str(i+1),fill='black')
        t=page.get_text(sort=True); assert t.strip()
        texts.append(f'--- PAGE {i+1} ---\n'+t)
        for idx in ([i+1] if a.pages is None or i+1 in a.pages else []):
            page.get_pixmap(matrix=fitz.Matrix(1.45,1.45),alpha=False).save(a.output/f'p{idx:02}.png')
    (a.output/'text.txt').write_text('\n'.join(texts)); contact.save(a.output/'contact.png')
    print(len(doc),'pages; SHA-256',sha256(a.pdf.read_bytes()).hexdigest())
