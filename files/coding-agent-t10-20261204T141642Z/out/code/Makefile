PYTHON ?= .venv/bin/python
CXX ?= g++
CXXFLAGS ?= -O3
THREAD_LIMIT = OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1

.PHONY: env data engine audit report paper reproduce

env:
	python3 -m venv .venv
	.venv/bin/python -m pip install -r requirements.txt

data:
	$(PYTHON) code/fetch_data.py

engine: code/intervals.so

code/intervals.so: code/intervals.cpp
	$(CXX) -std=c++17 $(CXXFLAGS) -Wall -Wextra -shared -fPIC $< -o $@

audit: engine
	mkdir -p results
	$(THREAD_LIMIT) $(PYTHON) code/audit.py > results/audit.log

report:
	$(THREAD_LIMIT) $(PYTHON) code/report.py

paper:
	$(PYTHON) code/fill_checklist.py
	latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex

reproduce: engine data
	mkdir -p results
	$(THREAD_LIMIT) $(PYTHON) code/experiment.py > results/experiment.log
	$(MAKE) audit
	$(MAKE) report
	$(MAKE) paper
