"""Loading of analysis results and shared labels for the generators. Fails on missing input."""
import os
import pandas as pd

DATASET_LABEL = {"german": "German Credit", "employment": "ACS Employment", "pubcov": "ACS Public Coverage",
                 "pima": "Pima", "gmsc": "Give Me Some Credit", "acsincome": "ACS Income"}
MODEL_KEY = {"lr": "logreg", "gbt": "gbt", "mlp": "mlp", "rf": "rf"}  # analysis key -> style key


def read_results(results_dir, name):
    path = os.path.join(results_dir, name)
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path} is missing: not drawing anything without it")
    return pd.read_csv(path)
