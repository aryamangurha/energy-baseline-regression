"""
baseline.py: regression baseline for monthly electricity consumption.

Electricity consumption depends on cooling demand and passenger volume. The baseline
estimates expected consumption given both, so that savings can be measured against it.
The building is a hypothetical airport:

    ln(electricity) = b0 + b1 ln(passengers) + b2 (cooling degree-days) + error

ALL DATA ARE SYNTHETIC. They are generated below from known coefficients, so the accuracy
of the estimates and of their confidence intervals can be measured directly.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.diagnostic import acorr_breusch_godfrey, het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.stattools import durbin_watson, jarque_bera

SEED = 20261019
CDD_BASE = 24.0
X_COLS = ["ln_pax", "cdd"]


@dataclass(frozen=True)
class Truth:
    """Parameters of the data-generating process. The regression does not use them."""
    b0: float = 2.85
    pax: float = 0.45          # 10% more passengers, about 4.4% more electricity
    cdd: float = 0.0012        # one more degree-day, 0.12% more electricity
    sigma: float = 0.022
    rho: float = 0.35          # correlation between consecutive monthly errors


TRUE = Truth()
CLIMATE = {1: 16, 2: 19.5, 3: 25, 4: 30.5, 5: 33.5, 6: 33.5, 7: 30.5, 8: 29.5, 9: 29,
           10: 26.5, 11: 21.5, 12: 17}


# ------------------------------------------------------------------ data
def drivers(rng: np.random.Generator, months: int = 36) -> pd.DataFrame:
    dates = pd.date_range("2023-01-01", periods=months, freq="MS")
    m = dates.month.values
    temp = np.array([CLIMATE[k] for k in m]) + rng.normal(0, 0.9, months)
    cdd = dates.days_in_month.values * np.clip(temp - CDD_BASE, 0, None)
    season = 1 + 0.06 * np.cos(2 * np.pi * (m - 11) / 12)
    pax = 430_000 * 1.0075 ** np.arange(months) * season * np.exp(rng.normal(0, 0.025, months))
    return pd.DataFrame({"month": dates.strftime("%Y-%m"), "passengers": pax,
                         "mean_temp_c": temp, "cdd": cdd})


def errors(rng: np.random.Generator, months: int, truth: Truth = TRUE) -> np.ndarray:
    u = rng.normal(0, truth.sigma, months)
    e = np.zeros(months)
    for i in range(months):
        e[i] = (truth.rho * e[i - 1] if i else 0) + u[i]
    return e


def make_data(seed: int = SEED, months: int = 36, truth: Truth = TRUE) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    d = drivers(rng, months)
    ln_e = truth.b0 + truth.pax * np.log(d.passengers) + truth.cdd * d.cdd + errors(rng, months, truth)
    d["electricity_mwh"] = np.exp(ln_e).round(1)
    d["passengers"] = d.passengers.round().astype(int)
    d["mean_temp_c"], d["cdd"] = d.mean_temp_c.round(1), d.cdd.round(1)
    return d[["month", "electricity_mwh", "passengers", "mean_temp_c", "cdd"]]


def add_logs(d: pd.DataFrame) -> pd.DataFrame:
    return d.assign(ln_e=np.log(d.electricity_mwh), ln_pax=np.log(d.passengers))


# ------------------------------------------------------------------ fit and predict
def fit(d: pd.DataFrame, hac_lags: int | None = None):
    X = sm.add_constant(d[X_COLS])
    if hac_lags:
        return sm.OLS(d.ln_e, X).fit(cov_type="HAC", use_t=True,
                                     cov_kwds={"maxlags": hac_lags, "use_correction": True})
    return sm.OLS(d.ln_e, X).fit()


def fit_ar1(d: pd.DataFrame, rounds: int = 8):
    """Feasible GLS (Cochrane-Orcutt): estimate the AR(1) error correlation and refit without it."""
    return sm.GLSAR(d.ln_e, sm.add_constant(d[X_COLS]), rho=1).iterative_fit(maxiter=rounds)


def smearing(res) -> float:
    """
    Correction for retransformation bias in a log model (Duan, 1983): predictions are
    multiplied by the mean of the exponentiated residuals.
    """
    return float(np.mean(np.exp(res.resid)))


def predict_mwh(res, d: pd.DataFrame) -> np.ndarray:
    X = sm.add_constant(d[X_COLS], has_constant="add")
    return np.asarray(np.exp(res.predict(X)) * smearing(res))


def errors_pct(actual, predicted) -> dict:
    a, p = np.asarray(actual), np.asarray(predicted)
    return {"cv_rmse": float(np.sqrt(np.mean((a - p) ** 2)) / a.mean()),
            "bias": float((a - p).sum() / a.sum())}


def diagnostics(res, d: pd.DataFrame) -> pd.DataFrame:
    X = sm.add_constant(d[X_COLS])
    half = len(d) // 2
    ssr = sum(fit(part).ssr for part in (d.iloc[:half], d.iloc[half:]))
    k, n = 3, len(d)
    chow = ((res.ssr - ssr) / k) / (ssr / (n - 2 * k))
    rows = [
        ("R squared", res.rsquared, "share of the variation in ln(electricity) explained"),
        ("VIF, passengers", variance_inflation_factor(X.values, 1), "values above 5 suggest collinearity between the regressors"),
        ("Durbin-Watson", durbin_watson(res.resid), "values near 2 indicate no first-order autocorrelation"),
        ("Breusch-Godfrey p, 2 lags", acorr_breusch_godfrey(res, nlags=2, result_object=False)[1], "null hypothesis: no autocorrelation in the errors"),
        ("Breusch-Pagan p", het_breuschpagan(res.resid, X)[1], "null hypothesis: constant error variance"),
        ("Jarque-Bera p", jarque_bera(res.resid)[1], "null hypothesis: normally distributed errors"),
        ("Chow p, split at midpoint", float(stats.f.sf(chow, k, n - 2 * k)), "null hypothesis: stable coefficients"),
    ]
    return pd.DataFrame(rows, columns=["test", "value", "reading"])


# ------------------------------------------------------------------ validation and simulation
def walk_forward(d: pd.DataFrame, start: int = 18, horizon: int = 1) -> pd.DataFrame:
    """Refit each month on past data only, then predict the next month."""
    rows = []
    for t in range(start, len(d) - horizon + 1):
        nxt = d.iloc[t + horizon - 1:t + horizon]
        rows.append({"month": nxt.month.iloc[0], "actual": nxt.electricity_mwh.iloc[0],
                     "predicted": predict_mwh(fit(d.iloc[:t]), nxt)[0]})
    return pd.DataFrame(rows).assign(error=lambda x: x.actual / x.predicted - 1)


def coverage_trial(reps: int = 2_000, months: int = 36, seed: int = 1, truth: Truth = TRUE) -> pd.DataFrame:
    """
    Monte Carlo coverage of nominal 95% confidence intervals for the passenger coefficient.
    Each repetition draws new data from the same process and records whether the interval
    contains the true value. Newey-West errors use two lags.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(reps):
        d = drivers(rng, months)
        d["ln_pax"] = np.log(d.passengers)
        d["ln_e"] = truth.b0 + truth.pax * d.ln_pax + truth.cdd * d.cdd + errors(rng, months, truth)
        for name, res in (("ols", fit(d)), ("hac", fit(d, hac_lags=2)), ("ar1", fit_ar1(d))):
            lo, hi = np.asarray(res.conf_int())[1]
            rows.append((name, np.asarray(res.params)[1], lo, hi, lo <= truth.pax <= hi))
    return pd.DataFrame(rows, columns=["method", "estimate", "low", "high", "covers"])


def savings_trial(true_saving: float, after: int = 6, before: int = 30, reps: int = 4_000,
                  seed: int = 2, truth: Truth = TRUE) -> np.ndarray:
    """
    Fit a baseline on `before` months, apply a true saving to the next `after` months, and
    estimate the saving against the baseline. Returns the estimated savings.
    """
    rng = np.random.default_rng(seed)
    out = np.empty(reps)
    n = before + after
    for r in range(reps):
        d = drivers(rng, n)
        X = np.column_stack([np.ones(n), np.log(d.passengers), d.cdd])
        y = X @ [truth.b0, truth.pax, truth.cdd] + errors(rng, n, truth)
        beta, *_ = np.linalg.lstsq(X[:before], y[:before], rcond=None)
        smear = np.exp(y[:before] - X[:before] @ beta).mean()
        expected = np.exp(X[before:] @ beta).sum() * smear
        out[r] = 1 - np.exp(y[before:]).sum() * (1 - true_saving) / expected
    return out


def smallest_detectable(null: np.ndarray, power: float = 0.80, size: float = 0.05) -> float:
    """
    Smallest true saving that is significant at level `size` (one-sided) with probability
    `power`, given the distribution of estimates when there is no true saving.
    """
    sd = null.std(ddof=1)
    return float((stats.norm.ppf(1 - size) + stats.norm.ppf(power)) * sd)
