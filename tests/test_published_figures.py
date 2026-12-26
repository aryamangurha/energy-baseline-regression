"""The README and the project page quote results. These tests fail if the quoted figures no
longer match the saved outputs or the settings used in the code."""
import inspect
import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd

import baseline as b

ROOT = Path(__file__).parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
PAGE = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
S = json.loads((ROOT / "results" / "summary.json").read_text())


def pct(v, digits=1):
    return f"{Decimal(str(round(v * 100, 6))).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP)}%"


def test_quoted_results():
    figures = [pct(S["r_squared"]), pct(S["holdout"]["cv_rmse"], 2), pct(S["walk_forward"]["cv_rmse"], 2), pct(S["measured_saving_when_truth_is_4pct"]),
               *map(pct, S["coverage_of_95_interval"].values()), *map(pct, S["smallest_detectable_saving"].values())]
    for f in figures:
        assert f in README and f in PAGE, f


def test_sample_and_simulation_counts():
    d = pd.read_csv(ROOT / "data" / "synthetic_airport.csv")
    assert (len(d), d.month.iloc[0], d.month.iloc[-1]) == (36, "2023-01", "2025-12")
    assert inspect.signature(b.coverage_trial).parameters["reps"].default == 2_000
    assert inspect.signature(b.savings_trial).parameters["reps"].default == 4_000
    for text in (README, PAGE):
        assert "2,000" in text and "4,000" in text and "January 2023 to December 2025" in text and "synthetic" in text.lower()
