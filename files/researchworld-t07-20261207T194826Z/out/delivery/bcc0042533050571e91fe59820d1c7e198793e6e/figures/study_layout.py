"""Presentation constants for the planned NeurIPS exhibits, not measured values."""

COLUMN_BP = 396
PLOT_FONT_BP = 9
MAX_FIGURE_HEIGHT_BP = 0.36 * 9 * 72

OPENLLM = {
    "arc_challenge": "ARC Challenge",
    "bbh": "BBH",
    "gpqa": "GPQA",
    "ifeval": "IFEval",
    "mmlu_pro": "MMLU-Pro",
    "musr": "MuSR",
    "openllm_math": "MATH (OpenLLM)",
}
HELM = {
    "commonsense": "Commonsense",
    "gsm": "GSM",
    "legalbench": "LegalBench",
    "math": "MATH (HELM)",
    "med_qa": "MedQA",
    "mmlu": "MMLU",
}
WORKFLOWS = {
    "strat_crossfit": "Honest cross-fit",
    "aipw_equation": "AIPW (equation)",
    "aipw_upstream_code": "AIPW (pinned code)",
    "srs": "Simple random mean",
    "strat_mean": "Stratified mean",
    "fixed_mean_diff": "Fixed-source difference",
    "uniform_crossfit": "Uniform cross-fit",
    "anchor_weighted": "Weighted anchors (binary)",
    "p_irt": "p-IRT",
    "gp_irt": "g-pIRT",
}


def forest_layout(height_bp):
    if not 0 < height_bp <= MAX_FIGURE_HEIGHT_BP:
        raise ValueError("main artwork exceeds paper's 0.36-text-height target")
    return {"width_bp": COLUMN_BP, "height_bp": height_bp, "font_bp": PLOT_FONT_BP}


def practical_rows():
    """The complete task × indicated budget grid, in reading order."""
    return (
        {"point": "macro_50", "label": "Macro · 50 items", "emphasis": True},
        *({"point": f"{key}_50", "label": label, "separator_before": i == 0}
          for i, (key, label) in enumerate(OPENLLM.items())),
        {"point": "macro_20", "label": "Macro · 20 items", "separator_before": True},
        {"point": "macro_100", "label": "Macro · 100 items"},
    )


def practical_axes():
    """Decision references come from the protocol, not from the estimates."""
    zero = {"value": 0, "kind": "zero"}
    return {
        "mae": {"title": "(a) Score error", "unit": "score pp", "xlabel": "MAE gain (score pp)",
                "references": [zero, {"value": 0.5, "kind": "margin"}]},
        "pair_loss": {"title": "(b) Ranking error", "unit": "pair-loss pp", "xlabel": "Pair-loss gain (pp)",
                      "show_labels": False, "references": [zero, *(
                          {"value": x, "kind": "margin"} for x in (-1, 1))]},
    }


MATCHED = {
    "correction": ("same_panel_reuse_half", "strat_crossfit", "Correction only"),
    "fit_rule": ("same_panel_reuse_all", "same_panel_reuse_half", "Fitting rule"),
    "net_matched": ("same_panel_reuse_all", "strat_crossfit", "Net effect"),
}
