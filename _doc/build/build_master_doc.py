"""Phase 6: master solution documentation (Word), generated from the saved model and the project outputs.

Run:  .venv\\Scripts\\python.exe _doc\\build\\build_master_doc.py
Then: powershell -File _doc\\build\\word_finalise.ps1   (updates TOC / figure lists in Word and exports the PDF)
"""
from __future__ import annotations

import ast
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from PIL import Image  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402

import build_plan_doc as plan  # noqa: E402  (living plan: change log, phase status)
from docstyle import (DARK, INK, LIGHT, RED, TINT, add_runs, bullets, callout, cover_band, h,  # noqa: E402
                      header_footer, new_document, page_break, para, rgb, shade, table, toc)
from tmdl_parse import lineage, load_model  # noqa: E402
from column_notes import describe  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "_doc"
IMG = DOC / "images"
PYIMG = ROOT / "_PythonNotebook" / "images"
OUT = ROOT / "_PythonNotebook" / "outputs"
VERSION = "1.1"
DATE = "08 November 2026"
OUTFILE = DOC / "SurvivalSolution_Master_Documentation.docx"

KR = json.loads((OUT / "key_results.json").read_text())


# ---------------------------------------------------------------- field helpers
def _fld(p, instr, placeholder=""):
    r = p.add_run()
    for kind, val in (("begin", None), ("instr", instr), ("separate", None), ("text", placeholder), ("end", None)):
        if kind == "instr":
            e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = val
        elif kind == "text":
            e = OxmlElement("w:t"); e.set(qn("xml:space"), "preserve"); e.text = val
        else:
            e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), kind)
        r._r.append(e)
    return r


def caption(doc, kind, text):
    p = doc.add_paragraph(style="Caption")
    r = p.add_run(f"{kind} ")
    _fld(p, f"SEQ {kind} \\* ARABIC", "#")
    p.add_run(f": {text}")
    for run in p.runs:
        run.font.size = Pt(8.5)
        run.font.color.rgb = rgb(DARK)
        run.italic = False
    p.paragraph_format.space_after = Pt(8)
    return p


def figure(doc, path, text, width_cm=17.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    c = caption(doc, "Figure", text)
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER


def tcap(doc, text):
    c = caption(doc, "Table", text)
    c.paragraph_format.keep_with_next = True
    c.paragraph_format.space_after = Pt(3)


def field_list(doc, instr):
    _fld(doc.add_paragraph(), instr, "Updated in Word.")


def code(doc, text, size=7):
    p = doc.add_paragraph()
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), LIGHT)
    pPr.append(shd)
    ind = OxmlElement("w:ind"); ind.set(qn("w:left"), "113"); ind.set(qn("w:right"), "113"); pPr.append(ind)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.0
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        r = p.add_run(ln.replace("\t", "    "))
        r.font.name = "Consolas"
        r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:hAnsi"), "Consolas")
        r.font.size = Pt(size)
        if i < len(lines) - 1:
            r.add_break()
    return p


# ---------------------------------------------------------------- diagrams
def _box(ax, x, y, w, hgt, text, fc, ec, tc="#25282B", fs=8, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, hgt, boxstyle="round,pad=0.004,rounding_size=0.01", fc=fc, ec=ec, lw=1))
    ax.text(x + w / 2, y + hgt / 2, text, ha="center", va="center", fontsize=fs, color=tc,
            fontweight="bold" if bold else "normal", wrap=True)


def architecture_png(path):
    fig, ax = plt.subplots(figsize=(11, 5.2), dpi=200)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    cols = [
        ("Sources", ["SQLBook (SQL Server)\nSubscribers, Calendar", "Offline extract\ndata\\raw (TSV)"]),
        ("Transformation", ["_staging\\sql\nbusiness rules (native queries)", "_DaxValidation\\pipeline.py\nsame rules in Python"]),
        ("Python analytics", ["13 notebooks\n(_PythonNotebook\\nbsrc)", "outputs\\ and outputs\\model\nParquet / CSV"]),
        ("Semantic model", ["SurvBIDashboard.SemanticModel\n28 tables, 131 measures", "DAX validation\n131/131 at 1e-9"]),
        ("Report", ["Leadership report\n13 pages + drill-through", "Custom survival visual\n2% sample"]),
    ]
    xw, gap = 0.17, 0.035
    for i, (head, items) in enumerate(cols):
        x = 0.01 + i * (xw + gap)
        _box(ax, x, 0.86, xw, 0.1, head, "#E60000", "#E60000", "white", 9, True)
        for j, it in enumerate(items):
            _box(ax, x, 0.56 - j * 0.3, xw, 0.24, it, "#F2F2F2", "#BEBEBE", fs=7.5)
        if i < len(cols) - 1:
            ax.annotate("", xy=(x + xw + gap - 0.004, 0.55), xytext=(x + xw + 0.004, 0.55),
                        arrowprops=dict(arrowstyle="-|>", color="#4A4D4E", lw=1.4))
    ax.text(0.5, 0.02, "Validated Python outputs feed the model through the DataFolder parameter (decision D12); "
            "Python re-computes every DAX measure independently (Phase 2).", ha="center", fontsize=7.5, color="#4A4D4E")
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def schema_png(path, rels):
    facts = ["Subscribers", "Survival Input", "Survival Curve", "Survival Visual Sample", "Survival Visual Feed"]
    dims = ["Date", "Market", "Channel", "Rate Plan", "Fee Band", "Start Cohort", "Stop Type", "Tenure",
            "Survival Window", "Compare By"]
    side = ["Subscriber Analytics"]
    pos = {}
    for i, d in enumerate(dims):
        pos[d] = (0.02, 0.93 - i * 0.095)
    for i, f in enumerate(facts):
        pos[f] = (0.42, 0.86 - i * 0.18)
    pos["Subscriber Analytics"] = (0.78, 0.86)
    standalone = ["Forecast", "Hazard Ratios", "Hypothesis Verdicts", "Test Sizes", "Sequential Boundaries",
                  "DQ Exclusions", "Param tables (5)", "_Measures (131 measures)"]
    for i, s in enumerate(standalone):
        pos[s] = (0.78, 0.66 - i * 0.075)
    w, hh = 0.2, 0.06
    fig, ax = plt.subplots(figsize=(11, 8), dpi=200)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    for r in rels:
        a = r.from_col.split(".")[0].strip("'")
        b = r.to_col.split(".")[0].strip("'")
        if a not in pos or b not in pos:
            continue
        (x1, y1), (x2, y2) = pos[a], pos[b]
        xa = x1 if x1 > x2 else x1 + w
        xb = x2 + w if x1 > x2 else x2
        ax.plot([xa, xb], [y1 + hh / 2, y2 + hh / 2], color="#E60000" if r.cross_filter == "both" else "#9AA5B1",
                lw=1.4 if r.cross_filter == "both" else 0.8, ls="--" if not r.active else "-", alpha=0.9, zorder=1)
    for n, (x, y) in pos.items():
        if n in facts or n in side:
            _box(ax, x, y, w, hh, n, "#FCE6E6", "#E60000", fs=8.5, bold=True)
        elif n in dims:
            _box(ax, x, y, w, hh, n, "#F2F2F2", "#4A4D4E", fs=8.5)
        else:
            _box(ax, x, y, w, hh * 0.85, n, "white", "#BEBEBE", "#4A4D4E", fs=7.5)
    ax.text(0.02, 0.0, "Facts (red), dimensions (grey), stand-alone tables (white). Grey line: single-direction many-to-one; "
            "red line: 1:1 both directions; dashed: inactive (Subscribers[StopDate] to Date, used with USERELATIONSHIP).",
            fontsize=7.5, color="#4A4D4E")
    ax.text(0.78, 0.71, "Stand-alone (no relationships)", fontsize=8, color="#4A4D4E", fontweight="bold")
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def crop_report(src: Path, dst: Path):
    im = Image.open(src).convert("RGB")
    w, hgt = im.size
    y = 30
    reds = [x for x in range(w) if (lambda p: p[0] > 200 and p[1] < 40 and p[2] < 40)(im.getpixel((x, y)))]
    x0, x1 = (min(reds), max(reds) + 1) if reds else (0, w)
    cw = x1 - x0
    ch = min(hgt, round(cw * 9 / 16))
    im.crop((x0, 0, x1, ch)).save(dst, optimize=True)


# ---------------------------------------------------------------- living-plan content (re-used, not retyped)
def plan_rows(prefix_regex):
    src = (Path(__file__).parent / "build_plan_doc.py").read_text(encoding="utf-8")
    rows = []
    for ln in src.splitlines():
        s = ln.strip()
        if re.match(r'\["' + prefix_regex + r'", ', s):
            rows.append(ast.literal_eval(s.rstrip(",")))
    return rows


def read_csv(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ================================================================ document
def build():
    tables, rels, params = load_model()
    tmap = {t.name: t for t in tables}
    measures = [m for t in tables for m in t.measures]
    n_cols = sum(len([c for c in t.columns if t.name != "_Measures"]) for t in tables)
    IMG.mkdir(exist_ok=True)
    (IMG / "report_cropped").mkdir(exist_ok=True)
    architecture_png(IMG / "architecture.png")
    schema_png(IMG / "schema.png", rels)

    doc = new_document()
    styles = doc.styles
    styles["Caption"].font.name = "Arial"
    header_footer(doc, "Survival Analytics Solution  |  Master documentation", f"v{VERSION}")

    # ---------------- cover
    cover_band(doc, "Survival Analytics Solution", "Master solution documentation: subscriber survival, risk and value",
               [["Version", f"{VERSION} (final, Phase 6)"], ["Date", DATE],
                ["Scope", "Power BI semantic model and leadership report; Python analytics notebooks; DAX validation"],
                ["Data", "SQLBook Subscribers: 5,067,853 subscriber records, stops observed 1 Jan 2004 to 28 Dec 2006"],
                ["Audience", "Executive leadership (Chapters 1, 4, 6); analysts and model owners (Chapters 2, 3, 5, 7, appendices)"],
                ["Status", "All phases delivered and validated; handed over (see HANDOVER.md)"]])
    callout(doc, "How to read this document", [
        "Leaders: Chapter 1 gives the problem and the answers; Chapter 4 shows each report page and what it means; Chapter 6 lists the actions.",
        "Analysts: Chapter 2 explains the methods, Chapter 3 the data model, Chapter 5 the Python evidence, Chapter 7 how to run and change the solution.",
        "Every measure and column is listed in Appendices A and B, generated from the saved model files, not typed by hand.",
    ])
    page_break(doc)

    # ---------------- contents
    h(doc, "Contents", 1)
    toc(doc)
    para(doc, "")
    h(doc, "List of figures", 2)
    field_list(doc, 'TOC \\h \\z \\c "Figure"')
    h(doc, "List of tables", 2)
    field_list(doc, 'TOC \\h \\z \\c "Table"')
    page_break(doc)

    # ================================================================ 1
    h(doc, "1. Executive Overview", 1)
    h(doc, "1.1 The business problem", 2)
    para(doc, "The subscriber base grew through 2005 and then contracted: the active base fell from 2.74M at the end of 2005 to "
              "2.39M at the end of 2006 (-12.9%), as starts halved (-49%) while stops rose 15%. Leadership needs to know how long "
              "customers stay, when and why they leave, which customers and segments are worth protecting, and how many customers "
              "and how much revenue the business will lose next year.")
    para(doc, "Standard churn rates cannot answer these questions reliably here. Stops before 1 January 2004 were never recorded, "
              "so 39.6% of subscribers enter the data part-way through their life. Ignoring this (left truncation) overstates "
              "one-year survival by 9.6 points (79.2% naive vs 69.5% corrected) and median tenure by 354 days. The solution "
              "therefore uses survival analysis, corrected for left truncation and right censoring, throughout.")
    h(doc, "1.2 Objectives", 2)
    bullets(doc, [
        "**Measure** survival, hazard and tenure correctly (bias-corrected) for every segment, and make the numbers trustworthy (every DAX measure independently re-computed in Python).",
        "**Explain** what drives survival: market, channel, fee, rate plan, cohort and stop reason, with adjusted effects and significance tests.",
        "**Value** customers: expected remaining tenure, expected revenue and revenue at risk, by segment and by subscriber.",
        "**Forecast** 2007 stops, active base and revenue with a scenario range.",
        "**Prescribe**: rank subscribers to protect and size retention tests that can prove impact before roll-out.",
    ])
    h(doc, "1.3 Hypotheses and verdicts", 2)
    verdicts = read_csv(OUT / "hypothesis_verdicts.csv")
    tcap(doc, "Hypotheses H1-H10 and verdicts from the Python notebooks")
    table(doc, ["ID", "Hypothesis", "Verdict", "Notebook"],
          [[v["hypothesis_id"], v["hypothesis"], v["verdict"], v["notebook"]] for v in verdicts], [1.1, 10.4, 3.2, 2.3], font_size=8.5)
    para(doc, "Seven hypotheses are Supported and three Partly Supported; none is rejected. Evidence and caveats are in Section 5.3.")
    h(doc, "1.4 Headline answers", 2)
    tcap(doc, "Headline results (exact; Power BI and Python agree)")
    table(doc, ["Question", "Answer"], [
        ["How long do customers stay?", "69.5% of new subscribers are active after 1 year, 43.0% after 2 and 30.1% after 3; median tenure 576 days."],
        ["When is risk highest?", "At the first contract anniversary: the day-365 hazard is 1.98% vs 0.60% the day before; days 360-370 run at 9x the baseline."],
        ["Where do customers last longest?", "Smallville (85.5% one-year survival, hazard ratio 0.56 vs Metropolis) and the Store channel (HR 0.62 vs Dealer)."],
        ["Why do they leave?", "Within three years 46.8% of starters stop voluntarily and 22.7% involuntarily (credit); involuntary stops come earlier (half by day 242 vs day 421)."],
        ["Is retention getting worse?", "Yes at the anniversary: the day-365 hazard rose from 1.22% (2004) to 2.33% (2006); 2006 starters' 180-day survival is 79.5% vs 82.3% for 2004 starters."],
        ["What is at stake?", "$183.1M of fee revenue at risk in the next 12 months across 2.39M active subscribers; 726,921 expected stops."],
        ["What happens in 2007?", "Central case: 767,420 stops, $1.10B revenue, base falls to 2.28M (-111,227). Pessimistic: 2.11M."],
        ["Whom to protect first?", "The Protect now group: 610,881 high-risk, high-value subscribers holding $74.8M (41%) of revenue at risk."],
    ], [5.0, 12.0], font_size=8.5, bold_first_col=True)
    page_break(doc)

    # ================================================================ 2
    h(doc, "2. Literature and Methodology Review", 1)
    h(doc, "2.1 Why survival analysis", 2)
    para(doc, "Survival analysis studies the time until an event, here a subscriber stopping. Unlike a churn rate, it uses every "
              "subscriber, including those still active (right-censored: we know only that they lasted at least until 28 December "
              "2006), and it describes risk as a function of tenure, which is how contracts, offers and credit checks actually work. "
              "The two reference sets supplied with the project frame the business questions (Reference 1: how long customers last "
              "and which factors matter) and the statistical toolkit (Reference 2: Kaplan-Meier, Cox and parametric models, competing "
              "risks, test design).")
    h(doc, "2.2 Left truncation: the critical correction", 2)
    para(doc, "Subscribers who started before 2004 are only in the data because they survived to 2004; anyone who stopped earlier "
              "is missing. Treating them as observed from day 0 makes the population look healthier than it is. The correction "
              "lets each subscriber enter the risk set only at the tenure they had on 1 January 2004 (delayed entry), so the risk "
              "set at tenure t contains subscribers with entry <= t <= exit. Every survival number in this solution uses this "
              "correction; the naive version is kept only on the Method page to show the size of the bias.")
    h(doc, "2.3 Techniques applied", 2)
    tcap(doc, "Survival techniques applied, with where they appear")
    table(doc, ["Method", "What it estimates", "Where"], [
        ["Life table / daily hazard", "Stops / subscribers at risk on each tenure day, with binomial 95% CI", "Model (Survival Curve), NB03-04, report p4"],
        ["Kaplan-Meier with delayed entry", "Survival S(t), Greenwood log-log 95% CI, median tenure", "Model, NB03, custom visual, p1, p3, p5"],
        ["Nelson-Aalen", "Cumulative hazard H(t)", "Model, custom visual (H view), p3"],
        ["Restricted mean survival (RMST)", "Expected customer-days within a horizon (302.6 days in year 1)", "Model, NB03, NB10, p9"],
        ["Log-rank, stratified (Mantel-Haenszel)", "Whether segment curves differ; channel within market", "NB05, custom visual, p5"],
        ["Competing risks (Aalen-Johansen)", "Cumulative incidence by stop reason; cause-specific hazards", "Model, NB06, p7"],
        ["Piecewise-exponential Poisson GLM (Cox-equivalent)", "Adjusted hazard ratios with left truncation", "NB07, p10, p6"],
        ["Probit / logit dose-response", "Fee level vs one-year stop probability", "NB07"],
        ["Parametric fits (exponential, Weibull, log-normal, log-logistic)", "Whole-curve and tail models; extrapolation beyond 3 years", "NB08, p10"],
        ["Calendar-window hazards and back-test", "Trend in risk; forecast calibration on 2006", "NB09, p8, p11"],
        ["Conditional survival", "Outlook for customers already at tenure d", "NB10, model"],
        ["Survival-based forecasting", "2007 stops, base and revenue by scenario", "NB11, p11"],
        ["Subscriber risk scoring", "12-month stop probability, risk and value tiers", "NB12, p11"],
        ["Group-sequential, non-inferiority and cluster designs", "Retention test sizes and stopping boundaries", "NB12, model, p12"],
    ], [5.0, 7.0, 5.0], font_size=8)
    h(doc, "2.4 Analytics techniques catalogue: delivery status", 2)
    cat = plan_rows(r"T\d\d")
    status = {"T33": "Deferred (no in-life event data)"}
    tcap(doc, "Techniques catalogue from the plan (T01-T33) and delivery status")
    table(doc, ["ID", "Technique", "Tool", "Priority", "Status"],
          [[r[0], r[1], r[4], r[5], status.get(r[0], "Delivered")] for r in cat], [1.1, 8.4, 1.8, 1.8, 3.9], font_size=7.5)
    h(doc, "2.5 Validation standard", 2)
    para(doc, "Every DAX measure was re-computed independently in Python from the raw extract (data\\raw), using the same business "
              "rules, and compared with values extracted from the live model. The standard is a relative difference of at most "
              "1e-9. Result: 131 of 131 measures and 28,713 of 28,713 checks pass; all 18 table totals reconcile; an independent "
              "Kaplan-Meier (lifelines) agrees to 1.3e-15. Five defects were found and fixed along the way (Appendix F).")
    page_break(doc)

    # ================================================================ 3
    h(doc, "3. Architecture and Data Model", 1)
    h(doc, "3.1 Solution architecture", 2)
    figure(doc, IMG / "architecture.png", "Solution architecture and data flow")
    h(doc, "3.2 Schema and relationships", 2)
    figure(doc, IMG / "schema.png", "Semantic model relationship diagram (from relationships.tmdl)", 16.5)
    tcap(doc, "Relationships (parsed from relationships.tmdl)")
    table(doc, ["From (many)", "To (one)", "Cross-filter", "Active"],
          [[r.from_col, r.to_col, r.cross_filter, "Yes" if r.active else "No (USERELATIONSHIP)"] for r in rels],
          [6.0, 5.6, 2.4, 3.0], font_size=7.5)
    h(doc, "3.3 Tables and Power Query lineage", 2)
    para(doc, f"The model holds {len(tables)} tables, {n_cols} columns and {len(measures)} measures. Lineage below is read from each "
              "table's partition source in the saved TMDL.")
    tcap(doc, "Tables, purpose and data lineage")
    table(doc, ["Table", "Purpose", "Lineage (partition source)"],
          [[t.name, (t.description or "-")[:160], lineage(t.partitions[0]) if t.partitions else "-"] for t in tables],
          [3.6, 7.6, 5.8], font_size=7.5)
    h(doc, "3.4 Parameters", 2)
    tcap(doc, "Power Query parameters")
    table(doc, ["Parameter", "Value", "Purpose"], [[p.name, p.value, p.description] for p in params], [3.0, 7.0, 7.0], font_size=8)
    h(doc, "3.5 Design decisions that shape the model", 2)
    bullets(doc, [
        "**Exact aggregated survival layer** instead of row sampling: Survival Input (window x segment x tenure day) and Survival Curve (life table by Compare By group) keep every number exact at 5M-record scale (D2, D9).",
        "**Running totals precomputed** (cumulative hazard, Greenwood sum, cumulative incidence), so daily curves render in under half a second (D10).",
        "**Python outputs as the source** for survival and analytics tables through the DataFolder parameter (D12): refresh in seconds, and the same numbers the notebooks validated.",
        "**Compare By and Survival Window** are disconnected selectors for curve measures; Market, Channel and other dimensions filter the base, value and risk measures. Each report page states which slicers affect which visuals.",
        "**Custom visual sample**: the custom survival visual takes one row per subscriber and has no weight input, so it reads a stratified 2% sample (101,355 subscribers) related to every dimension (D15).",
    ])
    page_break(doc)

    # ================================================================ 4
    h(doc, "4. Report Walkthrough", 1)
    para(doc, "The leadership report has 13 pages, a drill-through and a glossary. Each page answers one management question, stated "
              "in its red header band. Figures below are screenshots of the delivered report in Power BI Desktop (all filters "
              "at their defaults). Numbers quoted are for the full population.")
    pages = [
        ("Executive Summary", "Is the base healthy, and where should leadership focus?",
         ["KPI row: 2,390,793 active, $93.7M monthly fee run-rate, 69.5% one-year survival, median 576 days, $183.1M revenue at risk, 767,420 forecast stops in 2007.",
          "Custom survival visual by market: Smallville keeps customers more than twice as long as Gotham (median 1,143 vs 445 days in the sample; exact 1,150 vs 448).",
          "Active base trend: growth to early 2006, then contraction. Verdict table summarises what the analysis proved."],
         "The base is shrinking and Gotham carries the most revenue at risk ($100M). Start the conversation here, then go to Hazard (when) and Forecast and Risk (how much)."),
        ("Base Dynamics", "Are we losing customers faster than we win them?",
         ["Starts vs stops by month: stops have exceeded starts every month since early 2006.",
          "Net adds turned negative in 2006 (-352,893); stop mix is about 70% voluntary, 30% involuntary."],
         "The decline is driven by both weaker acquisition and higher stops; neither alone explains it."),
        ("Survival Curves", "How long do customers last, by segment?",
         ["Four custom survival visuals: survival by market and channel, cumulative churn by rate plan, cumulative hazard by start year; each with 95% bands, numbers at risk and the log-rank test.",
          "Slicers filter the curves; the KPI row gives exact milestones (90.1% at 90 days, 69.5% at 1 year, 43.0% at 2 years)."],
         "Use this page to compare any segment combination interactively. The log-rank p < 0.001 confirms differences are real, not noise."),
        ("Hazard and Anniversary Risk", "When is the risk of stopping highest?",
         ["Daily hazard over three years with 95% CI: a sharp spike at day 365 and a smaller one at day 730.",
          "Anniversary zoom (days 335-395) and stop rates by tenure band and market."],
         "The contract anniversary is the single most important retention window: act before day 365, not after."),
        ("Markets and Channels", "Where and through which channel do we keep customers longest?",
         ["Exact survival curves by market and channel; segment scorecard with one-year survival and median tenure gaps vs all subscribers.",
          "Hazard ratio vs all segments by market and channel, and the Python hazard-ratio heatmap by tenure band."],
         "Store-acquired and Smallville customers last longest; Gotham Chain is the weakest combination (44.0% one-year survival). Steer acquisition spend accordingly."),
        ("Price and Rate Plan", "Does what customers pay change how long they stay?",
         ["At the anniversary, stoppers pay $35.94 a month vs $38.40 for those who stay (gap -$2.46, 95% CI -$2.56 to -$2.36).",
          "Survival by rate plan and fee band; adjusted hazard ratios by fee band (Under $30 is 25% riskier than $30-$39)."],
         "Price is not the main reason customers leave at the anniversary; broad discounts would give money to customers who would stay anyway."),
        ("Stop Reasons", "Why do customers leave, and when?",
         ["Cumulative incidence by reason (voluntary, involuntary, migration) and cause-specific daily hazards.",
          "Voluntary share by tenure band: involuntary stops dominate days 91-180 (credit), voluntary stops the anniversary."],
         "Two different problems need two different responses: credit management early in life, retention offers at the anniversary."),
        ("Cohorts and Trends", "Is retention getting better or worse?",
         ["2006 vs 2005: starts -49.2%, stops +15.3%, net growth -12.9%.",
          "Survival by calendar window and by start year; Python 365-day hazard series and window hazards by tenure band."],
         "Anniversary risk nearly doubled from 2004 to 2006 and newer cohorts start weaker. The trend is moving the wrong way."),
        ("Customer Value", "What is the base worth and where is value concentrated?",
         ["A new subscriber is expected to stay 302.6 days in year one; revenue per start and year-two revenue by segment at the selected horizon and discount rate.",
          "Expected revenue and revenue at risk by value tier; Python Pareto (top 20% of segments = 62% of year-two revenue) and monetisation frontier."],
         "Value is concentrated: a small set of segments justifies most acquisition and retention spend."),
        ("Survival Drivers", "What drives survival once everything else is held equal?",
         ["Adjusted hazard ratios (market, channel, fee band, cohort) and the Python forest plot with 95% CIs; parametric fits.",
          "Hypothesis verdicts with full evidence."],
         "After adjustment, market and channel remain the strongest levers; the effects are not artefacts of mix."),
        ("Forecast and Risk", "How many customers and how much revenue will we lose next year?",
         ["2007 forecast: central 767,420 stops and a 2.28M base; pessimistic 2.11M; optimistic 2.86M (needs 2005-level starts).",
          "Revenue at risk by risk tier, risk x value matrix and the Protect now list by segment; Python back-test calibration (AUC 0.63)."],
         "Plan 2007 on the central-to-pessimistic range and fund retention from the Protect now list first."),
        ("Retention Test Planner", "How big and how long must a retention test be?",
         ["What-if target hazard ratio and follow-up: control and treatment stop probability, stops and subscribers needed.",
          "Pre-computed sizes for the main target populations and O'Brien-Fleming boundaries for three interim looks."],
         "Every retention offer should be tested before roll-out; this page sizes the test in seconds."),
        ("Method and Data Quality", "Can we trust these numbers?",
         ["Corrected vs naive survival and hazard: the naive method overstates retention.",
          "Data-quality register (182 records excluded), validation record (131/131 measures) and Python hazard precision chart."],
         "The numbers are bias-corrected and independently verified; this page is the audit trail."),
        ("Segment Detail", "Everything about one market (drill-through)",
         ["Right-click any market and drill through: KPIs, survival by channel (custom visual), stop rate by tenure band, starts and stops, risk tiers."],
         "Use for market reviews with country or regional leads."),
        ("Glossary", "What do the terms mean?",
         ["Plain-language definitions of every statistical term used in the report."],
         "Share with anyone new to the report."),
    ]
    for i, (name, q, shows, interp) in enumerate(pages, 1):
        src = IMG / "report" / f"{name}.png"
        dst = IMG / "report_cropped" / f"{i:02d}_{name.replace(' ', '_')}.png"
        if src.exists():
            crop_report(src, dst)
        h(doc, f"4.{i} {name}", 2)
        para(doc, f"**Question:** {q}")
        if dst.exists():
            figure(doc, dst, f"Report page: {name}")
        bullets(doc, shows)
        callout(doc, "Board interpretation", interp)
        if i % 1 == 0 and i < len(pages):
            page_break(doc)
    page_break(doc)

    # ================================================================ 5
    h(doc, "5. Python Analytics and Hypotheses", 1)
    para(doc, "Thirteen notebooks in _PythonNotebook implement the techniques catalogue on the raw extract (data\\raw) and export "
              "the validated outputs that the Power BI model loads. Each notebook is executed end to end; source lives in nbsrc as "
              "jupytext percent files. Key results below are read from outputs\\key_results.json.")
    h(doc, "5.1 Notebook summary", 2)
    tcap(doc, "Notebooks, purpose and key result")
    nb = [
        ["01", "Data preparation", "Apply the business rules; reconcile to SQL", "5,067,853 subscribers; 182 excluded; reconciled"],
        ["02", "Observation window, left truncation", "Corrected vs naive survival", "1-year survival 69.5% vs 79.2% naive; 39.6% left-truncated"],
        ["03", "Life table, Kaplan-Meier", "Survival milestones, RMST", "S(365) 69.5%, S(730) 43.0%, median 576 days, RMST(365) 302.6"],
        ["04", "Hazard profile, anniversary", "Daily hazard and spikes", "Day-365 hazard 1.98% (9.0x lift); 21 significant spikes"],
        ["05", "Markets, channels, rate plans", "Segment KM, log-rank", "1-year survival range 21.0 pts across markets"],
        ["06", "Stop reasons, competing risks", "CIF, cause-specific hazards", "3-year CIF: voluntary 46.8%, involuntary 22.7%"],
        ["07", "Survival drivers, fee, Cox", "Adjusted hazard ratios, fee gap", "Gotham HR 1.20, Smallville 0.56, Store 0.62"],
        ["08", "Parametric models, tail", "Distribution fits, extrapolation", "Weibull best for whole curve and tail"],
        ["09", "Cohorts, trends, back-test", "Window hazards, forecast calibration", "Trailing survival under-predicted 2006 stops by 9.8%"],
        ["10", "Conditional survival, value", "Expected revenue, Pareto", "Top 20% of segments = 62% of year-two revenue"],
        ["11", "Forecast stops, base, revenue", "2007 scenarios", "Central 767,420 stops; base 2.28M"],
        ["12", "Risk scores, test design", "Subscriber scores, test sizes", "726,921 expected stops; $183.1M at risk; AUC 0.63"],
        ["13", "Consolidated exports", "Model-ready outputs, verdicts", "Parquet and CSV for Power BI; H1-H10 verdicts"],
    ]
    table(doc, ["NB", "Notebook", "Purpose", "Key result"], nb, [1.0, 4.4, 4.8, 6.8], font_size=8)
    h(doc, "5.2 Core findings with figures", 2)
    figs = [
        ("02_corrected_vs_naive_survival", "Corrected vs naive survival (Notebook 02): ignoring left truncation overstates one-year survival by 9.6 points."),
        ("03_survival_three_views", "Survival, cumulative churn and cumulative hazard for all subscribers (Notebook 03)."),
        ("04_daily_hazard", "Daily hazard with the first and second anniversary spikes (Notebook 04)."),
        ("05_km_market", "Kaplan-Meier survival by market with 95% CIs (Notebook 05)."),
        ("05_hazard_ratio_heatmap", "Hazard ratio vs all subscribers by segment and tenure band (Notebook 05)."),
        ("06_fate_stacked", "Fate of a new subscriber over tenure: active, voluntary, involuntary, migration (Notebook 06)."),
        ("07_fee_gap_by_tenure", "Fee gap between stoppers and those still active, by tenure, with 95% CIs (Notebook 07)."),
        ("07_hazard_ratio_forest", "Adjusted hazard ratios, piecewise-exponential model on 5.07M subscribers (Notebook 07)."),
        ("08_tail_model", "Weibull tail model for extrapolation beyond observed tenure (Notebook 08)."),
        ("09_cohort_survival", "Survival by start-year cohort (Notebook 09)."),
        ("10_conditional_survival_convergence", "Conditional survival: segments converge after the first year (Notebook 10)."),
        ("10_yr2_revenue_pareto", "Concentration of expected year-two revenue (Notebook 10)."),
        ("11_monthly_stop_forecast", "2007 monthly stop forecast by scenario (Notebook 11)."),
        ("12_risk_tier_mix", "Risk tier mix of the active base (Notebook 12)."),
        ("12_backtest_calibration", "Back-test calibration by risk decile (Notebook 12)."),
    ]
    for f, cap in figs:
        p = PYIMG / f"{f}.png"
        if p.exists():
            figure(doc, p, cap, 15.0)
    h(doc, "5.3 Hypothesis verdicts, evidence and caveats", 2)
    tcap(doc, "Hypothesis evidence and caveats")
    table(doc, ["ID", "Verdict", "Evidence", "Caveat"],
          [[v["hypothesis_id"], v["verdict"], v["evidence"], v["caveat"]] for v in verdicts], [1.0, 2.2, 8.6, 5.2], font_size=7.5)
    h(doc, "5.4 Data caveats", 2)
    bullets(doc, [
        "Observation covers stops from 1 January 2004 to 28 December 2006 only; tenures beyond about 3 years for new cohorts rely on pre-2004 starters (left-truncated) or the Weibull tail model.",
        "182 records are excluded (181 missing start date, 1 stop before start) and listed in the DQ Exclusions table.",
        "The data are observational: channel and market effects may partly reflect customer type, not the channel itself. Hazard ratios are adjusted for the measured factors only.",
        "Effects are not proportional over tenure (for example, Mail and Chain are riskier early, Dealer at the anniversary); single hazard ratios are averages.",
        "The 2006 back-test shows trailing survival under-predicts stops by about 10%; the central forecast should be read as optimistic about retention.",
        "The risk score has moderate discrimination (AUC 0.63): good for ranking groups and planning, not for individual decisions.",
        "The custom survival visual uses a 2% stratified sample; 85 sample rows (0.08%) with zero time at risk are excluded by the visual. Exact measures carry all reported numbers.",
    ])
    page_break(doc)

    # ================================================================ 6
    h(doc, "6. Strategic Recommendations and Playbook", 1)
    h(doc, "6.1 Recommendations", 2)
    recs = [
        ("Run an anniversary save programme.", "Day-365 hazard is 9x the baseline and mostly voluntary; anniversary risk doubled 2004-2006. Contact customers from day 330, before the contract ends, with renewal offers targeted by value tier."),
        ("Separate credit risk from churn.", "Involuntary stops are 30% of stops and peak in days 91-180 (half by day 242). Tighten credit checks at acquisition in risky channels and add early payment reminders; do not use retention offers for this group."),
        ("Protect the high-value, high-risk base first.", "The Protect now group (610,881 subscribers, mean 12-month stop probability 46%) holds $74.8M, 41% of revenue at risk. Prioritise it for proactive contact."),
        ("Rebalance acquisition toward durable segments.", "Store (HR 0.62) and Smallville (HR 0.56) customers last longest; Gotham Chain keeps only 44% for a year. A Smallville Store start is worth $967 over three years vs $486 for Gotham Chain."),
        ("Avoid broad price cuts.", "Customers who leave at the anniversary pay less than those who stay ($35.94 vs $38.40). The cheapest fee band (Under $30) is the riskiest (HR 1.25). Use targeted, value-based offers instead."),
        ("Plan 2007 on the central-to-pessimistic range.", "Base of 2.11M to 2.28M and 767,000 to 801,000 stops, unless starts recover to 2005 levels. Back-testing says the central case is, if anything, optimistic."),
        ("Prove every intervention with a test.", "Use the Retention Test Planner: an anniversary offer aiming for 15% fewer stops needs about 10,000 customers at day 330; three interim looks with O'Brien-Fleming boundaries allow early stopping."),
    ]
    for i, (t, d) in enumerate(recs, 1):
        para(doc, f"**R{i}. {t}** {d}")
    h(doc, "6.2 Operational action plan", 2)
    tcap(doc, "Action plan: owner, trigger, KPI and report evidence")
    table(doc, ["#", "Action", "Target", "Trigger / timing", "Owner", "KPI", "Evidence"], [
        ["R1", "Anniversary renewal contact and offer", "Active at day 330-360", "Weekly list, from day 330", "Retention", "Day 360-390 hazard; save rate", "p4, p11"],
        ["R2", "Credit check and payment reminders", "New starts via Chain and Mail", "At acquisition; days 60-180", "Credit / Collections", "Involuntary CIF at day 180", "p7"],
        ["R3", "Proactive care for Protect now list", "610,881 subscribers", "Monthly refresh of scores", "CRM", "Revenue at risk; tier migration", "p11, drill-through"],
        ["R4", "Shift acquisition budget", "Store and Smallville", "Quarterly budget cycle", "Marketing", "One-year survival of new cohorts", "p5, p9"],
        ["R5", "Value-based offer rules", "High and mid value tiers", "At renewal", "Pricing", "Revenue per start; fee gap", "p6, p9"],
        ["R6", "2007 plan range", "Whole base", "Annual plan; quarterly re-forecast", "Finance", "Forecast vs actual stops", "p11"],
        ["R7", "Test-before-roll-out policy", "Each new offer", "Before launch", "Analytics", "Hazard ratio achieved", "p12"],
    ], [0.8, 3.6, 2.6, 2.6, 2.1, 2.9, 2.4], font_size=7.5)
    h(doc, "6.3 How leadership uses the report each month", 2)
    bullets(doc, [
        "**Executive Summary**: is the base still shrinking; has revenue at risk moved?",
        "**Hazard and Cohorts**: is anniversary risk still rising; are new cohorts weaker?",
        "**Forecast and Risk**: is the year tracking the central or the pessimistic case; how big is the Protect now list?",
        "**Retention Test Planner**: which tests are running, and are they sized to give an answer?",
    ])
    page_break(doc)

    # ================================================================ 7
    h(doc, "7. Operations and Maintenance", 1)
    h(doc, "7.1 Refresh cadence", 2)
    tcap(doc, "Refresh and maintenance tasks")
    table(doc, ["Task", "How", "When"], [
        ["Refresh subscriber data", "Refresh Subscribers, Date and DQ Exclusions in Power BI (SQL native queries; click Run on the native-query prompt).", "On each data load"],
        ["Refresh survival and analytics tables", "Run the notebooks (python run_notebooks.py in _PythonNotebook), then refresh the Parquet/CSV tables in Power BI.", "Monthly, or after each data load"],
        ["Re-validate measures", "python _DaxValidation\\extract_reference.py, then run 00_dax_validation.ipynb; check results\\summary.md shows 100% pass.", "After any measure or data change"],
        ["Regenerate the report", "Close Power BI Desktop without saving; python _staging\\build_report.py; powerbi-report-author validate SurvBIDashboard.Report; reopen the .pbip.", "After any report change"],
        ["Rebuild this documentation", "python _doc\\build\\build_master_doc.py; powershell -File _doc\\build\\word_finalise.ps1.", "After model or report changes"],
    ], [4.0, 10.0, 3.0], font_size=8)
    h(doc, "7.2 Notebook execution protocol", 2)
    bullets(doc, [
        "Use the project virtual environment (.venv, Python 3.12; requirements in _PythonNotebook\\requirements.txt).",
        "Edit notebook logic in nbsrc\\*.py (jupytext percent format), never in the .ipynb; run_notebooks.py rebuilds and executes all 13 in order (about 30 minutes).",
        "Outputs are written to _PythonNotebook\\outputs (analytics) and outputs\\model (survival tables for Power BI); figures to images\\.",
        "A notebook run is accepted only if it executes without errors and the reconciliation checks in Notebooks 01 and 13 pass.",
    ])
    h(doc, "7.3 TMDL change management", 2)
    bullets(doc, [
        "Back up SurvBIDashboard.SemanticModel\\definition and SurvBIDashboard.Report to _backup\\ (dated folder) before any change.",
        "Make model changes either in Power BI Desktop (then save immediately) or in TMDL with Desktop closed; never both at once.",
        "Every new or changed measure needs a description, a format string and a numbered display folder, and must be added to the Python engine (_DaxValidation\\dax_engine.py) and re-validated.",
        "Power BI Desktop marks the project as changed on every open; when regenerating the report from script, close Desktop without saving first.",
        "Model-logic changes require approval from the model owner; log them in the decisions register (Appendix F).",
    ])
    h(doc, "7.4 Known limitations", 2)
    bullets(doc, [
        "The custom survival visual has no weight input; it uses the 2% sample. If a weight role is added, switch it to Survival Visual Feed (already in the model).",
        "The Survival Curves page loads more slowly than others: four custom visuals each read 101,355 rows.",
        "Survivor-fee measures are defined at a single tenure day, by design; the fee-gap chart shows days 300-430 for speed.",
        "In-life events (T33) are not in the data; before-and-after analysis is deferred.",
    ])
    page_break(doc)

    # ================================================================ appendices
    h(doc, "Appendix A. Measure dictionary", 1)
    para(doc, f"All {len(measures)} measures, generated from tables\\_Measures.tmdl: display folder, format string, description and DAX.")
    byf = defaultdict(list)
    for m in measures:
        byf[m.folder or "(no folder)"].append(m)
    tcap(doc, "Measures by display folder")
    table(doc, ["Display folder", "Measures"], [[f, str(len(v))] for f, v in sorted(byf.items())], [12, 5], font_size=8.5)
    for f in sorted(byf):
        h(doc, f, 2)
        for m in byf[f]:
            p = para(doc, "", after=1)
            add_runs(p, m.name, bold=True, color=RED, size=9.5)
            meta = [f"Format: {m.format or 'General'}"] + (["Hidden"] if m.hidden else [])
            add_runs(p, "   " + "  |  ".join(meta), color=DARK, size=8)
            p.paragraph_format.keep_with_next = True
            if m.description:
                d = para(doc, m.description, size=8.5, after=1)
                d.paragraph_format.keep_with_next = True
            code(doc, m.expression)
    page_break(doc)

    h(doc, "Appendix B. Column dictionary", 1)
    para(doc, f"All {n_cols} columns by table, generated from the table TMDL files (type, visibility, sort-by column). Descriptions come from the model where present, otherwise from _doc\\build\\column_notes.py.")
    for t in tables:
        if t.name == "_Measures":
            continue
        h(doc, t.name, 2)
        if t.description:
            para(doc, t.description, size=8.5, color=DARK)
        table(doc, ["Column", "Type", "Hidden", "Sort by", "Description"],
              [[c.name, c.data_type or "calculated", "Yes" if c.hidden else "", c.sort_by,
                c.description or describe(t.name, c.name) or (("Calculated: " + c.expression[:80]) if c.expression else "")]
               for c in t.columns], [4.0, 1.8, 1.4, 2.8, 7.0], font_size=7.5)
    page_break(doc)

    h(doc, "Appendix C. File manifest", 1)
    para(doc, "Key project files (generated listing; data extracts, backups, the virtual environment and images summarised by count).")
    rows = []
    groups = [
        ("SurvBIDashboard.pbip", "Power BI project file"),
        ("SurvBIDashboard.SemanticModel/definition/*.tmdl", "Model definition (TMDL)"),
        ("SurvBIDashboard.SemanticModel/definition/tables/*.tmdl", "Table definitions"),
        ("SurvBIDashboard.Report/definition/report.json", "Report settings, theme registration"),
        ("SurvBIDashboard.Report/StaticResources/RegisteredResources/*", "Theme and embedded Python figures"),
        ("_staging/sql/*.sql", "SQL business rules (reference)"),
        ("_staging/*.py", "Model and report generators"),
        ("_DaxValidation/*.py", "DAX validation scripts"),
        ("_DaxValidation/queries/*", "Reference DAX queries"),
        ("_DaxValidation/results/*", "Validation results"),
        ("_PythonNotebook/*.ipynb", "Executed notebooks"),
        ("_PythonNotebook/nbsrc/*.py", "Notebook sources"),
        ("_PythonNotebook/src/survbi/*.py", "Python analytics package"),
        ("_PythonNotebook/outputs/*", "Analytics outputs"),
        ("_PythonNotebook/outputs/model/*", "Survival tables for Power BI"),
        ("_doc/*.docx", "Documentation"),
        ("_doc/build/*.py", "Documentation generators"),
    ]
    for pat, purpose in groups:
        files = sorted(p for p in ROOT.glob(pat) if p.is_file())
        for p in files:
            kb = p.stat().st_size / 1024
            rows.append([str(p.relative_to(ROOT)).replace("/", "\\"), purpose, f"{kb:,.0f} KB" if kb < 10240 else f"{kb/1024:,.1f} MB"])
    rows.append([r"_PythonNotebook\images\*.png", "Notebook figures", f"{len(list(PYIMG.glob('*.png')))} files"])
    rows.append([r"_doc\images\report\*.png", "Report page screenshots", f"{len(list((IMG / 'report').glob('*.png')))} files"])
    rows.append(["data\\", "Offline data extract (main data for Python)", "see data\\ manifest"])
    rows.append(["_backup\\", "Dated backups taken before each model or report change", f"{len([p for p in (ROOT / '_backup').iterdir()])} entries"])
    tcap(doc, "Project file manifest")
    table(doc, ["File", "Purpose", "Size"], rows, [9.6, 5.4, 2.0], font_size=7)
    h(doc, "Python outputs dictionary", 2)
    para(doc, "Fields of every analytics output, from _PythonNotebook\\outputs\\outputs_dictionary.csv.")
    od = read_csv(OUT / "outputs_dictionary.csv")
    tcap(doc, "Python outputs and their fields")
    table(doc, ["File", "Field", "Definition"], [[r["file"], r["field"], r["definition"]] for r in od], [4.6, 4.4, 8.0], font_size=7.5)
    page_break(doc)

    h(doc, "Appendix D. Glossary", 1)
    gl = [
        ("Survival S(t)", "Share of new subscribers still active t days after starting."),
        ("Hazard", "Chance that a subscriber at a given tenure stops on that day."),
        ("Cumulative hazard H(t)", "Running total of daily hazards (Nelson-Aalen)."),
        ("Kaplan-Meier", "Estimator of S(t) that uses every subscriber, including those still active."),
        ("Left truncation", "Subscribers enter the data only from the tenure they had on 1 Jan 2004; earlier stops are missing."),
        ("Right censoring", "Subscribers still active at 28 Dec 2006: we know only that they lasted at least that long."),
        ("Greenwood CI", "Standard confidence interval for Kaplan-Meier survival."),
        ("Median tenure", "Tenure by which half of new subscribers have stopped."),
        ("RMST", "Restricted mean survival time: expected days active within a horizon (area under S(t))."),
        ("Hazard ratio", "Risk of one group relative to a reference; 1.2 = 20% more likely to stop at any tenure."),
        ("Log-rank test", "Test of whether survival curves differ by more than chance."),
        ("Cumulative incidence", "Share of starters lost to a given stop reason by tenure t."),
        ("Conditional survival", "Chance of lasting another year given a subscriber has already reached tenure d."),
        ("Revenue at risk", "Fee revenue expected to be lost in the next 12 months given stop probabilities."),
        ("Risk tier / Protect now", "Active subscribers grouped by 12-month stop probability; Protect now = high risk and high value."),
        ("O'Brien-Fleming boundary", "Strict early-stopping threshold for interim looks in a group-sequential test."),
        ("Compare By", "Model table used to choose the group (market, channel, plan, ...) for survival-curve measures."),
        ("TMDL", "Text format of the Power BI semantic model definition."),
    ]
    tcap(doc, "Glossary of terms")
    table(doc, ["Term", "Meaning"], [list(g) for g in gl], [4.5, 12.5], font_size=8.5, bold_first_col=True)
    page_break(doc)

    h(doc, "Appendix E. Model statistics", 1)
    tcap(doc, "Counts by table (from TMDL)")
    table(doc, ["Table", "Columns", "Measures", "Hidden"],
          [[t.name, str(len(t.columns)), str(len(t.measures)), "Yes" if t.hidden else ""] for t in tables], [8, 3, 3, 3], font_size=8)
    page_break(doc)

    h(doc, "Appendix F. Living solution log", 1)
    h(doc, "F.1 Phase milestones", 2)
    ps = [list(r) for r in plan.PHASE_STATUS]
    for r in ps:
        r[1] = r[1].replace("(this document)", "(SurvivalSolution_Plan_v1.0.docx)")
        r[3] = re.sub(r"see (\d)", r"plan section \1", r[3]).replace("Appendix B", "plan Appendix B")
        if r[0] == "Phase 6":
            r[2], r[3] = "Complete", "This document and PDF"
    tcap(doc, "Phase status")
    table(doc, ["Phase", "Scope", "Status", "Notes"], ps, [2.0, 7.5, 2.5, 5.0], font_size=8)
    h(doc, "F.2 Decisions register", 2)
    dec = plan_rows(r"D\d+")
    tcap(doc, "Decisions D1-D15")
    table(doc, ["ID", "Decision", "Consequence"], sorted(dec, key=lambda r: int(r[0][1:])), [1.2, 7.4, 8.4], font_size=7.5)
    h(doc, "F.3 Defect log (DAX validation)", 2)
    defects = read_csv(ROOT / "_DaxValidation" / "defect_log.csv")
    tcap(doc, "Defects found and fixed")
    table(doc, ["ID", "Found in", "Object", "Root cause", "Fix", "Status"],
          [[d["id"], d["found_in"], d["object"], d["root_cause"], d["fix"], d["status"]] for d in defects],
          [1.2, 2.4, 3.2, 4.2, 4.0, 2.0], font_size=7)
    h(doc, "F.4 Plan document versions", 2)
    cl = [list(r) for r in plan.CHANGE_LOG]
    for r in cl:
        r[3] = "Superseded" if r[3] == "Current" else r[3]
    cl.append([VERSION, DATE, "Phase 6 delivered: master documentation (this document) with TMDL-generated dictionaries, report walkthrough, Python findings, playbook and operations guide; Word TOC and PDF.", "Superseded"])
    cl.append(["1.1", DATE, "Phase 7: hand-over status, links to HANDOVER.md and the decision-science report.", "Current"])
    tcap(doc, "Document change log")
    table(doc, ["Version", "Date", "Change", "Status"], cl, [1.6, 2.6, 10.6, 2.2], font_size=7.5)

    doc.save(OUTFILE)
    print(f"Saved {OUTFILE}")
    print(f"{len(tables)} tables, {n_cols} columns, {len(measures)} measures, {len(rels)} relationships documented")


if __name__ == "__main__":
    build()
