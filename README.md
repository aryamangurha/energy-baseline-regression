<a href="https://aryamangurha.github.io/energy-baseline-regression/"><img src="assets/banner.svg" alt="Energy Baseline Regression and Savings Measurement" width="100%"></a>

# Energy Baseline Regression and Savings Measurement

An applied econometrics project that estimates the expected electricity consumption of a hypothetical airport and tests how reliably a regression baseline measures energy savings. All data are synthetic.

**[Project demonstration](https://aryamangurha.github.io/energy-baseline-regression/)** with consumption by component, interval coverage and detection power.

![Removing cooling load and passenger load from monthly consumption](assets/demo.gif)

## Objective

Energy savings are measured against a baseline: an estimate of what consumption would have been without the efficiency measure. The baseline has to account for weather and activity. This project examines how accurate such a baseline is, whether its confidence intervals are reliable, and how large a saving has to be before it can be detected.

## Methodology

**Data.** 36 months of synthetic data from January 2023 to December 2025, covering electricity consumption, passenger volume and cooling degree-days above 24 °C. The data are generated from known coefficients with AR(1) errors, so estimates can be compared with the true values.

**Model**

```math
\ln(\text{electricity}_t) = \beta_0 + \beta_1 \ln(\text{passengers}_t) + \beta_2 \, \text{CDD}_t + \varepsilon_t, \qquad \varepsilon_t = \rho \, \varepsilon_{t-1} + u_t
```

The first 30 months are used for training and the last six for testing. Predictions are converted from logs to MWh with Duan's smearing correction.

**Estimation and validation**

- Log-linear OLS regression, with diagnostics for collinearity, autocorrelation, heteroskedasticity, normality and structural change.
- Newey-West (HAC) standard errors with two lags.
- AR(1) feasible generalised least squares (Cochrane-Orcutt).
- Six-month holdout and walk-forward forecasts that use past data only.
- 2,000 Monte Carlo simulations of 36-month histories to measure the coverage of nominal 95% confidence intervals.
- 4,000 simulations per measurement period to estimate the minimum detectable saving at 80% power and a 5% one-sided significance level.

## Results

| Coefficient | True value | OLS estimate | 95% confidence interval |
|---|---:|---:|---:|
| Log passengers | 0.45 | 0.419 | 0.332 to 0.506 |
| Cooling degree-days | 0.00120 | 0.00114 | 0.00107 to 0.00120 |

| Forecast accuracy | Value |
|---|---:|
| Training R² | 98.2% |
| Six-month holdout CV-RMSE | 3.84% |
| Walk-forward CV-RMSE | 2.55% |

| Method | Coverage of nominal 95% intervals, 2,000 simulations |
|---|---:|
| OLS | 83.2% |
| Newey-West (HAC) | 82.4% |
| AR(1) feasible GLS | 89.8% |

| Measurement period | Minimum detectable saving |
|---|---:|
| 3 months | 5.0% |
| 6 months | 4.6% |
| 12 months | 4.0% |
| 24 months | 4.5% |

- The model fits the data closely, but OLS intervals are too narrow because the errors are autocorrelated. AR(1) GLS improves coverage without reaching 95%.
- In this experiment, with 36 monthly observations, Newey-West errors do not improve on OLS coverage.
- When a 4% saving is applied to the six-month holdout, the model estimates a saving of 6.2%. A single period of this length can give an inaccurate estimate.

**Regression diagnostics, training sample**

| Test | Value | Interpretation |
|---|---:|---|
| R squared | 0.982 | Share of the variation in ln(electricity) explained |
| VIF, passengers | 1.104 | Values above 5 suggest collinearity between the regressors |
| Durbin-Watson | 1.518 | Values near 2 indicate no first-order autocorrelation |
| Breusch-Godfrey p, 2 lags | 0.056 | Null hypothesis: no autocorrelation in the errors |
| Breusch-Pagan p | 0.202 | Null hypothesis: constant error variance |
| Jarque-Bera p | 0.771 | Null hypothesis: normally distributed errors |
| Chow p, split at midpoint | 0.153 | Null hypothesis: stable coefficients |

The Breusch-Godfrey test does not reject the absence of autocorrelation at the 5% level, although the data were generated with it. With 30 observations, the test has limited power.

## Tools

Python, NumPy, pandas, SciPy, statsmodels and pytest. The demonstration page uses JavaScript, HTML and CSS and displays the output of the Python study.

## Limitations

- All data are synthetic. The results describe the simulated data-generating process and not performance at an actual airport.
- The model measures electricity consumption in MWh. It does not measure the electricity bill.
- The coverage results come from one design with 36 months and one error structure. They are not a general assessment of Newey-West methods.
- The regression uses the same functional form that generated the data. Real applications would add specification error, meter faults and changes in floor area.

## Reproducibility

```bash
pip install -r requirements.txt
python study.py            # full study, about one minute
python study.py --quick    # fewer repetitions
pytest
```

| Path | Contents |
|---|---|
| `baseline.py` | Data generator, regression, diagnostics and simulations |
| `study.py` | Runs the study and writes the outputs |
| `data/synthetic_airport.csv` | Synthetic monthly data |
| `results/` | CSV and JSON outputs |
| `docs/` | Demonstration page |

Random seeds are fixed, so the results are identical on each run.

## Licence

Code is released under the [MIT Licence](LICENSE). The fonts in `docs/fonts` are used under the [SIL Open Font License](docs/fonts/OFL.txt). Student project for learning. Not investment advice.
