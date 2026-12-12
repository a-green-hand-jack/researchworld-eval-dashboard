"""Paths and loaders for the figure/table generators. Every number comes from `results/`."""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

import style

ROOT = Path(__file__).resolve().parents[2]
RES = Path(os.environ.get("RESULTS_DIR", ROOT / "results"))
OUT = Path(os.environ.get("FIGURES_OUT", ROOT / "figures"))

BOARDS = {"helm": "HELM MMLU", "ollb": "Open LLM Leaderboard", "ollbraw": "OLLB (raw scores)"}


def raw(board, variant="dedup"):
    d = pd.read_csv(RES / "raw" / f"{board}_{variant}_K20.csv.gz")
    return d


def headline(board):
    """Cap B, raw points, breadth unrestricted (k = m): the headline cost per target and rule."""
    d = raw(board)
    kmax = d.k.max()
    h = d[(d.cap == "B") & (d.currency == "raw") & (d.k == kmax)]
    return h, int(kmax)


def verdict(board):
    return json.load(open(RES / "verdict" / f"{board}_dedup_K20.json"))


def matrix(board, rules=style.RULES):
    """Targets (ordered by official rank) x rules, headline cost in points; NaN = infeasible."""
    h, _ = headline(board)
    p = h.pivot(index=["rank_official", "target"], columns="rule", values="points").sort_index()
    return p[[r for r in rules if r in p.columns]]


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.pdf", bbox_inches=None)
