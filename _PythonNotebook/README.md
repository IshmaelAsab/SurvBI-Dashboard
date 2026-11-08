# Python analytics notebooks

Phase 3 of the Subscriber Survival Intelligence solution: 13 reproducible notebooks that apply the survival techniques in the plan's catalogue to the offline data (`data/raw`), test hypotheses H1 to H10, and export results for the Power BI model (Phase 4).

## Structure

| Path | Contents |
|---|---|
| `nbsrc/NN_*.py` | Notebook sources (jupytext percent format): edit these, not the `.ipynb` |
| `NN_*.ipynb` | Executed notebooks, generated from `nbsrc/` |
| `src/survbi/` | Shared library: `data` (layers, observation windows), `lifetable` (Kaplan-Meier with left truncation, Greenwood, Nelson-Aalen, cumulative incidence, RMST, log-rank), `models` (piecewise-exponential hazard regression), `plots` (chart standards), `report` (hypothesis verdicts) |
| `parquet/` | Clean analysis layers written by Notebook 01, plus intermediate scores; `data_dictionary.csv` |
| `outputs/` | Files for Power BI and documentation (see `outputs_dictionary.csv`) |
| `images/` | Every figure, prefixed with its notebook number |
| `requirements.txt` | Python 3.12 packages (project `.venv`) |

The transformation rules are **not** duplicated: `src/survbi/data.py` reuses the Phase 2 validated pipeline (`_DaxValidation/pipeline.py`), which reproduces the Power BI model at 1e-9.

## Notebooks

| # | Notebook | Techniques | Hypotheses |
|---|---|---|---|
| 01 | Data preparation and reconciliation | Integrity checks, clean layers, reconciliation with Power BI | - |
| 02 | Observation window and left truncation | Truncation detection, naive vs corrected curves, bias by band and market | H5 |
| 03 | Life table and Kaplan-Meier | Life table, KM with Greenwood band, Nelson-Aalen, milestones, RMST, lifelines check | - |
| 04 | Hazard profile and anniversary risk | Daily hazard, spike finder, anniversary windows by reason, 365-day hazard over time | H3 |
| 05 | Markets, channels and rate plans | Segment KM, k-group and stratified log-rank, hazard ratio by tenure band | H1 |
| 06 | Stop reasons and competing risks | Cause-specific hazards, cumulative incidence, fate of a new customer | H7 |
| 07 | Survival drivers: fee and hazard regression | Fee gap with CIs, piecewise-exponential model (5.07M), PH check, lifelines Cox, probit | H2, H4 |
| 08 | Parametric models and tail extrapolation | Distribution fits with truncation, Weibull tail, sensitivity, Weibull AFT, tolerance statements | - |
| 09 | Cohorts, calendar trends and back-testing | Cohort KM, calendar-window hazards, 2006 back-test | H6, H8 |
| 10 | Conditional survival and customer value | Conditional survival, RMST revenue, year-two Pareto, value of the active base | H9, H10 |
| 11 | Forecast: stops, base and revenue for 2007 | Existing-base and new-start forecasts with back-test ranges | - |
| 12 | Risk scores and retention-test design | Subscriber risk scores with back-test, tiers, Schoenfeld sizes, group-sequential, non-inferiority, cluster | - |
| 13 | Consolidated exports | `subscriber_analytics.parquet` and output inventory, verdict summary | all |

Every analysis notebook follows: **Introduction and hypotheses → Review → Methodology → Analysis → Conclusion → Recommendations**, and records verdicts (Supported / Partly Supported / Rejected) with evidence and caveats in `outputs/hypothesis_verdicts.csv`.

## Run

From the project root, with the project virtual environment:

```
.venv\Scripts\python.exe _PythonNotebook\run_notebooks.py          # all, in order (about 30 minutes)
.venv\Scripts\python.exe _PythonNotebook\run_notebooks.py 05 06    # selected notebooks
```

Notebook 01 must run first (it writes the Parquet layers); 10 needs 08; 11 and 12 need 08 and 09; 13 needs 07, 10, 11 and 12.

## Chart standards

Validated colour-blind-safe categorical palette in fixed order (`plots.PALETTE`, checked with the dataviz validator), red reserved for risk, single y-axis, direct labels for up to four series and legends otherwise, recessive grid. Every figure is saved to `images/` with its notebook prefix.
