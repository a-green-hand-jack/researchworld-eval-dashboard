PYTHON ?= .venv/bin/python
JOBS ?= 4
TEXINPUTS := ./template//:$(TEXINPUTS):
BSTINPUTS := ./template//:$(BSTINPUTS):
export TEXINPUTS BSTINPUTS

.PHONY: all pdf analysis experiments test
all: pdf

pdf:
	latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex

analysis:
	$(PYTHON) analyze.py

experiments:
	$(PYTHON) run.py --jobs $(JOBS) --test pilot calibrate screen main late scope extend components

test:
	$(PYTHON) run.py --test
