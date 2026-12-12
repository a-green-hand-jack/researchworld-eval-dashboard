#!/bin/bash
# fills placeholders in every paper/*.tex source template and compiles; usage: bash code/build_all_paper.sh
set -e; cd /work/paper; mkdir -p build; . /work/env/bin/activate
for f in abstract sec_intro sec_related sec_method sec_setup sec_results sec_discussion appendix; do python /work/code/build_paper.py $f.tex build/$f.tex; done
cp head.tex checklist_filled.tex references.bib neurips_2026.sty main.tex.in build/ 2>/dev/null; cp main.tex.in build/main.tex; rm -rf build/figs build/tabs; cp -r figs tabs build/
cd build && pdflatex -interaction=nonstopmode main.tex > /dev/null 2>&1; bibtex main > /dev/null 2>&1; pdflatex -interaction=nonstopmode main.tex > /dev/null 2>&1; pdflatex -interaction=nonstopmode main.tex 2>&1 | grep -E "Overfull|Undefined|undefined|Warning.*multiply|Error" | head; ls -la main.pdf
