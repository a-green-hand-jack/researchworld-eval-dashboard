`lev_sampling.py` is copied unmodified from https://github.com/rtealwitter/leverageshap (MIT licence, see LICENSE_leverageshap;
file `leverageshap/estimators/sampling.py`). `explain_lib.run_lev` re-implements the (short) `LeverageSHAP.shap_values`
regression of `leverageshap/estimators/leverage_shap.py` of the same repository (same commit, printed in the README) on top of
our own game definition (background-averaged value function).
