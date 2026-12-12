SHELL := /bin/bash
PY ?= .venv/bin/python
export OPENBLAS_NUM_THREADS := 1
export OMP_NUM_THREADS := 1
export SOURCE_DATE_EPOCH := 1796601600
export FORCE_SOURCE_DATE := 1
.PHONY: all fetch check-inputs analyze verify render paper clean
all: fetch
	$(MAKE) analyze verify render paper
fetch:
	$(PY) src/fetch.py
check-inputs:
	$(PY) src/fetch.py --verify-only
analyze:
	$(PY) src/run.py
verify:
	$(PY) src/verify.py
render:
	$(PY) src/report.py
paper:
	mkdir -p build
	latexmk -pdf -halt-on-error -interaction=nonstopmode -outdir=build paper.tex
	cp build/paper.pdf paper.pdf
clean:
	rm -rf results generated build paper.pdf
