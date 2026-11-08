# SurvBI-Dashboard

**Advanced time-to-event analytics to understand customers and their value.**

An end-to-end survival analytics solution for a subscription business: a Power BI semantic model and leadership report,
13 Python notebooks, and an independent Python validation of every DAX measure. It answers how long customers stay,
when and why they leave, what they are worth, how many will be lost next year, and how to prove that a retention offer works.

![Executive Summary](images/readme/report_01_executive_summary.jpg)

---

## Headline results

Built on **5,067,853 subscribers** (SQLBook), with stops observed from 1 January 2004 to 28 December 2006.

| Question | Answer |
|---|---|
| How long do customers stay? | 69.5% are still active after 1 year, 43.0% after 2 and 30.1% after 3; median tenure is 576 days |
| When is risk highest? | At the first contract anniversary: the daily risk on day 365 is 1.98%, against 0.60% the day before |
| Where do customers last longest? | Smallville (hazard ratio 0.56 vs Metropolis) and the Store channel (0.62 vs Dealer) |
| Why do they leave? | Within 3 years, 46.8% of starters stop voluntarily and 22.7% involuntarily (credit); involuntary stops come earlier |
| Is it getting worse? | Yes: anniversary risk rose from 1.22% (2004) to 2.33% (2006) |
| What is at stake? | $183.1M of fee revenue at risk in the next 12 months; 726,921 expected stops |
| What happens in 2007? | Central forecast: 767,420 stops and the base falls to 2.28M (pessimistic 2.11M) |
| Whom to protect first? | 610,881 high-risk, high-value subscribers hold $74.8M (41%) of the revenue at risk |

Why survival analysis and not churn rates: stops before 2004 were never recorded, so 39.6% of subscribers enter the data
part-way through their life. Ignoring this (left truncation) overstates one-year survival by about 10 points (79.2% vs 69.5%).
Every number in the solution is corrected for it.

---

## The leadership report

13 pages, a market drill-through and a glossary. Each page answers one management question, stated in its red header band.

| # | Page | Question |
|---|---|---|
| 1 | Executive Summary | Is the base healthy, and where should leadership focus? |
| 2 | Base Dynamics | Are we losing customers faster than we win them? |
| 3 | Survival Curves | How long do customers last, by segment? |
| 4 | Hazard and Anniversary Risk | When is the risk of stopping highest? |
| 5 | Markets and Channels | Where and through which channel do we keep customers longest? |
| 6 | Price and Rate Plan | Does what customers pay change how long they stay? |
| 7 | Stop Reasons | Why do customers leave, and when? |
| 8 | Cohorts and Trends | Is retention getting better or worse? |
| 9 | Customer Value | What is the base worth and where is value concentrated? |
| 10 | Survival Drivers | What drives survival once everything else is held equal? |
| 11 | Forecast and Risk | How many customers and how much revenue will we lose next year? |
| 12 | Retention Test Planner | How big and how long must a retention test be? |
| 13 | Method and Data Quality | Can we trust these numbers? |
| - | Segment Detail (drill-through) | Everything about one market |

### Survival curves with the custom survival visual
Kaplan-Meier with delayed entry, 95% bands, numbers at risk, medians and log-rank tests; switch between S(t), 1 - S(t) and H(t).

![Survival Curves](images/readme/report_03_survival_curves.jpg)

### When customers leave: the anniversary spike

![Hazard and Anniversary Risk](images/readme/report_04_hazard_anniversary.jpg)

### Where customers last longest

![Markets and Channels](images/readme/report_05_markets_channels.jpg)

### Why customers leave: competing risks

![Stop Reasons](images/readme/report_07_stop_reasons.jpg)

### 2007 forecast, risk tiers and the Protect now list

![Forecast and Risk](images/readme/report_11_forecast_risk.jpg)

### Sizing retention tests

![Retention Test Planner](images/readme/report_12_test_planner.jpg)

### Method and data quality

![Method and Data Quality](images/readme/report_13_method_quality.jpg)

---

## Architecture

![Architecture](images/readme/architecture.jpg)

- **Source**: SQL Server `SQLBook` (Subscribers, Calendar), with an offline extract in `data/raw` for Python.
- **Survival layer**: exact aggregated tables (no row sampling) computed by the validated Python pipeline and loaded into Power BI as Parquet through the `DataFolder` parameter.
- **Semantic model**: 28 tables, 131 measures in numbered display folders, 26 relationships.
- **Custom visual**: the survival visual reads one row per subscriber, so it uses a stratified 2% sample (101,355 subscribers) that stays within 0.1 points of the exact curves; headline numbers always come from exact measures.

![Semantic model](images/readme/semantic_model.jpg)

---

## Python analytics

13 notebooks in [`_PythonNotebook`](_PythonNotebook), executed end to end, implement the analytics techniques catalogue and export the outputs the report uses.

| Notebook | Topic |
|---|---|
| 01 | Data preparation and reconciliation |
| 02 | Observation window and left truncation |
| 03 | Life table and Kaplan-Meier (milestones, RMST) |
| 04 | Hazard profile and anniversary spikes |
| 05 | Markets, channels and rate plans (log-rank, stratified tests) |
| 06 | Stop reasons and competing risks (cumulative incidence) |
| 07 | Survival drivers, fee gap and Cox-equivalent regression |
| 08 | Parametric models and tail extrapolation |
| 09 | Cohorts, calendar trends and back-test |
| 10 | Conditional survival and customer value |
| 11 | 2007 forecast of stops, base and revenue |
| 12 | Subscriber risk scores and retention test design |
| 13 | Consolidated exports for Power BI and hypothesis verdicts |

<p>
  <img src="images/readme/py_corrected_vs_naive.jpg" width="49%" alt="Corrected vs naive survival">
  <img src="images/readme/py_daily_hazard.jpg" width="49%" alt="Daily hazard">
</p>
<p>
  <img src="images/readme/py_hazard_ratio_forest.jpg" width="49%" alt="Adjusted hazard ratios">
  <img src="images/readme/py_revenue_pareto.jpg" width="49%" alt="Revenue Pareto">
</p>

Ten hypotheses were tested: **7 Supported, 3 Partly Supported, none rejected** (see `_PythonNotebook/outputs/hypothesis_verdicts.csv`).

---

## Validated DAX

Every DAX measure is re-computed independently in Python from the raw data ([`_DaxValidation`](_DaxValidation)):
**131 of 131 measures and 28,713 of 28,713 checks agree within 1e-9**; all 18 table totals reconcile, and an independent
Kaplan-Meier (lifelines) agrees to 1e-15. Five defects were found and fixed along the way (`_DaxValidation/defect_log.csv`).

---

## Documentation

| Document | For |
|---|---|
| [`_doc/SurvivalSolution_Decision_Science_Report.pdf`](_doc/SurvivalSolution_Decision_Science_Report.pdf) | Senior management: every report visual shown large, with the decision it informs |
| [`_doc/SurvivalSolution_Master_Documentation.pdf`](_doc/SurvivalSolution_Master_Documentation.pdf) | Analysts and owners: methods, data model, measure and column dictionaries (generated from TMDL), operations |
| [`_doc/SurvivalSolution_Plan_v1.0.docx`](_doc/SurvivalSolution_Plan_v1.0.docx) | The living plan: scope, techniques catalogue, decisions, phase log |
| [`HANDOVER.md`](HANDOVER.md) | Refresh, re-validation, change procedures, health check, lessons learned |

---

## Repository layout

```
SurvBIDashboard.pbip              Power BI project (open in Power BI Desktop)
SurvBIDashboard.SemanticModel/    Semantic model (TMDL)
SurvBIDashboard.Report/           Report (PBIR), theme, custom survival visual
_PythonNotebook/                  13 notebooks, nbsrc/ sources, src/survbi package, outputs/, images/
_DaxValidation/                   Reference queries, Python DAX engine, reconciliation, results
_staging/                         SQL business rules, model and report generators
_doc/                             Plan, master documentation, decision-science report; generators in _doc/build
data/                             Extract script (raw extract is not committed)
SurvivalAnalysis-Techniques-Reference1/2/   Reference material on the techniques
```

---

## Getting started

**Requirements**: Power BI Desktop (recent build, PBIP and TMDL enabled), Python 3.12, and SQL Server with the `SQLBook` database
for the subscriber tables.

```powershell
# 1. Python environment
python -m venv .venv
.venv\Scripts\pip install -r _PythonNotebook\requirements.txt

# 2. Offline extract of SQLBook (data\raw is not in the repository)
powershell -File data\extract_sqlbook.ps1

# 3. Rebuild the survival layer and analytics outputs (about 30 minutes; Parquet files are not in the repository)
.venv\Scripts\python.exe _PythonNotebook\run_notebooks.py
```

4. Open `SurvBIDashboard.pbip` in Power BI Desktop, set the `SqlServer`, `SqlDatabase` and `DataFolder` parameters
   (`DataFolder` = the full path of `_PythonNotebook\outputs`), refresh, and click **Run** on the native-query prompts.
5. Optional: re-validate the measures with `_DaxValidation\extract_reference.py` (see its README).

Large regenerable files (raw extract, Parquet layers, Power BI cache) are excluded by `.gitignore`; the steps above rebuild them.

---

## The custom survival visual

The report uses a private Power BI custom visual ("Telecom Survival Analysis", packaged in `SurvBIDashboard.Report/CustomVisuals`) that computes Kaplan-Meier survival, cumulative churn and
the Nelson-Aalen cumulative hazard from customer-level rows, with delayed entry for left-truncated data, confidence bands,
censor marks, numbers at risk, medians and a log-rank test. Shown here on its demonstration dataset:

![Custom survival visual](images/survival-preview.png)

![Custom visual responsive layouts](images/responsive-page-preview.png)

---

## License

See [LICENSE](LICENSE).
