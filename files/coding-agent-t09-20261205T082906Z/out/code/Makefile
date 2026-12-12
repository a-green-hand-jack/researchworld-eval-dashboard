SHELL := /bin/bash
PY ?= .venv/bin/python
export OPENBLAS_NUM_THREADS := 1
export OMP_NUM_THREADS := 1
export MKL_NUM_THREADS := 1
export SOURCE_DATE_EPOCH := 1796428800
export FORCE_SOURCE_DATE := 1

.PHONY: paper simulate reduce verify all
paper:
	latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex
simulate:
	bash fetch_data.sh
	$(PY) simulate.py
reduce:
	$(PY) summarize.py
verify:
	$(PY) verify.py
# These stages overwrite the shipped results with the regenerated outputs.
all:
	$(MAKE) simulate
	$(MAKE) reduce
	$(MAKE) paper
	$(MAKE) verify
