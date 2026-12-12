#!/usr/bin/env python3
"""Development renderer test; never a research result or a manuscript input."""
import importlib.util
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
loader = importlib.util.spec_from_file_location("rate_profile", ROOT / "scripts/rate_profile.py")
profile = importlib.util.module_from_spec(loader)
loader.loader.exec_module(profile)


def mark(row, series, value, *, lo=None, hi=None, kind="none", method="none", note=""):
    return dict(id=f"{row}/{series}", row=row, series=series, value=value, lo=lo, hi=hi,
                planned=11, eligible=10, attempted=9, used=0 if value is None else 8,
                events=None, unit="fixture unit", slice="test-only", layer="illustrative",
                uncertainty=kind, method=method, display="missing" if value is None else "main", note=note)


def make_spec():
    return {
        "rows": [dict(id="a", label="Fixture A", group="a", support="8"),
                 dict(id="b", label="Fixture B", group="a", support="8"),
                 dict(id="c", label="Fixture C", group="c", support="8")],
        "series": {"a": {"style": "joint", "label": "Fixture point"},
                   "b": {"style": "signed", "label": "Fixture alternate", "lane": 0.27},
                   "p": {"style": "decision", "label": "Fixture interval"}},
        "legend": ["a", "b", "p"],
        "support_title": "used",
        "panels": [dict(id="t", title="Nested\nfixture", series=["a", "b"], marks=[
            mark("a", "a", 0), mark("b", "a", 1), mark("c", "a", 1),
            mark("a", "b", 0), mark("b", "b", None, note="Undefined fixture rate"), mark("c", "b", 0.125),
        ]), dict(id="p", title="Primary\nfixture", guide=0.90, series=["p"], marks=[
            mark("a", "p", 0.55, lo=0.66, hi=0.76, kind="ci", method="Displaced fixture interval"),
            mark("b", "p", 0.87, lo=0.87, hi=0.95, kind="bound", method="Fixture uncertainty set"),
            mark("c", "p", None, note="Undefined fixture interval"),
        ])],
    }


def expected_mark(mark_id, slot, val, lo=None, hi=None, kind="none", method="none", note=""):
    return dict(id=mark_id, x=slot, y=val, lo=lo, hi=hi,
                planned=11, eligible=10, attempted=9, used=int(val is not None)*8,
                events=None, unit="fixture unit", slice="test-only", layer="illustrative",
                uncertainty=kind, method=method, display="main" if val is not None else "missing",
                series=mark_id[-1], note=note)


def expected():
    axis = dict(x=dict(scale="linear", min=-0.5, max=2.5, unit="row slot"),
                y=dict(scale="linear", min=-0.06, max=1.06, unit="proportion"))
    return {"panels": [dict(id="t", axis=axis, marks=[
        expected_mark("a/a", 0, 0), expected_mark("b/a", 1, 1), expected_mark("c/a", 2, 1),
        expected_mark("a/b", 0.27, 0), expected_mark("b/b", 1.27, None, note="Undefined fixture rate"),
        expected_mark("c/b", 2.27, 0.125),
    ]), dict(id="p", axis=axis, marks=[
        expected_mark("a/p", 0, 0.55, 0.66, 0.76, "ci", "Displaced fixture interval"),
        expected_mark("b/p", 1, 0.87, 0.87, 0.95, "bound", "Fixture uncertainty set"),
        expected_mark("c/p", 2, None, note="Undefined fixture interval"),
    ])]}


def main(path):
    path.mkdir(parents=True, exist_ok=True)
    generated = profile.render(make_spec(), path / "fixture_only.pdf")
    (path / "observed.json").write_text(json.dumps(generated), encoding="utf-8")
    (path / "expected.json").write_text(json.dumps(expected()), encoding="utf-8")
    for failure_mode in ("out-of-domain", "silent omission", "failed-as-zero"):
        bad = make_spec()
        if failure_mode == "out-of-domain":
            bad["panels"][1]["marks"][0]["hi"] = 1.1
        elif failure_mode == "silent omission":
            bad["panels"][0]["marks"].pop()
        elif failure_mode == "failed-as-zero":
            bad["panels"][0]["marks"][4]["value"] = 0
        try:
            profile.render(bad, path / "must_not_exist.pdf")
        except ValueError:
            continue
        raise AssertionError(f"renderer accepted {failure_mode}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
