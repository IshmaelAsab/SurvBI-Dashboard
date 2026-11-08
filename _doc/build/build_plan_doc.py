"""Builds the living Solution Plan document (.docx).

Run from the project root with the project venv:
    .venv\\Scripts\\python.exe _doc\\build\\build_plan_doc.py
Update VERSION, CHANGE_LOG and PHASE_STATUS at each phase, then regenerate.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
from docstyle import *  # noqa: E402,F401,F403

VERSION = "1.0"
DATE = "08 November 2026"
STATUS = "All phases complete"
NOTEBOOKS = Path(__file__).resolve().parents[2] / "_PythonNotebook"
VALIDATION = Path(__file__).resolve().parents[2] / "_DaxValidation"
OUT = Path(__file__).resolve().parents[1] / f"SurvivalSolution_Plan_v{VERSION}.docx"
CATALOG = Path(__file__).resolve().parents[2] / "_staging" / "measure_catalog_phase1.csv"

CHANGE_LOG = [
    ["0.1", DATE, "Step 1 asset review and Step 2 plan: scope, pillars, techniques catalogue, report design, technical specification, roadmap.", "Approved"],
    ["0.2", DATE, "Phase 1 delivered: model rebuilt on Subscribers, out-of-scope tables removed, survival tables (Input, Curve, Visual Feed), 108 measures tested. Open questions Q2 to Q7 accepted as proposed. Data-quality findings corrected; scale strategy and Appendix B measure catalogue added.", "Superseded"],
    ["0.3", DATE, "Phase 2 delivered: every measure validated in Python from data\\raw (108/108 measures, 28,504/28,504 checks at 1e-9). Three defects found and fixed (one DAX, one SQL precision, one Python engine). Section 6.10 validation results added.", "Superseded"],
    ["0.4", DATE, "Phase 3 delivered: 13 executed analytics notebooks, hypotheses H1-H10 tested (7 Supported, 3 Partly Supported), Power BI outputs exported. Section 6.11 results and Section 5.1 findings updated.", "Superseded"],
    ["0.5", DATE, "Phase 4 delivered: survival tables load from validated Python Parquet (D12); Subscriber Analytics (1:1), visual sample and five supporting tables added; 23 measures in folder 10; all 131 measures re-validated. Q1 answered. Section 6.12 added.", "Superseded"],
    ["0.6", DATE, "Phase 5 delivered: leadership report rebuilt (13 pages, drill-through, glossary; 188 visuals) with a red-band theme; custom survival visual on three pages; Python figures for Python-only techniques; old IBM-churn pages removed. Section 6.13 added.", "Superseded"],
    ["0.7", DATE, "Phase 6 delivered: master solution documentation (SurvivalSolution_Master_Documentation .docx and .pdf) with TMDL-generated measure and column dictionaries, report walkthrough with screenshots, Python findings, recommendations playbook, operations guide and living solution log.", "Superseded"],
    ["1.0", DATE, "Phase 7 delivered: hand-over runbook (HANDOVER.md) and the decision-science report for senior management (SurvivalSolution_Decision_Science_Report .docx and .pdf) with every report visual shown large. Solution handed over.", "Final"],
]

PHASE_STATUS = [
    ["Step 1", "Connect, review assets and references, profile data", "Complete", "Findings in Sections 2 and 5"],
    ["Step 2", "Implementation plan (this document)", "Approved", "Signed off 08 Nov 2026"],
    ["Phase 1", "Model foundations: semantic model and DAX measures", "Complete", "108 measures; see 6.1, 6.3, Appendix B"],
    ["Phase 2", "DAX validation in Python (_DaxValidation)", "Complete", "100% pass; see 6.10"],
    ["Phase 3", "Python analytics notebooks (_PythonNotebook)", "Complete", "13 notebooks; see 6.11"],
    ["Phase 4", "Integrate Python outputs into Power BI", "Complete", "131 measures validated; see 6.12"],
    ["Phase 5", "Leadership report build", "Complete", "15 pages; see 6.13"],
    ["Phase 6", "End-to-end documentation (.docx / .pdf)", "Complete", "SurvivalSolution_Master_Documentation"],
    ["Phase 7", "Hand-over, maintenance and decision-science walkthrough", "Complete", "HANDOVER.md; decision-science report"],
]


def main():
    doc = new_document()
    header_footer(doc, "Subscriber Survival Intelligence  |  Solution Plan", f"v{VERSION}  {STATUS}")

    # ------------------------------------------------------------------ cover
    cover_band(
        doc,
        "Subscriber Survival Intelligence",
        "Solution Plan and Living Review: Power BI and Python",
        [
            ["Document", "Implementation plan and living review (Sections 1 to 6)"],
            ["Version", f"{VERSION} ({STATUS})"],
            ["Date", DATE],
            ["Scope", "Subscriber survival, hazard, stop reasons, value and retention decisions"],
            ["Primary data", "Subscribers (5,068,035 subscriber records) and Calendar"],
            ["Deliverables", "Semantic model and DAX layer, DAX validation notebook, Python analytics notebooks, executive report, documentation"],
            ["Decision required", "Approve scope, catalogue and roadmap; resolve open questions in Section 5.4"],
        ],
    )
    callout(doc, "How to read this document", [
        "This is a living document. It is regenerated at the end of every phase; the change log and phase tracker below record what changed.",
        "Figures marked **preliminary** come from first-pass profiling queries and are re-tested in Phase 2 (DAX validation) and Phase 3 (Python analysis) before they are reported as findings.",
    ])
    page_break(doc)

    h(doc, "Document control", 1)
    h(doc, "Change log", 2)
    table(doc, ["Version", "Date", "Change", "Status"], CHANGE_LOG, [1.6, 2.8, 10.2, 2.4])
    h(doc, "Phase tracker", 2)
    table(doc, ["Phase", "Scope", "Status", "Notes"], PHASE_STATUS, [1.8, 8.0, 2.4, 4.8], bold_first_col=True)
    h(doc, "Contents", 2)
    toc(doc)
    page_break(doc)

    section1(doc)
    section2(doc)
    section3(doc)
    section4(doc)
    section5(doc)
    section6(doc)
    appendix(doc)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print(f"Saved {OUT}")


# ====================================================================== 1
def section1(doc):
    h(doc, "1. Solution Overview", 1)
    h(doc, "1.1 Introduction", 2)
    para(doc, "The business holds a complete history of 5.07 million subscribers across three markets (Gotham, Metropolis, Smallville), four acquisition channels (Dealer, Store, Chain, Mail) and three rate plans (Bottom, Middle, Top). Every record carries a start date, a stop date and stop reason when the customer has left, a monthly fee and a tenure in days. Stops are observed from 1 January 2004 to the data cut-off of 28 December 2006.")
    para(doc, "This solution turns that history into **survival intelligence**: how long customers last, when the risk of leaving peaks, why customers leave, which segments acquire durable customers, what the active base is worth, and which retention actions are worth testing. It is delivered as a governed Power BI semantic model and executive report, backed by reproducible Python notebooks that apply the survival methods and prove every DAX number.")

    h(doc, "1.2 Business problem", 2)
    bullets(doc, [
        "**The base is contracting.** Preliminary profiling shows 2006 starts fell to 656K (1.29M in 2005) while stops rose to 1.01M (875K in 2005). Management needs to know whether this is weaker acquisition, worse retention, or both.",
        "**Retention is measured with biased numbers.** Stops before 2004 were not recorded, yet 2.0M subscribers started before 2004. Simple churn rates and averages over all records therefore understate risk. The preliminary day-100 hazard is 0.055% when computed naively and 0.088% once the bias is corrected.",
        "**No shared view of when and why customers leave.** Voluntary (1.87M), involuntary (0.79M) and migration (16K) stops follow different timelines and need different responses (service and offers versus credit and collections).",
        "**Value is not linked to survival.** The active base carries a monthly fee run-rate of about $93.7M. There is no measure of expected remaining tenure, expected revenue or revenue at risk by segment.",
        "**The current Power BI file is a prototype.** It has no measures, includes unrelated retail and census tables, and its survival pages are built on a sample telecom dataset that is now out of scope.",
    ])

    h(doc, "1.3 Goals", 2)
    table(doc, ["#", "Goal"], [
        ["G1", "Give leadership one trusted, bias-corrected view of subscriber survival and hazard."],
        ["G2", "Explain what drives survival: market, channel, rate plan, monthly fee, start cohort and calendar period."],
        ["G3", "Separate voluntary, involuntary and migration stops so each owner can act on their own risk."],
        ["G4", "Translate survival into value: expected tenure, expected revenue, revenue at risk and a forecast with ranges."],
        ["G5", "Support prescriptive decisions: who to target, when, and how to design retention tests that prove impact."],
    ], [1.2, 15.8])

    h(doc, "1.4 Objectives", 2)
    bullets(doc, [
        "Build a governed DAX measure layer (about 80 measures, each with a description and format string) in numbered display folders.",
        "Reproduce every DAX measure in Python from the offline extract and reconcile to a tolerance of 1e-9 (100% pass).",
        "Deliver 13 numbered analysis notebooks covering the techniques catalogue, each ending in hypothesis verdicts (Supported, Partly Supported or Rejected).",
        "Publish model outputs (survival tables, hazard ratios, risk scores, forecasts) back into the model and a 13-page executive report.",
        "Deliver end-to-end documentation and a decision-science walkthrough for senior management.",
    ])

    h(doc, "1.5 Hypotheses", 2)
    para(doc, "Each hypothesis is tested in the notebook shown and reported with a verdict and its data caveats.")
    table(doc, ["ID", "Hypothesis", "Test or technique", "Notebook"], [
        ["H1", "Survival differs materially between markets.", "KM by market, log-rank, hazard-ratio curves", "05"],
        ["H2", "Acquisition channel affects survival even after allowing for market.", "Stratified log-rank, Mantel-Haenszel, Cox", "05, 07"],
        ["H3", "Stop risk spikes around contract anniversaries (about day 365 and day 730).", "Daily hazard profile, anniversary spike finder", "04"],
        ["H4", "Customers who stop pay higher monthly fees than customers still active at the same tenure.", "Fee gap by tenure with confidence bands", "07"],
        ["H5", "Ignoring left truncation understates hazard and overstates survival.", "Naive vs corrected hazard and survival curves", "02"],
        ["H6", "Customers who started in 2005 and 2006 survive less well than earlier cohorts.", "Cohort KM, survival milestones by start year", "09"],
        ["H7", "Involuntary stops happen earlier in tenure than voluntary stops.", "Cause-specific hazards, cumulative incidence", "06"],
        ["H8", "The hazard at a fixed tenure rose between 2004 and 2006.", "Calendar-window hazards, 365-day hazard time series", "09"],
        ["H9", "After the first year, segments become more alike (conditional survival converges).", "Conditional survival given 365 days", "10"],
        ["H10", "A small share of segments generates most expected year-two revenue.", "Revenue Pareto, monetisation frontier", "10"],
    ], [1.0, 7.4, 6.4, 2.2])


# ====================================================================== 2
def section2(doc):
    page_break(doc)
    h(doc, "2. Review", 1)
    h(doc, "2.1 Context and practical relevance", 2)
    para(doc, "Survival analysis measures time until an event. For a subscription business the event is a stop, and the method answers questions that simple churn rates cannot, because it uses every customer correctly:")
    bullets(doc, [
        "**Right censoring.** 2.39M subscribers are still active. They have not stopped yet, so their tenure is a lower bound. Survival methods keep them in the risk set up to the cut-off instead of dropping them or treating them as survivors forever.",
        "**Left truncation.** A subscriber who started in 1999 only appears in the data because they survived until 2004. Including them from day 0 inflates survival. The correction counts each customer as at risk only from the tenure at which they entered observation.",
        "**Hazard, not just averages.** The hazard (the chance of stopping at tenure t, given survival to t) shows when risk peaks, for example at contract expiry, which averages hide.",
        "**Competing risks.** Voluntary, involuntary and migration stops remove a customer from the same base. Cumulative incidence splits total loss by reason without double counting.",
        "**From survival to value.** The area under the survival curve is expected tenure; multiplied by fee it gives expected revenue, the basis for customer value and revenue-at-risk.",
    ])
    para(doc, "The methods follow the established literature: Kaplan-Meier (1958) product-limit estimation with Greenwood variance, the Nelson-Aalen cumulative hazard, the log-rank and Mantel-Haenszel tests, Cox (1972) proportional hazards, cumulative incidence for competing risks (Kalbfleisch and Prentice; Fine and Gray, 1999), parametric survival models, and group-sequential test design (Lan and DeMets, 1983; Jennison and Turnbull, 2000).")

    h(doc, "2.2 Existing Power BI solution: audit", 2)
    para(doc, "Audited live through a connection to the open Power BI Desktop model (compatibility level 1606).")
    table(doc, ["Table", "Rows", "Source", "Decision"], [
        ["Subscribers", "5,068,035", "SQL Server SQLBook", "**Keep: main fact table**"],
        ["Calendar", "36,890 (1950 to 2050)", "SQL Server SQLBook", "**Keep: date dimension** (trim to 1988 to 2008)"],
        ["telecom_churn_model", "7,043", "CSV (sample dataset that came with the custom visual)", "Remove (out of scope)"],
        ["Orders, OrderLines, Products, Campaigns, Customers", "193K, 286K, 4K, 239, 190K", "SQL Server SQLBook (retail)", "Remove (out of scope)"],
        ["ZipCensus (667 columns), ZipCounty", "33K, 42K", "SQL Server SQLBook (census)", "Remove (out of scope)"],
        ["7 hidden LocalDateTable tables", "n/a", "Auto date/time", "Remove: turn off auto date/time"],
    ], [5.0, 3.4, 4.6, 4.0])
    callout(doc, "Audit findings", [
        "**No measures exist.** The only calculated column is telecom_churn_model[entry_months] = MAX(0, tenure - 3), an experiment with left truncation.",
        "**A false relationship.** telecom_churn_model[customer_id] is joined one-to-one, filtering both ways, to Customers[CustomerId]. The IDs only match because both run from 1 to 7,043; they are unrelated customers. It is removed with the table.",
        "**No date dimension relationships.** Calendar is not related to anything; dates use auto date/time tables.",
        "**Report.** Three pages (Page 1, Survival Overview, Left Truncation), each using only the custom survival visual on the sample telecom data, with the default theme. They are replaced in Phase 5.",
    ])
    h(doc, "Custom survival visual (asset to reuse)", 3)
    para(doc, "The custom visual (Telecom Survival Analysis, v1.1) computes Kaplan-Meier survival, cumulative churn 1 - S(t), Nelson-Aalen cumulative hazard, Greenwood log-log confidence bands, censor marks, a numbers-at-risk table, median survival with a confidence interval, and an unadjusted log-rank test across up to N cohorts. Inputs: ID, tenure, event flag, optional entry time (left truncation) and an optional compare-by field. It reads data in windows of 30,000 rows, which matters for a 5M-row fact table (see Section 3.5).")

    h(doc, "2.3 Data profile: Subscribers", 2)
    table(doc, ["Column", "Type", "Profile", "Role"], [
        ["SubscriberId", "Integer", "5,068,035 distinct (unique key)", "Key"],
        ["RatePlan", "Text", "Bottom 4.13M, Middle 0.61M, Top 0.33M", "Segment"],
        ["MonthlyFee", "Decimal", "Mean $39.29, median $35; Bottom $0 to $40, Middle $40 to $60, Top $70 to $360", "Price and value"],
        ["Market", "Text", "Gotham 2.55M, Metropolis 1.58M, Smallville 0.93M", "Segment"],
        ["Channel", "Text", "Dealer 2.77M, Store 0.82M, Mail 0.77M, Chain 0.71M", "Segment"],
        ["StartDate", "Date", "1958-01-02 to 2006-12-28 (2.0M before 2004)", "Time origin and cohort"],
        ["StopDate", "Date", "2004-01-01 to 2006-12-28; blank when active", "Event date"],
        ["StopType", "Text", "V 1,871,111; I 790,457; M 15,508; blank 2,390,959", "Event type (competing risks)"],
        ["Tenure", "Integer (days)", "0 to 53,002; 6,130 distinct values", "Survival time"],
        ["IsActive", "Integer", "1 = active (censored), 0 = stopped", "Event flag (inverse)"],
    ], [3.0, 2.4, 8.3, 3.3])

    h(doc, "Segment overview (market and channel)", 3)
    seg = [
        ("Gotham", "Chain", 173305, 47625, 38.21, 821), ("Gotham", "Dealer", 1876003, 713128, 39.38, 755),
        ("Gotham", "Mail", 354376, 160857, 38.06, 651), ("Gotham", "Store", 145310, 84057, 39.62, 625),
        ("Metropolis", "Chain", 385965, 163776, 38.79, 782), ("Metropolis", "Dealer", 472315, 209408, 40.60, 809),
        ("Metropolis", "Mail", 267396, 129770, 39.98, 577), ("Metropolis", "Store", 458507, 271354, 41.89, 877),
        ("Smallville", "Chain", 152028, 103256, 37.01, 1257), ("Smallville", "Dealer", 417062, 249486, 37.86, 977),
        ("Smallville", "Mail", 149501, 96468, 38.15, 825), ("Smallville", "Store", 216267, 161774, 38.06, 771),
    ]
    rows = [[m, c, f"{n:,}", f"{a:,}", f"{a / n:.1%}", f"${fee:.2f}", f"{t:,}"] for m, c, n, a, fee, t in seg]
    table(doc, ["Market", "Channel", "Subscribers", "Active", "Active %", "Avg fee", "Avg tenure (days)"], rows,
          [2.6, 2.0, 2.6, 2.4, 2.0, 2.2, 3.2])
    para(doc, "Active share and average tenure are descriptive only; both are distorted by censoring and left truncation and are replaced by survival measures in the solution.", italic=True, size=8.5, color=DARK)

    h(doc, "Starts and stops by calendar year", 3)
    yrs = [(2001, 250471, 0, 0, 0), (2002, 482291, 0, 0, 0), (2003, 865219, 0, 0, 0),
           (2004, 1112707, 793138, 529085, 259507), (2005, 1292819, 874845, 608067, 260932),
           (2006, 656194, 1009093, 733959, 270018)]
    table(doc, ["Year", "Starts", "Stops", "Voluntary", "Involuntary"],
          [[y, f"{s:,}", f"{st:,}" if st else "not recorded", f"{v:,}" if v else "-", f"{i:,}" if i else "-"] for y, s, st, v, i in yrs],
          [2.4, 3.6, 3.6, 3.6, 3.8])

    h(doc, "Data quality findings and proposed treatment", 3)
    table(doc, ["Finding", "Rows", "Proposed treatment"], [
        ["Left truncation: no stops recorded before 2004-01-01", "2,006,134 started before 2004", "Entry tenure = days from start to 2004-01-01; at risk only from that tenure"],
        ["Missing start date (tenure placeholder 53,002)", "181 (15 stopped)", "**Excluded** and logged in the DQ Exclusions table"],
        ["Stop date before start date (tenure -11)", "1", "**Excluded** and logged"],
        ["Very long tenure (start 1958-01-02)", "1", "Kept; observed from tenure 16,800 only"],
        ["Zero tenure (stopped or censored on day 0)", "2,527", "Kept; event at t = 0 handled by the life table"],
        ["Calendar spans 1950 to 2050", "36,890", "Filtered to 1958 to 2008 (Date table)"],
        ["Unused calendar columns (weekday counts, holiday flags)", "n/a", "Removed; holiday name and type kept"],
    ], [6.2, 3.6, 7.2])
    para(doc, "v0.2 correction: the Step 1 profile reported 15 tenure mismatches and 38 tenures over 20 years. SQL profiling in Phase 1 showed both were caused by the 181 subscribers with no start date. After the 182 exclusions every remaining tenure equals StopDate (or the censor date) minus StartDate.", italic=True, size=8.5, color=DARK)

    h(doc, "2.4 Reference review", 2)
    para(doc, "Both reference sets are used as method guides only. Reference set 1 is written against this exact Subscribers table; reference set 2 demonstrates methods on a small telecom dataset and is adapted to Subscribers.")
    h(doc, "Reference set 1: applied business questions (34 code patterns)", 3)
    table(doc, ["Theme", "Code patterns", "Adoption"], [
        ["Active vs stopped, stop-type mix, observation window", "How long 1 to 2", "Adopt (Notebooks 01 to 02, Base pages)"],
        ["Tenure table, hazard and survival for all tenures, ROWS window logic", "How long 3 to 4", "Adopt (life table, DAX survival measures)"],
        ["Retention vs survival, market curves, indicator variables", "How long 5 to 8", "Adopt (Notebook 05, Market and Channel page)"],
        ["Conditional survival after contract expiry, 365-day hazard over time", "How long 9 to 10", "Adopt (Notebooks 04, 09, 10)"],
        ["Cohort survival, historical censor dates", "How long 11 to 12", "Adopt (Notebook 09; back-test validation)"],
        ["Hazard standard errors and confidence ribbons", "How long 13", "Adopt (statistics folder)"],
        ["Revenue by segment, year-two revenue, existing-base value", "How long 14 to 18", "Adopt (Notebook 10, Value page)"],
        ["Extending survival beyond the observed tenure; stop forecasts", "How long 19", "Adopt (Notebooks 08, 11)"],
        ["Fee gap between stoppers and actives; significance", "Factors 1 to 2", "Adopt (Notebook 07, Rate Plan and Fee page)"],
        ["Hazard ratios by market and channel", "Factors 3", "Adopt (Notebook 05)"],
        ["Left truncation detection and unbiased hazards", "Factors 4 to 8", "Adopt (Notebook 02; core of all measures)"],
        ["Calendar-window hazards (2004, 2005, 2006)", "Factors 9 to 10", "Adopt (Notebook 09)"],
        ["Competing risks: stops by reason, what happens next", "Factors 11 to 13", "Adopt (Notebook 06, Stop Reasons page)"],
        ["Before and after an in-life event", "Factors 14 to 15", "Defer: no in-life event in Subscribers (open question Q5)"],
    ], [7.2, 3.0, 6.8])
    h(doc, "Reference set 2: statistical methods (22 studies)", 3)
    table(doc, ["Method study", "Adoption for this solution"], [
        ["Kaplan-Meier curves and log-rank test; Life-table analysis; Survival plots", "Adopt: KM with delayed entry, Greenwood CIs, RMST, plotting standards"],
        ["Mantel-Haenszel test", "Adopt: channel effect stratified by market"],
        ["Cox regression", "Adopt: hazard ratios with left truncation, Schoenfeld checks, risk scores"],
        ["Cumulative incidence", "Adopt: voluntary / involuntary / migration CIFs"],
        ["Distribution fitting; Weibull fitting; Parametric Weibull regression", "Adapt: tail extrapolation for forecasts and percentile tenure by segment"],
        ["Survival calculators (time conversions)", "Adapt: hazard, median and survival-at-t conversions for the planner page"],
        ["Tolerance intervals", "Adapt: tenure guarantee statements (Could)"],
        ["Probit analysis", "Adapt: fee level vs one-year stop probability (Could)"],
        ["Group-sequential analysis (one and two hazard rates)", "Adapt: retention-test design with interim looks (Prescriptive)"],
        ["Non-inferiority, superiority-by-a-margin and equivalence (Cox and group-sequential)", "Adapt: design for cheaper or alternative retention offers (Could)"],
        ["Cluster randomisation: cluster rates dataset", "Adapt: market-by-channel cluster test design (Could)"],
    ], [7.6, 9.4])

    h(doc, "2.5 Decisions log", 2)
    table(doc, ["#", "Decision", "Implication"], [
        ["D1", "SQLBook Subscribers is the main dataset; telecom_churn_model is redundant.", "Remove telecom and retail/census tables in Phase 1 (after backup)."],
        ["D2", "No row-level sampling of 5M subscribers.", "Use exact aggregated survival tables (Section 3.5)."],
        ["D3", "Offline data lives in data\\ (data\\raw\\*.tsv with manifest).", "All notebooks read data\\raw; outputs go to _PythonNotebook\\outputs."],
        ["D4", "_PythonNotebook\\ and _DaxValidation\\ created in the project.", "Created with outputs, images, parquet, src, reference and results subfolders."],
        ["D5", "Python 3.12 virtual environment.", ".venv at project root; requirements in _PythonNotebook\\requirements.txt."],
        ["D6", "Output paths belong to this project, not to an example project.", "Phase 4 export: _PythonNotebook\\outputs\\ (Section 6.6)."],
        ["D7", "Plan approved; Q2 to Q7 accepted as proposed (Phase 1).", "Exclusions, 10% discount rate, 2007 horizon, defer T33, keep SQL Server, 13-page report."],
        ["D8", "Transformation rules live in SQL files (_staging\\sql) used as native queries.", "One source of truth for Power BI; Phase 2 replicates the same rules in Python from data\\raw."],
        ["D9", "Survival curves come from a precomputed life table by Compare By group.", "Exact and fast (daily curves under 0.5 s); arbitrary slicer combinations use the Survival Input measures."],
        ["D10", "Running totals (cumulative hazard, Greenwood, cumulative incidence) computed in SQL.", "Reference 1's ROWS-window pattern; DAX check measure retained for audit."],
        ["D11", "Pre-2004 cohort curves start at their first observed tenure.", "Before 2000 from day 1,462 and 2000-2001 from day 731; earlier points are blank, not 100%."],
        ["D12", "Survival tables load from the validated Python outputs (approved before Phase 4).", "Parquet files in _PythonNotebook\\outputs\\model via the DataFolder parameter; refresh in seconds, no native-query prompts. SQL files kept as the documented reference."],
        ["D15", "Custom survival visual fed by a stratified 2% subscriber sample (Phase 4).", "The visual has no weight input (Q1); 101,355 subscribers, one row each, linked to all dimensions; survival within 0.1 pts of exact. Reported numbers come from exact measures."],
        ["D13", "Survival Curve hazard computed in floating point (Phase 2, approved).", "Removes SQL decimal truncation at 12 decimals; all measures now match Python at 1e-12."],
        ["D14", "Reference values extracted with DAX Studio's CLI (dscmd) by script.", "Repeatable re-validation after any measure change (Phase 7 maintenance)."],
    ], [1.0, 7.6, 8.4])


# ====================================================================== 3
def section3(doc):
    page_break(doc)
    h(doc, "3. Methodology", 1)
    h(doc, "3.1 Survival data set-up", 2)
    table(doc, ["Element", "Definition"], [
        ["Time origin", "StartDate (tenure 0)."],
        ["Time scale", "Days for all analysis; months (30.4 days) only for visual summaries."],
        ["Event", "Any stop (IsActive = 0). Cause-specific events: V voluntary, I involuntary, M migration."],
        ["Right censoring", "Active subscribers are censored at 2006-12-28 (the data cut-off) at their observed Tenure."],
        ["Left truncation", "Entry tenure e = max(0, 2004-01-01 minus StartDate). A subscriber is at risk at tenure t only if e <= t <= Tenure."],
        ["Observation window", "Stops from 2004-01-01 to 2006-12-28. Calendar windows 2004, 2005 and 2006 used for trend tests."],
        ["Exclusions", "182 subscribers: 181 with no start date and 1 with a stop before its start, logged in the DQ Exclusions table."],
        ["Hazard (discrete)", "h(t) = stops at tenure t / subscribers at risk at tenure t, using the entry-leave-stop counts."],
        ["Survival", "S(t) = product over u <= t of (1 - h(u)); median = first t with S(t) <= 0.5."],
    ], [3.6, 13.4], bold_first_col=True)

    h(doc, "3.2 Analysis pillars", 2)
    para(doc, "The pillars adapt the suggested retail pillars to a subscription business: Stores become markets and channels, Price becomes rate plan and monthly fee, Basket is not applicable.")
    table(doc, ["Pillar", "Key questions", "Main outputs"], [
        ["P1 Base Performance", "How big is the base, how many start and stop, is it growing?", "Active base, starts, stops, net adds, stop mix"],
        ["P2 Acquisition and Growth", "Are newer cohorts better or worse? Which channels bring durable customers?", "Cohort curves, starts trend, follow-up coverage"],
        ["P3 Survival and Hazard", "How long do customers last? When is risk highest?", "Survival curve, hazard profile, milestones, anniversary spikes"],
        ["P4 Stop Reasons", "Why do customers leave, and when for each reason?", "Cause-specific hazards, cumulative incidence"],
        ["P5 Markets and Channels", "Where and through which channel are customers kept longest?", "Segment curves, log-rank, hazard ratios"],
        ["P6 Price and Rate Plan", "Does fee level or plan change the risk of stopping?", "Fee gap, plan survival, fee-band hazard ratios"],
        ["P7 Customer Value", "What are customers worth and how much revenue is at risk?", "Expected tenure, year-two revenue, value at risk"],
        ["P8 Forecasting", "How many stops and how much revenue next year?", "Stop and base forecast with low/central/high range"],
        ["P9 Statistics and Quality", "Can we trust the numbers?", "CIs, tests, DQ register, DAX validation scorecard"],
        ["P10 Prescriptive", "Whom do we target, and how do we prove an action works?", "Risk tiers, retention-test planner"],
    ], [3.6, 7.6, 5.8], bold_first_col=True)

    h(doc, "3.3 Analytics techniques catalogue", 2)
    para(doc, "Priority: **Must** (core, Phase 3 first wave), **Should** (second wave), **Could** (if time allows). Tool: PBI = DAX measures and native or custom visuals; Py = Python notebook; Both = computed in Python and reproduced or surfaced in Power BI. Source: R1 = Reference set 1 (How long / Factors), R2 = Reference set 2.")
    cat = [
        ["T01", "Stop-type composition and censoring mix", "Size active vs stopped by reason", "StopType, IsActive", "PBI", "Must", "P1", "R1 How long 1"],
        ["T02", "Observation-window and left-truncation audit", "Prove the stop window and flag truncated records", "StartDate, StopDate", "Both", "Must", "P9", "R1 How long 2; Factors 4 to 6"],
        ["T03", "Starts vs stops flow, net adds, stop/start ratio", "Show base dynamics by month", "Dates, Calendar", "PBI", "Must", "P1", "R1 Factors 4"],
        ["T04", "Life-table hazard with truncation correction", "Unbiased hazard at every tenure", "Tenure, StartDate, IsActive", "Both", "Must", "P3", "R1 Factors 7 to 8; R2 Life table"],
        ["T05", "Kaplan-Meier with delayed entry and Greenwood CI", "Survival curve with uncertainty", "As T04", "Both", "Must", "P3", "R1 How long 3; R2 KM"],
        ["T06", "Nelson-Aalen cumulative hazard", "Cumulative risk view", "As T04", "Both", "Should", "P3", "R2 KM"],
        ["T07", "Survival milestones and constant-hazard equivalent", "Median, 90-day, 1-year, 2-year survival, half-life", "Survival table", "Both", "Must", "P3", "R1 How long 3, 15"],
        ["T08", "Restricted mean survival (RMST)", "Expected customer-days in first 365 / 730 days", "Survival table", "Both", "Must", "P7", "R1 How long 7; R2 KM"],
        ["T09", "Hazard confidence bands and signal-to-noise", "Separate real differences from noise", "Hazard table", "Both", "Should", "P9", "R1 How long 13"],
        ["T10", "Anniversary hazard profile and spike finder", "Locate contract-expiry risk", "Daily hazard", "Both", "Must", "P3", "R1 How long 9 to 10"],
        ["T11", "Segment KM curves and log-rank tests", "Compare markets, channels, plans", "Segments", "Both", "Must", "P5", "R1 How long 6 to 8; R2 KM"],
        ["T12", "Stratified log-rank / Mantel-Haenszel", "Channel effect within market", "Segments", "Py", "Should", "P5", "R2 Mantel-Haenszel"],
        ["T13", "Hazard-ratio-by-tenure curves and stability heatmap", "See where segment risk differs", "Segment hazards", "Both", "Should", "P5", "R1 Factors 3"],
        ["T14", "Fee gap by tenure with CIs and breakpoints", "Fee of stoppers vs actives", "MonthlyFee, Tenure", "Both", "Must", "P6", "R1 Factors 1 to 2"],
        ["T15", "Cox regression with left truncation", "Adjusted hazard ratios and diagnostics", "All segments, fee band, cohort", "Py", "Must", "P5", "R2 Cox"],
        ["T16", "Probit/logit fee dose-response", "Fee level vs one-year stop probability", "MonthlyFee", "Py", "Could", "P6", "R2 Probit"],
        ["T17", "Competing risks: cause-specific hazards and CIF", "Loss by reason over tenure", "StopType", "Both", "Must", "P4", "R1 Factors 11 to 13; R2 CIF"],
        ["T18", "Cohort survival by start year and follow-up", "Is retention improving?", "StartDate", "Both", "Must", "P2", "R1 How long 11"],
        ["T19", "Calendar-window hazards and 365-day hazard series", "Has risk changed over time?", "StopDate windows", "Both", "Must", "P3", "R1 Factors 9 to 10; How long 10"],
        ["T20", "Historical censor back-test", "Validate forecasts on 2005 and 2006", "All", "Py", "Should", "P9", "R1 How long 12"],
        ["T21", "Conditional survival and expected remaining tenure", "Outlook for customers already at tenure d", "Survival table", "Both", "Must", "P7", "R1 How long 9, 16"],
        ["T22", "Expected revenue and customer value", "Survival x fee, discounted, by segment", "MonthlyFee, survival", "Both", "Must", "P7", "R1 How long 14 to 18"],
        ["T23", "Revenue Pareto and monetisation frontier", "Where value is concentrated", "T22 outputs", "Both", "Should", "P7", "R1 How long 14, 17, 18"],
        ["T24", "Parametric fitting and tail extrapolation", "Survival beyond observed tenure", "Hazard table", "Py", "Should", "P8", "R2 Distribution fitting; R1 How long 19"],
        ["T25", "Weibull / AFT regression", "Percentile tenure by segment", "Segments", "Py", "Could", "P8", "R2 Weibull regression"],
        ["T26", "Stop and base forecast with ranges", "Next 12 months stops, base and revenue", "Existing base + starts", "Both", "Must", "P8", "R1 How long 19"],
        ["T27", "Subscriber risk scores and value-at-risk tiers", "Who to target", "Cox model, fee", "Py to PBI", "Must", "P10", "R2 Cox"],
        ["T28", "Tolerance intervals for tenure", "Guarantee statements for planning", "Tenure", "Py", "Could", "P9", "R2 Tolerance intervals"],
        ["T29", "Retention-test design and group-sequential boundaries", "Sample size, duration, interim looks", "Baseline hazards", "Both", "Should", "P10", "R2 Group-sequential"],
        ["T30", "Non-inferiority / superiority-margin / equivalence designs", "Prove a cheaper offer is good enough", "Baseline hazards", "Py", "Could", "P10", "R2 NI, SM, EQ studies"],
        ["T31", "Cluster-randomised design by market and channel", "Tests where individuals cannot be randomised", "Segment rates", "Py", "Could", "P10", "R2 Cluster randomisation"],
        ["T32", "Survival unit converters", "Hazard, median, survival-at-t conversions", "Parameters", "PBI", "Should", "P10", "R2 Survival calculators"],
        ["T33", "Before and after in-life event hazards", "Effect of an in-life change", "Needs event data", "n/a", "Deferred", "P5", "R1 Factors 14 to 15"],
    ]
    table(doc, ["ID", "Technique", "Purpose", "Data needed", "Tool", "Priority", "Pillar", "Source"], cat,
          [0.9, 3.3, 3.1, 2.4, 1.2, 1.6, 1.0, 3.5], font_size=7.5)

    h(doc, "3.4 Statistical rigour and validation", 2)
    bullets(doc, [
        "**Exact reproduction.** Every DAX measure is reproduced in Python from data\\raw and reconciled at 1e-9 (Phase 2).",
        "**Uncertainty shown.** Hazards and survival carry 95% confidence intervals (binomial and Greenwood log-log); tail points with fewer than a minimum number at risk are faded.",
        "**Assumptions checked.** Proportional hazards via Schoenfeld residuals and log-minus-log plots; time-varying effects are modelled where the assumption fails.",
        "**Back-testing.** Forecasts are calibrated on data censored at an earlier date (2005-12-31) and scored on 2006 actuals; forecasts are always shown as a range.",
        "**Multiple testing.** With 5M records almost every difference is statistically significant, so results report effect sizes (hazard ratios, survival gaps in percentage points) alongside p-values.",
        "**Verdicts.** Each hypothesis is labelled Supported, Partly Supported or Rejected, with its data caveats.",
    ])

    h(doc, "3.5 Scale strategy: exact results without sampling", 2)
    para(doc, "Survival only needs counts per tenure, not one row per customer. The solution uses three layers so every number is exact:")
    table(doc, ["Layer", "Grain", "Rows (built)", "Use"], [
        ["Subscribers (fact)", "One row per subscriber", "5,067,853", "Counts, flows, KPIs, fee and value measures"],
        ["Survival Input", "Window x market x channel x rate plan x fee band x start cohort x tenure day; entries, stops by reason, censored, fee sums and squares", "1,935,976", "At risk, hazard, exposure, stop rates and fee gap for ANY slicer combination"],
        ["Survival Curve", "Window x Compare By group (35) x tenure day; at risk, hazard, survival, Greenwood, cumulative hazard and incidence", "738,427", "Survival curves, confidence bands, milestones, value; daily charts under 0.5 s"],
        ["Survival Visual Feed", "Compare By group x entry month x tenure month x stop flag, with SubscriberCount", "86,930 (14,808 for market)", "Custom survival visual, one Compare By dimension per visual"],
    ], [3.4, 6.2, 3.0, 4.4], bold_first_col=True)
    para(doc, "Windows: All (2004-01-01 to 2006-12-28, default), 2004, 2005, 2006, and Naive (no truncation correction, for bias comparison). Risk-set convention: a subscriber is at risk at tenure t when entry tenure <= t <= exit tenure.")
    callout(doc, "Requirement on the custom visual", [
        "The visual today treats every row as one customer. To use the aggregated feed it needs a **Count (weight)** field, so each row counts as n customers in the risk set. The estimator stays exactly the same; only the row weights change.",
        "If the visual cannot be changed, survival curves are drawn with native line charts on the DAX survival measures (still exact), and the custom visual is kept for small drill-through selections. Random sampling is used only as a last resort.",
    ])


# ====================================================================== 4
def section4(doc):
    page_break(doc)
    h(doc, "4. Analysis and Insights: report design", 1)
    h(doc, "4.1 Page standards", 2)
    bullets(doc, [
        "Canvas 1920 x 1080. A red header band with page title and one-line question; global slicers (market, channel, rate plan, start cohort, stop window) under the header.",
        "KPI card row of 4 to 6 cards, then 4 to 8 core visuals per page. Each page answers one management question.",
        "Theme: red primary, dark grey text, light grey backgrounds. Data colours are colour-blind safe; red is reserved for risk and stops.",
        "Values formatted as $M / $K and K / M counts; no misleading matrix totals; single-axis charts; direct labels for up to 4 series.",
        "Every survival chart states the estimator, the truncation date and the censor date in a footnote.",
        "Drill-through page for a single segment; glossary page at the end.",
    ])

    h(doc, "4.2 Proposed pages", 2)
    pages = [
        ["1", "Executive Summary", "Is the base healthy, and where should leadership focus?", "Active base, fee run-rate, stops (12m), 1-year survival, median tenure, revenue at risk; base trend; narrative"],
        ["2", "Base Dynamics", "Are we losing customers faster than we win them?", "Starts vs stops by month, net adds, stop/start heatmap, stop-type mix"],
        ["3", "Survival Curves", "How long do customers last, by segment?", "Custom survival visual with compare-by selector, milestones table, numbers at risk"],
        ["4", "Hazard and Anniversary Risk", "When is the risk of stopping highest?", "Daily or weekly hazard with CI, anniversary spikes, tenure-band heatmap"],
        ["5", "Markets and Channels", "Where and through which channel do we keep customers longest?", "12-segment scorecard, segment curves, hazard-ratio curves, log-rank results"],
        ["6", "Price and Rate Plan", "Does what customers pay change how long they stay?", "Fee gap by tenure, plan and fee-band survival, fee hazard ratios"],
        ["7", "Stop Reasons", "Why do customers leave, and when?", "Cumulative incidence by reason, cause-specific hazards, dominant reason by tenure"],
        ["8", "Cohorts and Trends", "Is retention getting better or worse?", "Survival by start year, calendar-window hazards, 365-day hazard series"],
        ["9", "Customer Value", "What is the base worth and where is value concentrated?", "Expected remaining tenure, expected 12-month and year-two revenue, Pareto, frontier"],
        ["10", "Survival Drivers", "What drives survival once everything else is held equal?", "Cox hazard-ratio forest plot, PH diagnostics summary, hypothesis verdicts"],
        ["11", "Forecast and Risk", "How many customers and how much revenue will we lose next year?", "Stop forecast range, base forecast, high-risk subscribers, value at risk by segment"],
        ["12", "Retention Test Planner", "How big and how long must a retention test be?", "What-if target hazard ratio, required events and sample, duration, sequential boundaries"],
        ["13", "Method and Data Quality", "Can we trust these numbers?", "Truncation explainer, DQ register, DAX validation scorecard"],
        ["-", "Segment Detail (drill-through)", "Everything about one segment", "Curves, hazard, value, risk for the selected segment"],
        ["-", "Glossary", "What do the terms mean?", "Plain-language definitions"],
    ]
    table(doc, ["#", "Page", "Decision question", "Core visuals and KPIs"], pages, [0.8, 3.4, 5.4, 7.4], font_size=8)

    h(doc, "4.3 Walkthrough: how leadership uses the report", 2)
    bullets(doc, [
        "**Start at the Executive Summary**: base size, survival and revenue at risk, with a generated sentence stating the main movement.",
        "**Base Dynamics and Cohorts** explain whether contraction comes from fewer starts or more stops, and whether newer customers are weaker.",
        "**Survival Curves and Hazard** show when to act: the tenures where hazard peaks are the windows for proactive retention.",
        "**Markets and Channels, Price and Stop Reasons** show where and why: which segments to protect and which stop types to address with offers versus credit policy.",
        "**Customer Value and Forecast** size the prize: revenue at risk and the expected effect of reducing hazard by a given amount.",
        "**Survival Drivers and Retention Test Planner** close the loop: who to target and how to run a test that proves impact before roll-out.",
    ])


# ====================================================================== 5
def section5(doc):
    page_break(doc)
    h(doc, "5. Findings and Conclusion", 1)
    h(doc, "5.1 Preliminary signals from profiling", 2)
    para(doc, "These are first-pass numbers from profiling queries. They are re-tested in Phases 2 and 3 before being reported as findings.", italic=True, color=DARK)
    table(doc, ["Signal", "Preliminary value", "Why it matters"], [
        ["Active base and monthly fee run-rate", "2,390,959 active; about $93.7M per month", "Size of the value at stake"],
        ["Stops recorded 2004 to 2006", "2,677,076 (V 70%, I 30%, M under 1%)", "Scale of loss; involuntary stops are a credit problem, not an offer problem"],
        ["2006 vs 2005", "Starts down 49%; stops up 15%", "The base is shrinking; both acquisition and retention need attention"],
        ["Day-100 hazard", "Naive 0.055% vs corrected 0.088% (+59%)", "Left truncation materially understates risk"],
        ["One-year survival / median tenure (Phase 1 measures)", "69.5% and 576 days corrected vs 79.2% and 930 days naive", "Uncorrected reporting overstates retention by about 10 points"],
        ["Contract-anniversary spike", "Daily hazard 0.60% on day 364, 1.98% on day 365", "Supports H3: the anniversary is the key retention window"],
        ["Markets", "Median tenure: Smallville 1,150, Metropolis 611, Gotham 448 days; year-one stop rate Gotham 1.20x and Smallville 0.43x average", "Supports H1 pending formal tests"],
        ["Rate plans", "One-year survival: Bottom 71%, Middle 66%, Top 56%", "Higher-fee plans lose customers faster"],
        ["Fee gap at day 365", "Stoppers pay $35.94 vs $38.40 for those who stay (95% CI of gap -$2.56 to -$2.36)", "Early evidence against H4 at the anniversary; full tenure profile in Notebook 07"],
        ["Base movement", "Active base 2.33M (end 2004), 2.74M (end 2005), 2.39M (end 2006): -12.9% in 2006", "Confirms contraction"],
    ], [4.8, 5.6, 6.6])

    h(doc, "5.2 Expected outcomes", 2)
    bullets(doc, [
        "A single, bias-corrected survival and hazard view that replaces ad-hoc churn rates.",
        "Clear timing of risk (anniversary and early-life windows) to schedule retention activity.",
        "Segment-level evidence (market, channel, plan, fee) to steer acquisition spend toward durable customers.",
        "Revenue at risk and a 12-month stop forecast with ranges for planning.",
        "A ranked list of high-risk, high-value active subscribers and a test design to prove any intervention.",
    ])
    h(doc, "5.3 Strategic summary", 2)
    para(doc, "The data supports a full survival programme. The two critical technical points are the left-truncation correction, without which every retention number is optimistic, and the aggregated survival layer, which keeps every number exact at 5M-record scale. The phased roadmap builds and proves the measure layer first, then the Python analytics, and only then the executive report.")

    h(doc, "5.4 Open questions", 2)
    table(doc, ["#", "Question", "Resolution", "Status"], [
        ["Q1", "Can the custom survival visual take a Count (weight) field?", "Checked in Phase 4: the visual has no weight input (it pages through data in 30,000-row windows). It uses the 2% stratified sample (D15); the weighted feed stays ready if a weight role is added.", "Answered"],
        ["Q2", "Data-quality treatment.", "182 rows excluded (181 missing start date, 1 stop before start) and logged.", "Accepted"],
        ["Q3", "Revenue basis and discount rate for customer value.", "MonthlyFee as revenue; 10% annual discount rate (parameter); undiscounted also shown.", "Accepted"],
        ["Q4", "Forecast horizon.", "Calendar 2007 (12 months after the cut-off).", "Accepted"],
        ["Q5", "Before-and-after in-life event analysis.", "Deferred (T33): no in-life event in Subscribers.", "Accepted"],
        ["Q6", "Power BI source.", "SQL Server SQLBook kept; revisit at end of Phase 2 (D12).", "Accepted"],
        ["Q7", "Report canvas and page list.", "1920 x 1080, 13 pages plus drill-through and glossary.", "Accepted"],
    ], [1.0, 6.4, 7.4, 2.2])
    callout(doc, "Sign-off record", [
        "Step 2 plan approved on 08 November 2026; Phase 1 delivered the same day.",
        "Phase 2 (DAX validation) completed the same day: 100% of measures and checks pass at 1e-9.",
        "Phase 3 (Python analytics) completed: 13 notebooks executed end to end; H1-H10 tested; outputs exported for Power BI.",
        "Phase 4 (integration) completed: Python outputs in the model, 131 measures validated at 1e-9.",
        "Phase 5 (leadership report) completed: 13 pages plus drill-through and glossary, every page reviewed on screen in Power BI Desktop.",
        "Phase 6 (documentation) completed: master documentation .docx and .pdf in _doc, dictionaries generated from the saved model.",
        "Phase 7 (hand-over) completed: HANDOVER.md runbook and the decision-science report for senior management (.docx and .pdf).",
    ])


# ====================================================================== 6
def section6(doc):
    page_break(doc)
    h(doc, "6. Technical Specifications", 1)
    h(doc, "6.1 Semantic model (as built in Phase 1)", 2)
    table(doc, ["Table", "Type", "Grain and key", "Source"], [
        ["Subscribers", "Fact (5,067,853 rows)", "SubscriberId", "SQL: _staging\\sql\\subscribers.sql (helper columns, DQ exclusions)"],
        ["Survival Input", "Aggregated fact (1.94M)", "Window x segment x tenure day", "SQL: _base.sql + survival_input.sql"],
        ["Survival Curve", "Life table (738K)", "Window x Compare By group x tenure day", "SQL: _base.sql + survival_curve.sql"],
        ["Survival Visual Feed", "Weighted feed (86,930)", "Compare By group x entry month x tenure month x stop flag", "SQL: _base.sql + survival_visual_feed.sql"],
        ["DQ Exclusions", "Register (182)", "SubscriberId with exclusion reason", "SQL: dq_exclusions.sql"],
        ["Date", "Marked date table (18,628)", "Date; 1958 to 2008", "SQLBook Calendar, filtered; year-month and quarter added"],
        ["Market, Channel, Rate Plan, Fee Band, Start Cohort, Stop Type", "Dimensions", "One row per member with sort order", "Static Power Query tables"],
        ["Tenure", "Dimension (17,704)", "Tenure day 0 to 17,703 with month, week, year, band, anniversary window", "Power Query"],
        ["Survival Window", "Dimension (5)", "All, 2004, 2005, 2006, Naive", "Static Power Query table"],
        ["Compare By", "Dimension (35)", "GroupDim x GroupMember: All, Market, Channel, Rate Plan, Fee Band, Start Cohort, Market x Channel", "Static Power Query table"],
        ["Param Horizon, Param Target Hazard Ratio, Param Discount Rate, Param Min At Risk, Param Test Settings", "What-if parameters", "Disconnected", "DAX calculated tables"],
        ["_Measures", "Measure table", "131 measures", "Calculated"],
        ["Subscriber Analytics and other Python outputs", "Phase 4", "See 6.6", "_PythonNotebook\\outputs"],
    ], [4.6, 3.2, 5.2, 4.0])
    para(doc, "Relationships (20, all single-direction many-to-one): Subscribers to Date on StartDate (active) and StopDate (inactive, used with USERELATIONSHIP); Subscribers and Survival Input to Market, Channel, Rate Plan, Fee Band, Start Cohort and Tenure; Subscribers to Stop Type; Survival Input and Survival Curve to Survival Window; Survival Curve and Survival Visual Feed to Compare By; Survival Curve to Tenure. Source parameters: SqlServer, SqlDatabase. Auto date/time is off.")

    h(doc, "6.2 Columns added in Power Query (Subscribers)", 2)
    table(doc, ["Column", "Definition"], [
        ["StopFlag", "1 if IsActive = 0, else 0"],
        ["EntryTenure", "max(0, 2004-01-01 minus StartDate) in days"],
        ["IsLeftTruncated", "1 if StartDate < 2004-01-01"],
        ["StartYear / StartCohort", "Year of StartDate; cohort label (pre-2004 grouped by year)"],
        ["TenureMonth, TenureBand", "floor(Tenure / 30.4); bands 0-90, 91-180, 181-365, 366-730, 731+"],
        ["FeeBand", "Bands of MonthlyFee (e.g. under $30, $30-40, $40-60, $60+)"],
        ["StopTypeName", "Voluntary, Involuntary, Migration, Active"],
        ["SegmentKey", "Market | Channel | RatePlan"],
        ["(Excluded rows)", "Not loaded into Subscribers; held in the DQ Exclusions table with ExclusionReason"],
    ], [4.2, 12.8])

    h(doc, "6.3 Measure catalogue", 2)
    para(doc, "Phase 1 built 108 measures, each with a description, format string and numbered display folder. The full list with descriptions is in Appendix B; DAX expressions are in _staging\\measure_catalog_phase1.csv. Counts by folder: 00 Narrative 3, 01 Base Performance 14, 02 Acquisition and Growth 7, 03 Survival and Hazard 28, 04 Stop Reasons 9, 05 Markets and Channels 4, 06 Price and Rate Plan 7, 07 Customer Value 6, 08 Statistics and Quality 10, 09 Prescriptive 5, 99 Helpers 15. Folder 10 Subscriber Analytics is added in Phase 4.")
    para(doc, "The table below is the original plan by folder, kept for traceability.", italic=True, size=8.5, color=DARK)
    measures = [
        ["00 Narrative", "Headline Text; Selection Context Text; Survival Sentence; Risk Sentence", "Dynamic text for cards and titles"],
        ["01 Base Performance", "Subscribers; Active Subscribers; Stopped Subscribers; Active Rate %; Starts; Stops; Net Adds; Stop-to-Start Ratio; Voluntary / Involuntary / Migration Stops; Voluntary Stop Share %; Monthly Fee Run-Rate; Last Data Date", "Counts and flows; date guards using Last Data Date"],
        ["02 Acquisition and Growth", "Starts YoY %; Stops YoY %; Net Growth Rate %; Base at Period Start; Base at Period End; Starts by Channel Share %", "Time intelligence on Date"],
        ["03 Survival and Hazard", "Population at Risk; Stops at Tenure; Hazard; Hazard Lower 95; Hazard Upper 95; Survival; Survival Lower 95; Survival Upper 95; Cumulative Churn %; Cumulative Hazard; Median Tenure; Survival at 90 / 365 / 730; Expected Customer-Days 365; Constant-Hazard Equivalent; Half-Life; Naive Hazard; Truncation Bias %", "Exact, truncation-corrected life table"],
        ["04 Stop Reasons", "Cause-Specific Hazard (V, I, M); Cumulative Incidence (V, I, M); Share of Stops by Reason at Tenure", "Competing risks"],
        ["05 Markets and Channels", "Hazard Ratio vs Reference; Survival Gap vs Overall (pp); Segment Survival Rank; Median Tenure Gap", "Segment comparison"],
        ["06 Price and Rate Plan", "Avg Fee (Active at Tenure); Avg Fee (Stopped at Tenure); Fee Gap; Fee Gap CI Lower / Upper; Average Fee", "Fee gap profile"],
        ["07 Customer Value", "Conditional Survival 365 | d; Expected Remaining Tenure; Expected Revenue Next 12m; Year-Two Revenue per Start; Discounted Value per Subscriber; Revenue at Risk 12m", "Survival x fee"],
        ["08 Statistics and Quality", "Rows Excluded (DQ); Left-Truncated Subscribers; Truncation Date; Censor Date; Low At-Risk Flag; Validation Pass Rate", "Trust and transparency"],
        ["09 Prescriptive", "Target Hazard Ratio (param); Required Events; Required Sample Size; Expected Test Duration; Interim Boundary Z", "Retention test planner"],
        ["10 Subscriber Analytics", "Avg 12m Stop Probability; High-Risk Subscribers; Value at Risk; Expected Stops 12m (Low / Central / High); Risk Tier Share %", "From Python outputs (Phase 4)"],
        ["99 Helpers", "Selected Tenure; Selected Horizon; Max Tenure in Context; sort helpers", "Hidden helpers"],
    ]
    table(doc, ["Folder", "Measures", "Notes"], measures, [3.4, 10.0, 3.6], font_size=8, bold_first_col=True)
    callout(doc, "Core DAX patterns (to be finalised and validated)", [
        "**Population at Risk(t)** = entries with EntryTenure <= t minus subscribers that left (stopped or censored) before t, read from Survival Input running sums over the Tenure table.",
        "**Survival(t)** = EXP( SUMX( tenures u <= t, LN( 1 - Hazard(u) ) ) ), with a guard where Hazard = 1 or at-risk = 0.",
        "**Greenwood variance** accumulated as SUM( d / (n x (n - d)) ) for the log-log confidence band.",
        "**Date guard**: IF( MIN( Date[Date] ) <= [Last Data Date], ... ) on all time-intelligence measures.",
    ])

    h(doc, "6.4 Python and validation folder structure", 2)
    table(doc, ["Path", "Contents"], [
        [".venv\\", "Python 3.12 virtual environment (not committed)"],
        ["data\\raw\\", "Offline extract (*.tsv) and _manifest.csv with row counts and SHA-256"],
        ["_staging\\sql\\", "SQL transformation rules used by the model's native queries (single source of truth)"],
        ["_staging\\build_m.py", "Generates the Power Query expressions from the SQL files"],
        ["_DaxValidation\\00_dax_validation.ipynb", "Rebuilds every measure from data\\raw and reconciles to Power BI"],
        ["_DaxValidation\\dax_engine.py", "Python equivalents of each DAX measure (BLANK and rounding semantics)"],
        ["_DaxValidation\\reference\\", "measures_catalog.json / .csv and DAX query outputs with integrity manifest"],
        ["_DaxValidation\\results\\", "Scorecard, discrepancy log, coverage report"],
        ["_PythonNotebook\\01..13 *.ipynb", "Analysis notebooks (6.5)"],
        ["_PythonNotebook\\src\\", "Shared modules: loading, life table, plotting style"],
        ["_PythonNotebook\\parquet\\", "Clean data layers with a data dictionary"],
        ["_PythonNotebook\\outputs\\", "Exports consumed by Power BI (6.6)"],
        ["_PythonNotebook\\images\\", "Figures, prefixed with the notebook number"],
        ["_doc\\", "Living plan, final documentation, decision-science report; build scripts in _doc\\build"],
        ["_backup\\, _staging\\", "Model and report backups; PBIR generator and theme"],
    ], [6.2, 10.8])

    h(doc, "6.5 Notebook plan", 2)
    table(doc, ["#", "Notebook", "Techniques", "Hypotheses"], [
        ["01", "Data preparation and reconciliation", "Load, clean, entry tenure, survival input tables, reconcile to Power BI counts", "-"],
        ["02", "Observation window and left truncation", "T02, naive vs corrected curves", "H5"],
        ["03", "Life table and Kaplan-Meier", "T04 to T09", "-"],
        ["04", "Hazard profile and anniversary risk", "T10, T09", "H3"],
        ["05", "Markets, channels and rate plans", "T11 to T13", "H1, H2"],
        ["06", "Stop reasons and competing risks", "T17", "H7"],
        ["07", "Survival drivers: fee and Cox regression", "T14 to T16", "H2, H4"],
        ["08", "Parametric models and tail extrapolation", "T24, T25", "-"],
        ["09", "Cohorts, calendar trends and back-testing", "T18 to T20", "H6, H8"],
        ["10", "Conditional survival and customer value", "T21 to T23", "H9, H10"],
        ["11", "Forecasting stops, base and revenue", "T26", "-"],
        ["12", "Risk scoring and retention-test design", "T27 to T32", "-"],
        ["13", "Consolidated exports for Power BI", "Builds outputs in 6.6", "-"],
    ], [1.0, 5.4, 7.4, 3.2])
    para(doc, "Each notebook follows: Introduction and hypotheses, Review, Methodology, Analysis, Conclusion, Recommendations. All notebooks must run top-to-bottom in a clean kernel.")

    h(doc, "6.6 Python outputs into Power BI (Phase 4)", 2)
    table(doc, ["File (in _PythonNotebook\\outputs\\)", "Grain", "Used by"], [
        ["subscriber_analytics.parquet", "One row per active subscriber: risk score, risk tier, expected remaining tenure, value, value at risk", "Forecast and Risk page; folder 10"],
        ["hazard_ratios.csv", "Model x factor level: HR, CI, p-value", "Survival Drivers page"],
        ["forecast_stops.csv", "Month x segment x scenario (low, central, high)", "Forecast and Risk page"],
        ["parametric_fits.csv", "Segment x distribution: parameters, AIC", "Method page, forecasts"],
        ["hypothesis_verdicts.csv", "Hypothesis: verdict, evidence, caveats", "Survival Drivers and Executive pages"],
        ["retention_test_designs.csv", "Scenario: HR, alpha, power, events, sample size, duration", "Retention Test Planner"],
    ], [5.0, 7.6, 4.4])

    h(doc, "6.7 Roadmap", 2)
    table(doc, ["Phase", "Deliverables", "Done when"], [
        ["1 Model foundations", "Backup; remove out-of-scope tables and auto date/time; Date and segment dimensions; Tenure, Survival Input and Visual Feed tables; _Measures with folders 00 to 09 and 99; DAX tests by grain", "Every measure returns expected values and the TMDL on disk reflects all changes"],
        ["2 DAX validation", "measures_catalog; reference DAX outputs; dax_engine.py; 00_dax_validation.ipynb; scorecard", "100% of measures pass at 1e-9"],
        ["3 Python notebooks", "Notebooks 01 to 13; parquet layers; figures; requirements; README", "All notebooks run cleanly; conclusions match statistical outputs"],
        ["4 Integration", "Python outputs ingested; folder 10 measures; reconciliation to Python totals", "Risk and segment slicers filter core measures with no errors"],
        ["5 Leadership report", "Theme file; 13 pages plus drill-through and glossary; schema-validated PBIR; old pages removed", "All pages render with no visual errors and pass executive review"],
        ["6 Documentation", "Master .docx and .pdf in _doc with TMDL-derived dictionaries", "Everything documented; TOC updates cleanly"],
        ["7 Hand-over", "Maintenance runbook; decision-science report (.docx, .pdf) with visual screenshots", "Hand-over accepted"],
    ], [3.2, 8.6, 5.2], bold_first_col=True)

    h(doc, "6.8 Technical standards", 2)
    bullets(doc, [
        "Back up SemanticModel\\definition and Report\\definition to _backup\\ with a dated name before every change.",
        "Model edits through the live modelling connection, then save in Power BI Desktop and confirm the TMDL on disk; offline TMDL or PBIR edits only with Desktop closed.",
        "Sort-order and helper columns in Power Query, not DAX calculated columns.",
        "Measures: explicit, with description and format string; DIVIDE for ratios; variables for readability; no bidirectional filters except the Phase 4 one-to-one link.",
        "Python: pinned requirements, shared modules in src\\, deterministic seeds, notebooks run end-to-end before commit.",
        "Charts: colour-blind-safe palette, single axis, direct labels up to 4 series, checked for clipping and overlaps.",
    ])

    h(doc, "6.9 Risks and mitigations", 2)
    table(doc, ["Risk", "Impact", "Mitigation"], [
        ["Day-level survival measures are slow over 5M rows", "Slow report", "Aggregated Survival Input table; measures iterate tenures, not subscribers"],
        ["Custom visual cannot take a weight field", "Cannot use visual at scale", "Native line charts on DAX survival measures; visual on drill-through only"],
        ["Left truncation ignored somewhere in the chain", "Optimistic survival", "Entry tenure built once in Power Query and Python; validated in Phase 2"],
        ["Proportional hazards assumption fails", "Misleading hazard ratios", "Diagnostics; time-varying effects or stratification"],
        ["Tail sparsity at long tenures", "Unstable curves and forecasts", "Minimum at-risk rule, fading, parametric tail extrapolation"],
        ["Forecast depends on calibration window", "False precision", "Back-test and show low/central/high ranges"],
        ["Desktop closed without saving after live edits", "Lost model changes", "Save immediately and verify TMDL on disk after each step"],
        ["Large data files (316 MB TSV)", "Slow or blocked transfers", "Keep raw extract out of git; parquet layers for notebooks"],
    ], [5.4, 3.6, 8.0])
    section6_validation(doc)


def section6_validation(doc):
    import csv
    res = VALIDATION / "results"
    if not (res / "coverage.csv").exists():
        return
    h(doc, "6.10 DAX validation results (Phase 2)", 2)
    cov = next(csv.DictReader(open(res / "coverage.csv", encoding="utf-8")))
    para(doc, "Every measure was re-implemented in Python from data\\raw (_DaxValidation\\dax_engine.py) and compared with the value Power BI returns across 13 reference query sets covering every reporting grain: overall, year, month, market x channel x rate plan, fee band x cohort x stop type, single tenure day, tenure x market x observation window, tenure band, Compare By group x window, Compare By group x tenure, parameter sweeps, minimum-at-risk and narrative text, plus table-level totals. Reference values were extracted with DAX Studio's command-line tool and protected by a SHA-256 manifest.")
    table(doc, ["Result", "Value"], [
        ["Measures in model / covered / passing", f"{cov['measures_in_model']} / {cov['measures_covered']} / {cov['measures_passing']}"],
        ["Checks passing", f"{int(cov['checks_passing']):,} of {int(cov['total_checks']):,}"],
        ["Tolerance", "1e-9 relative (absolute floor 1e-9); text and dates exact; BLANK must match BLANK"],
        ["Largest relative difference", "1.0e-12"],
        ["Table totals (rows and sums for every table, window and feed dimension)", "18 of 18 reconciled"],
    ], [7.0, 10.0], bold_first_col=True)
    img = res / "00_validation_coverage.png"
    if img.exists():
        from docx.shared import Cm as _Cm
        doc.add_picture(str(img), width=_Cm(15.5))
    if (VALIDATION / "defect_log.csv").exists():
        h(doc, "Defects found and fixed", 3)
        rows = [[r["id"], r["classification"], r["object"], r["root_cause"], r["status"]]
                for r in csv.DictReader(open(VALIDATION / "defect_log.csv", encoding="utf-8"))]
        table(doc, ["ID", "Class", "Object", "Root cause", "Status"], rows, [1.1, 2.8, 4.0, 6.0, 3.1], font_size=7.5)
    para(doc, "An independent check recomputed the left-truncated Kaplan-Meier curve directly from subscriber-level entry and exit tenures and matched the model's [Survival] measure to within 1.3e-15. Re-run instructions: _DaxValidation\\README.md.")
    section6_notebooks(doc)


def section6_notebooks(doc):
    import csv
    out = NOTEBOOKS / "outputs"
    if not (out / "hypothesis_verdicts.csv").exists():
        return
    from docx.shared import Cm as _Cm
    page_break(doc)
    h(doc, "6.11 Python analytics results (Phase 3)", 2)
    para(doc, "Thirteen notebooks in _PythonNotebook apply the techniques catalogue to all 5.07 million subscribers from data\\raw. Each follows introduction and hypotheses, review, methodology, analysis, conclusion and recommendations, and all were executed top to bottom in a clean run. The shared library (src\\survbi) reuses the Phase 2 validated pipeline; its Kaplan-Meier estimator matches the lifelines library to 5e-15.")
    h(doc, "Hypothesis verdicts", 3)
    rows = [[r["hypothesis_id"], r["hypothesis"], r["verdict"], r["evidence"]] for r in csv.DictReader(open(out / "hypothesis_verdicts.csv", encoding="utf-8"))]
    table(doc, ["ID", "Hypothesis", "Verdict", "Evidence"], rows, [1.0, 4.6, 2.2, 9.2], font_size=7.5)
    h(doc, "Key findings", 3)
    bullets(doc, [
        "**Retention (corrected for left truncation):** 69.5% of new subscribers remain after one year, 43.0% after two and 30.1% after three; median tenure 576 days. Ignoring truncation overstates one-year survival by 9.6 points (H5).",
        "**When customers leave:** the first anniversary is the riskiest moment. The daily hazard rises from 0.60% on day 364 to 1.98% on day 365, and days 360 to 370 run at 9 times baseline. The spike is voluntary and has nearly doubled since 2004 (H3). Involuntary stops peak in months 3 to 6 (H7).",
        "**Where:** Smallville keeps customers far longer than Gotham (one-year survival 85.5% vs 64.5%). Store is the best channel. Mail and Chain lose customers early; Dealer loses them at contract end. Gotham Chain is the weakest segment (44%) (H1, H2).",
        "**Price:** in the first year, customers who stop pay $3 to $4 a month more than those who stay; at contract end, leavers pay less. Adjusted risk is U-shaped in fee (H4 partly).",
        "**Trend:** the 2006 cohort is weaker (adjusted hazard 1.19x 2004) and anniversary risk rose 45% from 2004 to 2006. A model trained on 2004-2005 under-predicted 2006 stops by about 10% (H6, H8 partly).",
        "**Value:** a new customer is worth about $490 (Gotham Chain) to $970 (Smallville Store) in three-year discounted revenue. Seven of 36 segments generate 62% of year-two revenue (H10). The active base carries about $164M to $183M of revenue at risk over the next year, and Gotham Dealer holds about 40% of it.",
        "**Outlook 2007:** about 650,000 to 730,000 stops from today's 2.39M base. At 2006 start volumes the base shrinks by about 110,000 (central) to 280,000 (pessimistic).",
        "**Action and proof:** risk tiers rank customers correctly (back-test AUC 0.63); testing a 20% hazard reduction needs about 1,300 very-high-risk customers; tests use three O'Brien-Fleming interim looks.",
    ])
    for img, cap in (("04_daily_hazard.png", "Daily stop risk, all subscribers (Notebook 04)"),
                     ("07_hazard_ratio_forest.png", "Adjusted hazard ratios, full population (Notebook 07)")):
        p = NOTEBOOKS / "images" / img
        if p.exists():
            doc.add_picture(str(p), width=_Cm(16))
            para(doc, cap, italic=True, size=8, color=DARK)
    h(doc, "Outputs for Phase 4", 3)
    rows = []
    for f, desc in (("subscriber_analytics.parquet", "One row per active subscriber: 12-month stop probability, expected days and revenue, revenue at risk, risk and value tiers, priority"),
                    ("segment_analytics.csv", "Market x channel x plan: active base, expected stops, expected revenue, revenue at risk"),
                    ("hazard_ratios.csv", "Adjusted hazard ratios (full population)"), ("forecast_stops.csv", "2007 stops, revenue and active base by scenario and month"),
                    ("parametric_fits.csv", "Whole-curve and tail model fits"), ("hypothesis_verdicts.csv", "H1-H10 verdicts, evidence, caveats"),
                    ("retention_test_designs.csv", "Sample sizes, group-sequential boundaries, non-inferiority and cluster checks")):
        rows.append([f, desc])
    table(doc, ["File (_PythonNotebook\\outputs)", "Contents"], rows, [5.4, 11.6])
    section6_integration(doc)
    section6_report(doc)


def section6_integration(doc):
    page_break(doc)
    h(doc, "6.12 Python outputs in the Power BI model (Phase 4)", 2)
    table(doc, ["Table", "Source", "Rows", "Relationships and use"], [
        ["Survival Input", "Parquet (Python, D12)", "1,935,976", "Unchanged schema; replaces SQL native query"],
        ["Survival Curve", "Parquet (Python, D12)", "738,427", "Unchanged schema; replaces SQL native query"],
        ["Survival Visual Feed", "Parquet (Python, D12)", "86,930", "Weighted feed, ready if the visual gains a weight input"],
        ["Survival Visual Sample", "Parquet (Notebook 13)", "101,355", "One row per sampled subscriber; to Market, Channel, Rate Plan, Fee Band, Start Cohort; feeds the custom visual"],
        ["Subscriber Analytics", "Parquet (Notebooks 10, 12)", "2,390,793", "1:1 with Subscribers[SubscriberId], both directions: risk and value tiers slice every subscriber measure"],
        ["Hazard Ratios", "CSV (Notebook 07)", "15", "Survival Drivers page"],
        ["Forecast", "CSV (Notebook 11)", "468", "Forecast and Risk page; scenario slicer"],
        ["Hypothesis Verdicts", "CSV (Notebooks 02-10)", "10", "Executive and Survival Drivers pages"],
        ["Test Sizes, Sequential Boundaries", "CSV (Notebook 12)", "12, 3", "Retention Test Planner page"],
    ], [3.6, 3.4, 2.0, 8.0], font_size=8)
    para(doc, "Folder 10 Subscriber Analytics holds 23 measures (scored subscribers, 12-month stop probability, expected stops, expected revenue, revenue at risk, high-risk counts and shares, the Protect now list, and the 2007 forecast by scenario). The model now has 131 measures, 28 tables and 26 relationships; all sort keys are built in Power Query.")
    table(doc, ["Reconciliation check (Power BI vs Python)", "Result"], [
        ["Expected stops in the next 12 months, scored base", "726,921 in both"],
        ["Revenue at risk, next 12 months", "$183.09M in both"],
        ["2007 forecast, central: stops / revenue / end-2007 base", "767,420 / $1,101M / 2,279,566 in both"],
        ["Risk tiers (subscribers, mean probability, stops, revenue at risk)", "Identical for all four tiers"],
        ["DAX validation, all 131 measures (R00-R14)", "100% of checks pass at 1e-9 (see _DaxValidation\\results)"],
    ], [9.0, 8.0], bold_first_col=True)
    para(doc, "Re-validation found one more model defect (D-04: tier measures replaced, rather than intersected with, the current tier filter; fixed with KEEPFILTERS) and one engine defect (D-05). Both are fixed and logged.")


def appendix(doc):
    page_break(doc)
    h(doc, "Appendix A. Glossary", 1)
    table(doc, ["Term", "Meaning"], [
        ["Censored", "A subscriber still active at the cut-off; their full tenure is not yet known."],
        ["Left truncation", "Subscribers only appear if they survived until observation began (2004-01-01); they are counted at risk only from that point."],
        ["Hazard", "The chance of stopping at a given tenure, for subscribers still active at that tenure."],
        ["Survival S(t)", "The share of subscribers expected to still be active at tenure t."],
        ["Median tenure", "The tenure at which half of subscribers are expected to have stopped."],
        ["Cumulative incidence", "The share expected to have stopped for a specific reason by tenure t."],
        ["Hazard ratio", "How many times higher (or lower) a segment's hazard is than a reference segment's."],
        ["RMST", "Restricted mean survival time: expected days active within a fixed horizon (e.g. 365 days)."],
        ["Conditional survival", "Survival from now on, for subscribers who have already reached a given tenure."],
        ["Group-sequential test", "A trial design with planned interim looks that can stop early while controlling error rates."],
    ], [4.0, 13.0], bold_first_col=True)

    import csv
    if CATALOG.exists():
        page_break(doc)
        h(doc, "Appendix B. Measure catalogue (Phase 1)", 1)
        para(doc, "Generated from the live model. Hidden helper measures are marked (h). DAX expressions: _staging\\measure_catalog_phase1.csv.")
        with open(CATALOG, encoding="utf-8") as f:
            rows = [[r["DisplayFolder"], r["Measure"] + (" (h)" if r["IsHidden"] == "True" else ""), r["FormatString"], r["Description"]]
                    for r in csv.DictReader(f)]
        table(doc, ["Folder", "Measure", "Format", "Description"], rows, [2.6, 4.0, 1.9, 8.5], font_size=7)



def section6_report(doc):
    page_break(doc)
    h(doc, "6.13 Leadership report (Phase 5)", 2)
    para(doc, "The report is generated by _staging\\build_report.py (deterministic PBIR writer), validated with the Power BI report CLI and reviewed page by page in Power BI Desktop. Canvas 1920 x 1080; red header band with the page question; colour-blind-safe series colours fixed per segment member on every page; red reserved for stops and risk.")
    table(doc, ["Page", "Techniques", "Custom survival visual / Python figures"], [
        ["1 Executive Summary", "T01, T05, T07, T22, T26, T27; H1-H10", "Custom visual: survival by market"],
        ["2 Base Dynamics", "T01, T03", "-"],
        ["3 Survival Curves", "T05, T06, T07, T11", "Custom visual x4: S(t) by market and channel, 1 - S(t) by plan, H(t) by start year"],
        ["4 Hazard and Anniversary Risk", "T04, T09, T10, T13", "-"],
        ["5 Markets and Channels", "T11, T12, T13", "Python: hazard-ratio heatmap (NB05)"],
        ["6 Price and Rate Plan", "T14, T15 (fee band)", "-"],
        ["7 Stop Reasons", "T17", "Python: cumulative incidence by market (NB06)"],
        ["8 Cohorts and Trends", "T18, T19", "Python: 365-day hazard series (NB04), window hazards (NB09)"],
        ["9 Customer Value", "T08, T21, T22, T23", "Python: Pareto, monetisation frontier, value per start (NB10)"],
        ["10 Survival Drivers", "T15, T24, T25; H1-H10", "Python: forest plot (NB07), parametric fits (NB08)"],
        ["11 Forecast and Risk", "T20, T26, T27", "Python: back-test calibration (NB12)"],
        ["12 Retention Test Planner", "T29, T30, T31, T32", "-"],
        ["13 Method and Data Quality", "T02, T09; validation record", "Python: hazard precision (NB03)"],
        ["Segment Detail (drill-through on Market)", "T05, T04, T27", "Custom visual: survival by channel"],
        ["Glossary", "-", "-"],
    ], [5.0, 4.6, 7.4], font_size=8)
    h(doc, "Review findings fixed during the build", 3)
    bullets(doc, [
        "Survivor fee and fee gap are defined at a single tenure day: KPIs now read at day 365 (stoppers $35.94 vs still active $38.40, gap -$2.46, 95% CI -$2.56 to -$2.36); the fee-gap chart covers days 300-430 so it renders quickly.",
        "Forecast scenarios: the optimistic case has more stops (2005-level starts) but the largest end-2007 base (2.86M vs 2.28M central, 2.11M pessimistic); a base-by-scenario chart sits next to the stops chart.",
        "The custom visual excludes 85 sample rows (0.08%) whose entry equals exit (no time at risk); stated in the footnote.",
        "Cumulative hazard by start year is limited to 2004-2006 starters, who are observed from day 0.",
        "The four custom visuals on Survival Curves each page through 101,355 rows, so that page takes longer to load than the others.",
        "Power BI Desktop flags unsaved changes each time the project opens; close without saving before regenerating the report, or Desktop will write the old pages back.",
    ])


if __name__ == "__main__":
    main()
