# Survival Analytics Solution: hand-over and maintenance runbook

Status at hand-over (08 Nov 2026): all phases (Step 1 to Phase 7) delivered. 131 of 131 DAX measures validated in Python
(28,713 checks at 1e-9); 13 notebooks execute end to end; 15-page report reviewed page by page in Power BI Desktop.

## What is delivered

| Deliverable | Where |
|---|---|
| Power BI project (semantic model + leadership report) | `SurvBIDashboard.pbip`, `SurvBIDashboard.SemanticModel\`, `SurvBIDashboard.Report\` |
| Python analytics (13 notebooks, package, outputs) | `_PythonNotebook\` (see its `README.md`) |
| DAX validation (Python re-computation of every measure) | `_DaxValidation\` (see its `README.md`) |
| SQL business rules (reference) and generators | `_staging\sql\`, `_staging\build_report.py`, `_staging\build_m.py` |
| Living plan | `_doc\SurvivalSolution_Plan_v1.0.docx` |
| Master documentation (dictionaries, operations) | `_doc\SurvivalSolution_Master_Documentation.docx` / `.pdf` |
| Decision-science report for senior management | `_doc\SurvivalSolution_Decision_Science_Report.docx` / `.pdf` |
| Backups taken before every change | `_backup\` (dated folders) |

## Routine operations

All commands run from the project root with the project virtual environment (`.venv`, Python 3.12).

| Task | How | When |
|---|---|---|
| Refresh subscriber data | In Power BI Desktop refresh `Subscribers`, `Date` and `DQ Exclusions` (SQL Server SQLBook native queries; click **Run** on the native-query prompt). Re-extract `data\raw` with `data\extract_sqlbook.ps1` so Python sees the same data. | On each data load |
| Refresh survival tables and Python scores | `.venv\Scripts\python.exe _PythonNotebook\run_notebooks.py` (all 13 notebooks, about 30 minutes), then in Power BI refresh the Parquet/CSV tables: Survival Input, Survival Curve, Survival Visual Feed, Survival Visual Sample, Subscriber Analytics, Forecast, Hazard Ratios, Hypothesis Verdicts, Test Sizes, Sequential Boundaries. | Monthly, or after each data load |
| Re-validate measures | With the model open in Desktop: `.venv\Scripts\python.exe _DaxValidation\extract_reference.py`, then `build_notebook.py` and execute `00_dax_validation.ipynb` (steps in `_DaxValidation\README.md`). Accept only if `results\summary.md` shows 100% pass. | After any measure, model or data-rule change |
| Change the model | Back up `SurvBIDashboard.SemanticModel\definition` to `_backup\`. Either edit live in Desktop and **save immediately**, or edit TMDL with Desktop **closed**. Every new measure needs a description, format string and numbered display folder, and a Python equivalent in `_DaxValidation\dax_engine.py`. | As needed, with model-owner approval |
| Change the report | Back up `SurvBIDashboard.Report`. Either edit in Desktop and save, or edit `_staging\build_report.py`, **close Desktop without saving**, run `.venv\Scripts\python.exe _staging\build_report.py`, then `powerbi-report-author validate SurvBIDashboard.Report`, and reopen the `.pbip`. | As needed |
| Rebuild the documents | `.venv\Scripts\python.exe _doc\build\build_plan_doc.py`; `build_master_doc.py`; `build_decision_report.py` (needs fresh screenshots in `_doc\images\report` and `report_hi`); then `powershell -File _doc\build\word_finalise.ps1 -Docx <file>` to update the table of contents and export the PDF. | After model or report changes |

## Health check (5 minutes)

1. `_DaxValidation\results\summary.md`: 131 of 131 measures pass.
2. Executive Summary in Desktop: active subscribers 2,390,793; one-year survival 69.5%; revenue at risk $183,090,492 (for the current data).
3. Survival Curves page: all four custom visuals finish loading (allow up to a minute).
4. Method and Data Quality page: 182 excluded subscribers, left-truncated share 39.6%.

## Lessons learned and gotchas

- **Close Desktop without saving before regenerating the report.** Desktop marks the project as changed every time it opens; saving would write the old pages back over the generated ones.
- **Save after live edits.** Always confirm the TMDL on disk after changing the model in Desktop.
- **Native-query prompts block refreshes.** SQL tables refresh only after someone clicks Run on the prompt; the Python-sourced tables do not need it (decision D12).
- **Left truncation is not optional.** Any new survival measure must use delayed entry (risk set: entry <= t <= exit). The naive version overstates one-year survival by about 10 points.
- **Survivor-fee measures are defined at a single tenure day.** Use a daily tenure axis or a single-day filter; ranges return blank by design.
- **DAX: measure references inside CALCULATE filter arguments fail.** Capture them in variables first.
- **DAX: tier and priority filters inside CALCULATE must use KEEPFILTERS**, or they replace the user's slicer (defect D-04).
- **Sort keys belong in Power Query**, not in DAX calculated columns.
- **SQL decimals truncate at 12 places.** Compute hazards in floating point (decision D13).
- **Never present a forecast as a single number.** The back-test under-predicted 2006 stops by about 10%; plan on the central-to-pessimistic range.
- **The custom survival visual has no weight input.** It reads the 2% sample; if a weight role is added, point it at Survival Visual Feed.
- **Ask for approval before changing model logic, and back up first.**

## Known limitations

- Observation window: stops from 1 Jan 2004 to 28 Dec 2006 only.
- The risk score ranks groups well (AUC 0.63) but should not drive decisions on single customers.
- In-life events (technique T33) are not in the data.
- The Survival Curves page loads more slowly than other pages (four custom visuals x 101,355 rows).
