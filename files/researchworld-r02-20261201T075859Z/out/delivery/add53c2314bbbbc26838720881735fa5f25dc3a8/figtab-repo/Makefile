# usage: make figures RESULTS=/path/to/experiment-repo/results/tidy
RESULTS ?= ../experiment-repo/results/tidy
OUT ?= figures
TOUT ?= tables
figures:
	mkdir -p $(OUT) $(TOUT)
	python3 figures/fig1_regions.py $(OUT)
	python3 figures/fig2_regret.py $(RESULTS) $(OUT)
	python3 figures/fig3_coverage.py $(RESULTS) $(OUT)
	python3 figures/fig4_rank.py $(RESULTS) $(OUT)
	python3 figures/fig5_eps.py $(RESULTS) $(OUT)
	python3 figures/tables.py $(RESULTS) $(TOUT)
