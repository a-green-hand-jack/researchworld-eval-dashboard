PY ?= .venv/bin/python
RUN = OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 $(PY)

.PHONY: data verify test analyze render pdf reproduce bundle

data:
	$(PY) code/download.py

verify:
	$(PY) code/download.py --verify-only

test:
	$(RUN) -m unittest discover -s code -v

analyze: verify
	$(RUN) code/experiment.py

render:
	$(RUN) code/render.py

pdf:
	cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex

bundle: pdf
	$(PY) code/bundle.py

# Serial recipe so that even `make -j reproduce` respects the dependency order.
reproduce:
	$(MAKE) data
	$(MAKE) test
	$(MAKE) analyze
	$(MAKE) render
	$(MAKE) pdf
