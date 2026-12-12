CXX ?= g++
PY ?= .venv/bin/python
BLAS = $(firstword $(wildcard .venv/lib/python*/site-packages/scipy.libs/libscipy_openblas-*.so))
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
export SOURCE_DATE_EPOCH=1796601600

train: train.cpp
	test -n '$(BLAS)'
	$(CXX) -O3 -march=x86-64-v3 -std=c++17 -Wall -Wextra $< $(BLAS) -Wl,-rpath,'$(abspath $(dir $(BLAS)))' -o $@

.PHONY: paper analyze clean-paper
analyze:
	$(PY) analyze.py
paper:
	$(PY) tools/fill_checklist.py
	cd paper && SOURCE_DATE_EPOCH=1796601600 latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
clean-paper:
	cd paper && latexmk -c main.tex
