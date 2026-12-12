PYTHON ?= .venv/bin/python
export OPENBLAS_NUM_THREADS := 1
export OMP_NUM_THREADS := 1
export MPLCONFIGDIR := $(CURDIR)/.matplotlib-cache
export SOURCE_DATE_EPOCH := 1796342400

.PHONY: reproduce data test analysis render pdf clean
reproduce:
	$(MAKE) data
	$(MAKE) test
	$(MAKE) analysis
	$(MAKE) render
	$(MAKE) pdf

data:
	$(PYTHON) scripts/fetch.py

test:
	$(PYTHON) scripts/test_frontier.py

analysis:
	$(PYTHON) scripts/analyze.py

render:
	$(PYTHON) scripts/render.py

pdf:
	cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build paper.tex
	cp paper/build/paper.pdf paper/paper.pdf

clean:
	rm -rf paper/build .matplotlib-cache scripts/__pycache__
