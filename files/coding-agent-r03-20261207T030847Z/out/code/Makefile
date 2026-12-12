PYTHON ?= python3
ARTIFACT_PDF ?= paper.pdf
export OPENBLAS_NUM_THREADS = 1
export OMP_NUM_THREADS = 1
export MKL_NUM_THREADS = 1
export PYTHONHASHSEED = 0
export SOURCE_DATE_EPOCH = 1796600000
export FORCE_SOURCE_DATE = 1
export TEXINPUTS := ./paper:$(TEXINPUTS):

.PHONY: reproduce prepare experiment evidence replay pdf verify
reproduce: prepare
	$(MAKE) experiment
	$(MAKE) evidence
	$(MAKE) verify
	$(MAKE) replay

prepare:
	bash scripts/fetch.sh
	$(PYTHON) scripts/prepare.py

experiment:
	$(PYTHON) scripts/run.py plan
	$(PYTHON) -u scripts/run.py run

# Requires validated main experiment shards.
evidence:
	$(PYTHON) scripts/theory.py
	$(PYTHON) scripts/summarize.py
	$(PYTHON) scripts/complement.py

replay:
	$(PYTHON) scripts/render.py
	$(MAKE) pdf

pdf:
	mkdir -p build
	latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build paper/paper.tex
	cp build/paper.pdf $(ARTIFACT_PDF)

verify:
	$(PYTHON) scripts/tests.py
	$(PYTHON) scripts/independent.py
