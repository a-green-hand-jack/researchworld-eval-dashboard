PYTHON ?= .venv/bin/python
RUN ?= results/confirm
SUMMARY ?= results/summary
DOWNLOAD ?= data/raw
LATEXMK ?= latexmk

.PHONY: acquire test pilot run summary displays paper verify archive
acquire:
	$(PYTHON) src/datasets.py --raw $(DOWNLOAD)
test:
	OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 $(PYTHON) src/test_pipeline.py
pilot:
	$(PYTHON) src/run.py --raw $(DOWNLOAD) --output results/new_pilot --pilot
run:
	$(PYTHON) src/run.py --raw $(DOWNLOAD) --output $(RUN)
summary:
	$(PYTHON) src/summarize.py $(RUN) $(SUMMARY)
displays:
	$(PYTHON) src/render.py $(SUMMARY)/summary.json paper/generated
paper:
	cd paper && $(LATEXMK) -pdf -interaction=nonstopmode -halt-on-error paper.tex
verify:
	$(PYTHON) src/verify_results.py --run $(RUN) --summary $(SUMMARY)/summary.json
	$(PYTHON) src/verify_pdf.py paper/paper.pdf
archive:
	bash src/package.sh
