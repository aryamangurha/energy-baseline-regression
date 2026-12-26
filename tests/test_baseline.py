from dataclasses import replace

import numpy as np
import pytest

import baseline as b

DATA = b.add_logs(b.make_data())


def test_the_same_seed_gives_the_same_data():
    assert b.make_data().equals(b.make_data())
    assert DATA.electricity_mwh.iloc[0] == 6190.7


def test_coefficients_are_recovered_without_noise():
    clean = replace(b.TRUE, sigma=0.0)
    res = b.fit(b.add_logs(b.make_data(truth=clean)))
    assert res.params["ln_pax"] == pytest.approx(clean.pax, abs=1e-3)
    assert res.params["cdd"] == pytest.approx(clean.cdd, abs=1e-5)


def test_smearing_removes_the_log_bias():
    res = b.fit(DATA)
    raw = np.exp(res.fittedvalues).sum() / DATA.electricity_mwh.sum()
    fixed = b.predict_mwh(res, DATA).sum() / DATA.electricity_mwh.sum()
    assert abs(fixed - 1) <= abs(raw - 1)


def test_walk_forward_only_uses_the_past():
    changed = DATA.copy()
    changed.loc[30:, "electricity_mwh"] *= 2
    a, c = b.walk_forward(DATA), b.walk_forward(b.add_logs(changed))
    assert a.predicted[:12].equals(c.predicted[:12])


def test_ols_intervals_undercover_with_autocorrelated_errors():
    share = b.coverage_trial(400).groupby("method").covers.mean()
    assert share["ols"] < 0.90
    assert share["ar1"] > share["ols"]


def test_ols_intervals_are_calibrated_with_independent_errors():
    share = b.coverage_trial(400, truth=replace(b.TRUE, rho=0.0)).groupby("method").covers.mean()
    assert 0.92 < share["ols"] < 0.98


def test_savings_are_measured_without_bias_on_average():
    assert b.savings_trial(0.04, reps=1500).mean() == pytest.approx(0.04, abs=0.002)
