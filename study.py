"""
study.py: generates the data, fits and validates the model, runs the simulations, and writes
results/ and the data for the project page.

    python study.py            about a minute
    python study.py --quick    fewer repetitions, for a quick check
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import baseline as b

HERE = Path(__file__).parent
TRAIN = 30


def main(quick=False):
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    d = b.make_data()
    d.to_csv(HERE / "data" / "synthetic_airport.csv", index=False)
    d = b.add_logs(d)
    train, test = d.iloc[:TRAIN], d.iloc[TRAIN:]
    res = b.fit(train)

    table = pd.DataFrame({"estimate": res.params, "low_95": res.conf_int()[0], "high_95": res.conf_int()[1], "p": res.pvalues})
    table["truth"] = [b.TRUE.b0, b.TRUE.pax, b.TRUE.cdd]
    table.round(5).to_csv(out / "coefficients.csv", index_label="term")
    diag = b.diagnostics(res, train)
    diag.round(4).to_csv(out / "diagnostics.csv", index=False)
    wf = b.walk_forward(d)
    wf.round(4).to_csv(out / "walk_forward.csv", index=False)
    holdout = b.errors_pct(test.electricity_mwh, b.predict_mwh(res, test))
    stepwise = b.errors_pct(wf.actual, wf.predicted)

    # apply a simulated 4% saving to the six-month holdout and estimate it with the baseline
    measured = 1 - test.electricity_mwh.sum() * 0.96 / b.predict_mwh(res, test).sum()

    cov = b.coverage_trial(300 if quick else 2_000)
    share = cov.groupby("method").covers.mean()
    null = {m: b.savings_trial(0.0, after=m, before=TRAIN, reps=500 if quick else 4_000) for m in (3, 6, 12, 24)}
    sd = {m: float(v.std(ddof=1)) for m, v in null.items()}
    floor = {m: b.smallest_detectable(v) for m, v in null.items()}

    summary = {"r_squared": res.rsquared, "holdout": holdout, "walk_forward": stepwise,
               "coverage_of_95_interval": share.to_dict(), "measured_saving_when_truth_is_4pct": measured,
               "smallest_detectable_saving": floor}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=float))
    print(json.dumps(summary, indent=2, default=float))

    # divide fitted consumption into base load, passenger load and cooling load
    quiet = d.assign(cdd=0.0)
    empty = quiet.assign(ln_pax=d.ln_pax.min())
    fitted, no_heat, base = (b.predict_mwh(res, x) for x in (d, quiet, empty))
    keep = cov.groupby("method").head(1_000)
    page = {
        "months": d.month.tolist(), "actual": d.electricity_mwh.tolist(), "pax": d.passengers.tolist(),
        "cdd": d.cdd.tolist(), "temp": d.mean_temp_c.tolist(), "fitted": fitted.round(1).tolist(),
        "heat": (fitted - no_heat).round(1).tolist(), "crowd": (no_heat - base).round(1).tolist(),
        "base": round(float(base[0]), 1), "train": TRAIN, "truth": b.TRUE.pax,
        "coverage": share.round(3).to_dict(),
        "intervals": {m: keep[keep.method == m][["estimate", "low", "high"]].round(3).values.tolist() for m in ("ols", "hac", "ar1")},
        "sd": {str(k): round(v, 5) for k, v in sd.items()}, "r2": round(res.rsquared, 3), "measured4": round(float(measured), 4),
        "tests": diag.assign(value=diag.value.round(3)).values.tolist(),
        "errors": {"holdout": holdout, "walk": stepwise},
        "coef": {k: float(v) for k, v in res.params.items()},
    }
    (HERE / "docs" / "data.js").write_text("const DATA = " + json.dumps(page, separators=(",", ":"), default=float) + ";\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--quick", action="store_true")
    main(p.parse_args().quick)
