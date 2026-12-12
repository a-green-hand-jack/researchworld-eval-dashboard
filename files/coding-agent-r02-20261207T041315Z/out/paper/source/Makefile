PY ?= .venv/bin/python
WORKERS ?= 4

.PHONY: all plan pilot experiment report pdf verify full
all: report pdf
plan:
	$(PY) experiment.py --plan
pilot:
	$(PY) experiment.py --pilot --workers $(WORKERS)
experiment:
	$(PY) experiment.py --workers $(WORKERS)
report:
	$(PY) report.py
pdf:
	$(PY) fill_checklist.py
	TEXINPUTS=venue: latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex
verify:
	$(PY) verify.py
full:
	$(MAKE) experiment
	$(MAKE) report
	$(MAKE) pdf
	$(MAKE) verify
