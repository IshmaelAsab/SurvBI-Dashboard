"""Phase 7: decision-science report for senior management (Word, then PDF via word_finalise.ps1).

Every report visual is cropped from a full-resolution screenshot of the delivered report, using the
visual's position in the PBIR definition, so each chart can be shown large.

Run:  .venv\\Scripts\\python.exe _doc\\build\\build_decision_report.py
Then: powershell -File _doc\\build\\word_finalise.ps1 -Docx _doc\\SurvivalSolution_Decision_Science_Report.docx
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from PIL import Image  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402

from build_master_doc import caption, figure, tcap  # noqa: E402
from docstyle import (DARK, RED, add_runs, bullets, callout, cover_band, h, header_footer,  # noqa: E402
                      new_document, page_break, para, table, toc)
from tmdl_parse import load_model  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "_staging"))
import build_report as br  # noqa: E402

DOC = ROOT / "_doc"
IMG = DOC / "images"
VIS = IMG / "visuals"
HI = IMG / "report_hi"
LO = IMG / "report"
OUTFILE = DOC / "SurvivalSolution_Decision_Science_Report.docx"
PROFILE = json.loads((Path(__file__).parent / "data_profile.json").read_text())
SKIP = {"textbox", "shape", "slicer", "actionButton"}


# ---------------------------------------------------------------- visual crops
def canvas_box(im):
    w = im.width
    row = [im.getpixel((x, 30)) for x in range(w)]
    reds = [x for x, p in enumerate(row) if p[0] > 200 and p[1] < 40 and p[2] < 40]
    x0, x1 = min(reds), max(reds) + 1
    return x0, (x1 - x0) / 1920.0


def crop_visuals(page, page_png: Path):
    im = Image.open(page_png).convert("RGB")
    x0, s = canvas_box(im)
    out, cards = [], []
    for v in page.visuals:
        vt = v["visual"]["visualType"]
        if vt in SKIP:
            continue
        p = v["position"]
        box = (p["x"], p["y"], p["x"] + p["width"], p["y"] + p["height"])
        if vt == "cardVisual":
            cards.append(box)
            continue
        out.append((v, box))
    crops = []
    pad = 6

    def save(box, name):
        l, t, r, b = box
        c = im.crop((int(x0 + l * s) - pad, int(t * s) - pad, int(x0 + r * s) + pad, int(b * s) + pad))
        path = VIS / f"{page.key}_{name}.png"
        c.save(path, optimize=True)
        return path

    if cards:
        band = (min(b[0] for b in cards), min(b[1] for b in cards), max(b[2] for b in cards), max(b[3] for b in cards))
        crops.append(("kpi", save(band, "kpi"), band))
    for i, (v, box) in enumerate(out, 1):
        crops.append((v, save(box, f"{i:02d}"), box))
    return crops


def title_of(v):
    try:
        return v["visual"]["visualContainerObjects"]["title"][0]["properties"]["text"]["expr"]["Literal"]["Value"].strip("'").replace("''", "'")
    except (KeyError, IndexError):
        return ""


# ---------------------------------------------------------------- model diagram (model-view style)
def model_cards_png(path, tables, rels):
    show = {
        "Date": (0.00, 0.62), "Stop Type": (0.00, 0.30), "Tenure": (0.00, 0.02),
        "Subscribers": (0.205, 0.55), "Subscriber Analytics": (0.205, 0.08),
        "Market": (0.41, 0.80), "Channel": (0.41, 0.63), "Rate Plan": (0.41, 0.46), "Fee Band": (0.41, 0.29),
        "Start Cohort": (0.41, 0.12),
        "Survival Input": (0.615, 0.52), "Survival Visual Sample": (0.615, 0.05),
        "Survival Window": (0.82, 0.80), "Compare By": (0.82, 0.58), "Survival Curve": (0.82, 0.05),
    }
    facts = {"Subscribers", "Subscriber Analytics", "Survival Input", "Survival Curve", "Survival Visual Sample"}
    tm = {t.name: t for t in tables}
    w, line_h, head_h, maxf = 0.175, 0.0215, 0.032, 12
    geo = {}
    fig, ax = plt.subplots(figsize=(13, 9.5), dpi=200)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1.0); ax.axis("off")
    for name, (x, y) in show.items():
        cols = [c.name for c in tm[name].columns if not c.hidden]
        extra = len(cols) - maxf
        cols = cols[:maxf] + ([f"+ {extra} more"] if extra > 0 else [])
        hgt = head_h + line_h * len(cols) + 0.008
        geo[name] = (x, y, w, hgt)
    for r in rels:
        a, b = r.from_col.split(".")[0].strip("'"), r.to_col.split(".")[0].strip("'")
        if a in geo and b in geo:
            ax_, ay, aw, ah = geo[a]; bx, by, bw, bh = geo[b]
            p1 = (ax_ + aw if ax_ < bx else ax_, ay + ah - head_h / 2)
            p2 = (bx if ax_ < bx else bx + bw, by + bh - head_h / 2)
            ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color="#E60000" if r.cross_filter == "both" else "#9AA5B1",
                    lw=1.2, ls="--" if not r.active else "-", zorder=1)
    for name, (x, y, ww, hgt) in geo.items():
        ec = "#E60000" if name in facts else "#4A4D4E"
        ax.add_patch(FancyBboxPatch((x, y), ww, hgt, boxstyle="round,pad=0.002,rounding_size=0.006", fc="white", ec=ec, lw=1.1, zorder=2))
        ax.add_patch(FancyBboxPatch((x, y + hgt - head_h), ww, head_h, boxstyle="round,pad=0.002,rounding_size=0.006",
                                    fc=ec, ec=ec, lw=0, zorder=3))
        ax.text(x + 0.008, y + hgt - head_h / 2, name, va="center", fontsize=8, color="white", fontweight="bold", zorder=4)
        cols = [c.name for c in tm[name].columns if not c.hidden]
        extra = len(cols) - maxf
        cols = cols[:maxf] + ([f"+ {extra} more"] if extra > 0 else [])
        for i, cn in enumerate(cols):
            ax.text(x + 0.01, y + hgt - head_h - (i + 0.75) * line_h, cn, fontsize=6.6, color="#25282B", zorder=4)
    ax.text(0, -0.03, "Fact tables (red headers) and dimensions (grey). Grey line: many-to-one, single direction; red line: 1:1 both "
            "directions; dashed: inactive (StopDate, used with USERELATIONSHIP). Visible columns shown; hidden keys omitted. "
            "Stand-alone tables (forecast, hazard ratios, verdicts, test design, parameters, _Measures) are not drawn.",
            fontsize=7.2, color="#4A4D4E", wrap=True)
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- narratives (what it shows / decision it informs)
N = {
    "p01": {
        "kpi": ("The six numbers leadership needs first: 2,390,793 active subscribers, $93.7M monthly fee run-rate, 69.5% of new "
                "subscribers still active after one year, median tenure 576 days, $183.1M revenue at risk over the next 12 months, "
                "and 767,420 stops forecast for 2007. The two sentences underneath are generated from the measures, so they update with the data.",
                "Sets the size of the problem: roughly one customer in three is lost in the first year, and almost a fifth of annual fee revenue is at risk."),
        1: ("Kaplan-Meier survival by market from the custom visual, corrected for left truncation, with 95% bands, median markers, "
            "numbers at risk and a log-rank test (p < 0.001). Half of Gotham customers are gone by about day 445; Smallville keeps half for more than 1,100 days.",
            "Where to concentrate retention and where acquisition buys durable customers: Gotham needs the most retention effort; Smallville customers are worth more per start."),
        2: ("Active base at each month end. It grew from about 2.0M to 2.74M by early 2006, then fell to 2.39M by December 2006.",
            "Confirms the turn: the business moved from growth to contraction in 2006, which is why retention now matters as much as acquisition."),
        3: ("The ten hypotheses tested in the Python notebooks and their verdicts: seven Supported, three Partly Supported, none rejected.",
            "Gives leadership confidence that the drivers on the following pages are tested findings, not opinions."),
        4: ("Fee revenue expected to be lost in the next 12 months, by market: Gotham $100M, Metropolis $57M, Smallville $26M.",
            "Allocate retention budget roughly in proportion to revenue at risk: more than half belongs in Gotham."),
    },
    "p02": {
        "kpi": ("Starts, stops, net adds, the stop-to-start ratio, the voluntary share of stops and the active base, for the selected market, channel, plan and year.",
                "Quick health check by segment: a stop-to-start ratio above 1 means the segment is shrinking."),
        1: ("Starts (blue) and stops (red) every month, 2004-2006. Starts peaked in 2005; from early 2006 stops exceed starts every month.",
            "Shows that the contraction comes from both sides: acquisition fell sharply and stops kept rising. Both need a plan."),
        2: ("Net adds (starts minus stops) by month: positive through 2005, negative throughout 2006 (-352,893 for the year).",
            "Tracks whether actions are turning the base back to growth; the line must cross zero for the base to stop shrinking."),
        3: ("Stops by year split by stop type. Voluntary stops (customer choice) dominate; involuntary (credit) stops are about 30%.",
            "Different causes need different owners: retention for voluntary stops, credit and collections for involuntary ones."),
        4: ("Active base at each year end by market. Gotham is the largest market and fell most in 2006.",
            "Market-level targets for 2007 should start from these year-end bases."),
    },
    "p03": {
        "kpi": ("Exact milestones for all subscribers from the life table: 90.1% active at 90 days, 69.5% at 1 year, 43.0% at 2 years, 30.1% at 3 years; median 576 days. The first card counts the subscribers behind the interactive curves.",
                "The reference points against which any segment on this page can be compared."),
        1: ("Survival by market from the custom survival visual (Kaplan-Meier with delayed entry, 95% bands, numbers at risk, log-rank test).",
            "Interactive: combine the slicers (market, channel, plan, cohort) to see any segment's curve in seconds."),
        2: ("Survival by acquisition channel. Store customers stay longest (median about 1,000 days); Chain, Dealer and Mail cluster lower.",
            "Supports shifting acquisition toward channels that bring customers who stay."),
        3: ("Cumulative churn (1 - S(t)) by rate plan: the share of starters lost by each tenure. Top-plan customers are lost slightly faster.",
            "Plan design and migration offers: higher plans are not automatically stickier."),
        4: ("Cumulative hazard (Nelson-Aalen) by start year for 2004-2006 starters. Steeper lines mean faster loss; the 2006 cohort starts steepest.",
            "Early warning that newer customers are weaker, so acquisition quality needs attention, not only volume."),
    },
    "p04": {
        "kpi": ("Stop rate per 1,000 subscriber-days, stops, exposure, the half-life at a constant hazard (696 days) and the equivalent daily hazard (0.100%).",
                "Converts survival into rates finance can plan with."),
        1: ("Daily chance of stopping at each tenure day over three years, with 95% confidence limits. A sharp spike at day 365 (1.98%, against 0.60% the day before) and a smaller one at day 730.",
            "The single most important timing fact in the report: retention activity must happen before the first contract anniversary."),
        2: ("Zoom on days 335-395. Risk rises in the week before day 365, peaks on the anniversary and decays over about three weeks.",
            "Sets the contact window: from about day 330, finishing before day 360."),
        3: ("Daily hazard by market. All markets spike at the anniversary; Gotham's spike is the highest.",
            "Anniversary programmes should run in every market, with the most capacity in Gotham."),
        4: ("Stops per 1,000 subscriber-days by tenure band and market (exact, follows the slicers). Gotham is highest in every band; the 1-2 year band (which contains the anniversary) is the riskiest.",
            "Benchmarks for market-level retention targets by tenure band."),
    },
    "p05": {
        1: ("Exact survival by market from the life table (monthly steps, three years). Smallville 85.5% at one year, Metropolis 68.7%, Gotham 64.5%.",
            "Market strategy: protect Gotham's large base, grow in Smallville where customers last."),
        2: ("Exact survival by acquisition channel. Store leads at every tenure; Dealer drops sharply at the anniversary.",
            "Channel mix and channel-specific retention: Dealer customers need the anniversary offer most."),
        3: ("Segment scorecard: one-year survival and median tenure for every market, channel and market x channel, with the gap to all subscribers. Gotham Chain keeps only 44.0% for a year (-25.5 points against all subscribers).",
            "Ranks segments for acquisition spend and retention priority."),
        4: ("Hazard ratio of each market x channel against all segments (1.0 = average stop rate).",
            "Shows which combinations are above average risk and should be acquired more selectively."),
        5: ("Python (Notebook 05): hazard ratio by tenure band for each segment; red = riskier. Effects change with tenure: Mail and Chain are risky early, Dealer at the anniversary.",
            "Timing of interventions differs by channel: early-life onboarding for Mail and Chain, renewal offers for Dealer."),
    },
    "p06": {
        "kpi": ("Average monthly fee for all subscribers ($39.29), and at the first anniversary: stoppers pay $35.94 against $38.40 for those who stay (gap -$2.46, 95% CI -$2.56 to -$2.36).",
                "Customers who leave at the anniversary are not the high payers, so a broad price cut is not the fix."),
        1: ("Average fee of subscribers who stop vs those still active, by tenure day. Early stoppers pay more; from about day 340 stoppers pay less.",
            "Separates two groups: high-fee early leavers (bill shock, onboarding) and low-fee anniversary leavers (value-seekers)."),
        2: ("Fee gap with its 95% confidence band around the first anniversary. The gap turns negative around day 345 and stays below zero through the anniversary.",
            "Statistical evidence for not discounting at renewal across the board."),
        3: ("Exact survival by rate plan. Bottom and Middle are similar; Top loses customers fastest in the first year.",
            "Review Top-plan value proposition before pushing upgrades."),
        4: ("Exact survival by fee band. The cheapest band (Under $30) loses customers fastest.",
            "Low-fee customers are the least loyal; aim offers at value, not at the lowest price point."),
        5: ("Adjusted hazard ratio by fee band against $30-$39, holding market, channel and cohort constant (Notebook 07). Under $30 is 25% riskier; higher bands 8-12% riskier.",
            "The $30-$39 band is the most durable price point."),
    },
    "p07": {
        "kpi": ("Stops by reason, 2004-2006: 1,871,096 voluntary, 790,457 involuntary, 15,507 migration; voluntary share 69.9%.",
                "Two problems of different sizes and owners."),
        1: ("Cumulative incidence: the share of new subscribers lost to each reason by tenure. After three years about 47% have stopped voluntarily and 23% involuntarily.",
            "Sizes the prize for each type of intervention."),
        2: ("Daily hazard by reason. Voluntary stops spike at the anniversary; involuntary stops build earlier, in months 3 to 8.",
            "Different timing: credit management in months 3-8, retention offers at the anniversary."),
        3: ("Voluntary share of stops by tenure band. Involuntary stops dominate days 91-180 (only 19% voluntary); voluntary stops dominate after the first year.",
            "Do not spend retention offers on customers who are about to be cut off for non-payment."),
        4: ("Stops by market and reason. Gotham has the most stops of both kinds.",
            "Credit policy review should start in Gotham."),
        5: ("Python (Notebook 06): cumulative incidence by market for voluntary and involuntary stops. Smallville's involuntary rate (11%) is less than half of Gotham's (25%).",
            "Credit risk is a market issue as much as a customer issue."),
    },
    "p08": {
        "kpi": ("2006 against 2005: starts -49.2%, stops +15.3%, net growth -12.9%.",
                "Both acquisition and retention deteriorated in the same year."),
        1: ("Survival by calendar window: curves estimated only from stops observed in 2004, 2005 or 2006. The 2006 curve is lowest after the first year.",
            "Retention is getting worse, not better; the 2007 plan should not assume 2004-2005 survival."),
        2: ("Survival by start year. Pre-2004 cohorts enter the data late and start at the tenure they had in 2004; the 2006 cohort starts weakest.",
            "Newer customers are weaker: review what changed in 2006 acquisition (offers, channels, credit checks)."),
        3: ("Starts and stops by year: starts 1.11M, 1.29M, 0.66M; stops 0.79M, 0.87M, 1.01M.",
            "The scale of the gap leadership needs to close in 2007."),
        4: ("Python (Notebook 04): the day-365 hazard by anniversary month. It rose from about 1.2% in 2004 to over 2.3% in 2006.",
            "The anniversary problem is growing; act now rather than wait for it to stabilise."),
        5: ("Python (Notebook 09): hazard by tenure band estimated separately from each year's stops. The anniversary band (360-390 days) rose most.",
            "Confirms that the deterioration is concentrated at the anniversary."),
    },
    "p09": {
        "kpi": ("Value of a new subscriber at the selected horizon: 302.6 expected days in year 1 (RMST), expected and discounted revenue per start, year-two revenue; and for the active base, $941M expected revenue and $183M at risk over 12 months.",
                "Sets how much it is worth paying to acquire or keep a customer."),
        1: ("Value of a new subscriber by market, channel and plan at the selected horizon and discount rate.",
            "Acquisition budgets and payback: pay more for segments with higher revenue per start."),
        2: ("Expected revenue and revenue at risk by value tier for the active base, next 12 months. High-fee customers hold $440M expected and $90M at risk.",
            "Protect high-fee customers first: half of revenue at risk sits in one third of the base."),
        3: ("Python (Notebook 10): concentration of expected year-two revenue across segments. The top 20% of segments produce 62% of it; 13 segments produce 80%.",
            "Focus: a small set of segments justifies most of the spend."),
        4: ("Python (Notebook 10): monetisation frontier. Each bubble is a market x channel segment by fee and one-year retention; up and right is best.",
            "Shows which segments combine high fees with high retention (grow) and which have neither (fix or deprioritise)."),
        5: ("Python (Notebook 10): three-year discounted revenue per new customer by segment. Smallville Store $967 vs Gotham Chain $486.",
            "Direct input to acquisition cost limits by segment."),
    },
    "p10": {
        "kpi": ("Hypotheses Supported (7) and Partly Supported (3).", "None of the starting beliefs was rejected outright, but three need qualification."),
        1: ("Adjusted hazard ratios from a piecewise-exponential (Cox-equivalent) model on 5.07M subscribers, holding market, channel, fee band and cohort constant. Gotham 1.20, Smallville 0.56, Store 0.62.",
            "Market and channel remain the biggest levers after adjusting for mix: these are real effects, not artefacts."),
        2: ("Python (Notebook 07): the same ratios with 95% confidence intervals (log scale). All intervals are narrow and exclude 1.",
            "Effects are precise enough to plan with."),
        3: ("Python (Notebook 08): parametric curves against Kaplan-Meier. Weibull fits best but no smooth model captures the anniversary drop.",
            "Use the life table for planning within three years and the Weibull tail only beyond it."),
        4: ("Each hypothesis with its verdict and the evidence behind it.",
            "The audit trail behind every claim in this report."),
    },
    "p11": {
        "kpi": ("2007 forecast (central): 767,420 stops, $1.10B revenue, a 2.28M base at year end (-111,227); for the scored active base, 726,921 expected stops and $183.1M revenue at risk.",
                "The planning baseline for 2007."),
        1: ("Forecast stops by month for each scenario. Stops are highest early in the year and fall as the base shrinks. The optimistic case has more stops because it assumes 2005-level starts.",
            "Monthly phasing for retention and contact-centre capacity."),
        2: ("Active base at the end of 2007 by scenario: 2.11M pessimistic, 2.28M central, 2.86M optimistic.",
            "Plan on 2.11M-2.28M unless acquisition recovers to 2005 levels."),
        3: ("Revenue at risk by risk tier over the next 12 months: Very high $33M, High $49M, Medium $57M, Low $44M.",
            "Risk is spread across tiers; prioritise by value as well as risk."),
        4: ("Active subscribers by risk tier and value tier.", "Sizes each cell for targeted treatment (offer, care call, no action)."),
        5: ("Protect now list (high risk and high value) by market and channel, ranked by revenue at risk. Gotham Dealer alone has 406,897 subscribers and $52.4M at risk.",
            "The operational target list for proactive retention, starting with Gotham Dealer."),
        6: ("Python (Notebook 12): predicted vs actual 2006 stop rate by risk decile (model fitted on 2004-2005). Ranking holds (AUC 0.63); the model under-predicts slightly.",
            "Scores are reliable for ranking and planning groups, not for decisions on single customers."),
    },
    "p12": {
        "kpi": ("For the selected target hazard ratio and follow-up: control and treatment stop probability, stops avoided per 1,000 treated, and the stops and subscribers the test needs.",
                "Sizes any retention test before money is spent."),
        1: ("Pre-computed sizes for the main target groups. For customers at day 330 (the anniversary window), detecting a 15% reduction (HR 0.85) needs 9,973 subscribers.",
            "Anniversary tests are affordable; the whole base would need far fewer per test because its stop rate is higher."),
        2: ("O'Brien-Fleming boundaries for three interim looks: stop early only if |Z| exceeds 3.71, 2.51, then 1.99.",
            "Allows a test to stop early for a clear win without inflating false positives."),
        3: ("The group-sequential design: information fraction, cumulative alpha spent, Z boundary and nominal p at each look.",
            "The rules the analytics team follows when reading interim results."),
    },
    "p13": {
        "kpi": ("Observation starts 1 Jan 2004 and ends 28 Dec 2006; 39.6% of subscribers are left-truncated; 182 records excluded; 101,355 subscribers in the visual sample; the naive method understates the day-100 hazard by 37%.",
                "Why the numbers differ from simple churn reports, and that the difference is understood."),
        1: ("Corrected vs naive survival. Ignoring missing pre-2004 stops overstates one-year survival by about 10 points (79.2% vs 69.5%).",
            "Never use uncorrected retention figures for planning."),
        2: ("Corrected vs naive daily hazard over the first year: the naive hazard is lower every day.",
            "Same conclusion at daily level: naive reports would understate risk."),
        3: ("Data-quality register: 181 records with no start date and 1 with a stop before its start are excluded.",
            "Exclusions are tiny (0.004%) and documented."),
        4: ("Python (Notebook 03): width of the 95% interval of the daily hazard against the number at risk. Precision improves with the square root of the risk set.",
            "Small segments give noisy daily rates; use bands or monthly views for them."),
    },
    "p14": {
        "kpi": ("For the market selected by drill-through: active subscribers, stops, average fee, stop rate, revenue at risk and high-risk share. Shown here without a selection, for all markets.",
                "One-page brief for a market review."),
        1: ("Survival by channel within the selected market (custom visual).", "Which channels to grow or fix in that market."),
        2: ("Stop rate by tenure band in the selected market.", "Where in the customer life the market loses most."),
        3: ("Starts and stops by month in the selected market.", "Whether the market is growing or shrinking."),
        4: ("Active subscribers by risk tier in the selected market.", "Size of the retention task in that market."),
    },
}
QUESTIONS = {
    "p01": "Is the base healthy, and where should leadership focus?", "p02": "Are we losing customers faster than we win them?",
    "p03": "How long do customers last, by segment?", "p04": "When is the risk of stopping highest?",
    "p05": "Where and through which channel do we keep customers longest?", "p06": "Does what customers pay change how long they stay?",
    "p07": "Why do customers leave, and when?", "p08": "Is retention getting better or worse?",
    "p09": "What is the base worth and where is value concentrated?", "p10": "What drives survival once everything else is held equal?",
    "p11": "How many customers and how much revenue will we lose next year?", "p12": "How big and how long must a retention test be?",
    "p13": "Can we trust these numbers?", "p14": "Everything about one market (drill-through)",
}
DECISION = {
    "p01": "Where to focus retention and acquisition in 2007.",
    "p02": "Whether the base problem is acquisition, retention or both (both).",
    "p03": "Which segments to grow and which to protect, compared interactively.",
    "p04": "When to contact customers: before the first anniversary (from day 330).",
    "p05": "Channel and market mix for acquisition; segment-specific retention timing.",
    "p06": "Pricing: target value, avoid broad renewal discounts; $30-$39 is the most durable band.",
    "p07": "Who owns which stops: credit (months 3-8) vs retention (anniversary).",
    "p08": "Whether 2007 plans can assume past retention (they cannot).",
    "p09": "How much to spend to acquire or keep each segment.",
    "p10": "Which levers are real after adjustment (market, channel, fee band).",
    "p11": "2007 plan range and the Protect now target list.",
    "p12": "How to prove a retention offer before rolling it out.",
    "p13": "Whether the numbers can be trusted (yes: bias-corrected and independently verified).",
    "p14": "Market reviews with regional leads.",
}


# ================================================================ document
def build():
    tables, rels, params = load_model()
    VIS.mkdir(parents=True, exist_ok=True)
    model_cards_png(IMG / "model_cards.png", tables, rels)
    pages = [p for p in br.build_pages() if p.key != "p15"]

    doc = new_document()
    doc.styles["Caption"].font.name = "Arial"
    header_footer(doc, "Survival Analytics  |  Decision-science report", "Senior management")
    cover_band(doc, "Customer Survival: Decisions for 2007",
               "Decision-science report on the survival analytics solution: what it shows, and what leadership should decide",
               [["Audience", "Senior management"], ["Date", "08 November 2026"],
                ["Basis", "Delivered Power BI report (13 pages + drill-through), validated semantic model, 13 Python notebooks"],
                ["Data", "5,067,853 subscribers; stops observed 1 Jan 2004 to 28 Dec 2006"],
                ["Companion documents", "SurvivalSolution_Master_Documentation (technical detail); SurvivalSolution_Plan_v1.0 (living plan)"]])
    callout(doc, "The five decisions this report supports", [
        "1. Fund an anniversary save programme: risk is 9 times higher around day 365, and rising.",
        "2. Split credit risk from churn: involuntary stops peak in months 3-8 and need credit action, not offers.",
        "3. Protect the 610,881 Protect now subscribers first: they hold $74.8M (41%) of the $183.1M revenue at risk.",
        "4. Shift acquisition toward Store and Smallville: a Smallville Store start is worth twice a Gotham Chain start.",
        "5. Plan 2007 on a 2.11M-2.28M year-end base, and test every retention offer before roll-out.",
    ])
    page_break(doc)
    h(doc, "Contents", 1)
    toc(doc)
    page_break(doc)

    # ---------------------------------------------------------------- 1
    h(doc, "1. Solution Overview", 1)
    h(doc, "1.1 The business problem", 2)
    para(doc, "The subscriber base peaked at 2.74M in early 2006 and fell to 2.39M by December (-12.9%). New starts halved in 2006 "
              "while stops rose 15%. Every month since early 2006 more customers have left than joined. Leadership needs to know how "
              "long customers stay, when and why they leave, who is worth protecting, and what 2007 will look like.")
    para(doc, "Standard churn rates answer these questions badly. Stops before 2004 were never recorded, so four in ten customers enter "
              "the data part-way through their life; ignoring this makes retention look about 10 points better than it is. The solution "
              "uses survival analysis, corrected for this bias, so every number in the report can be used for decisions.")
    h(doc, "1.2 Goals and objectives", 2)
    bullets(doc, [
        "**Know the base**: survival, tenure and risk for every segment, measured correctly.",
        "**Time the action**: identify when in the customer life the risk of stopping peaks.",
        "**Explain the drivers**: market, channel, price, cohort and stop reason, adjusted for each other.",
        "**Put a value on it**: expected revenue, revenue at risk and value per new customer.",
        "**Plan and prove**: a 2007 forecast with a range, a ranked target list, and tests that prove impact.",
    ])
    h(doc, "1.3 Hypotheses tested", 2)
    import csv
    with open(ROOT / "_PythonNotebook" / "outputs" / "hypothesis_verdicts.csv", encoding="utf-8") as f:
        verdicts = list(csv.DictReader(f))
    tcap(doc, "Hypotheses and verdicts")
    table(doc, ["ID", "Hypothesis", "Verdict"], [[v["hypothesis_id"], v["hypothesis"], v["verdict"]] for v in verdicts],
          [1.1, 12.6, 3.3], font_size=8.5)
    h(doc, "1.4 The decisions the report informs", 2)
    tcap(doc, "Report pages and the decisions they inform")
    table(doc, ["Page", "Management question", "Decision it informs"],
          [[p.title, QUESTIONS[p.key], DECISION[p.key]] for p in pages], [3.8, 6.0, 7.2], font_size=8)
    page_break(doc)

    # ---------------------------------------------------------------- 2
    h(doc, "2. Review: context and practical relevance", 1)
    h(doc, "2.1 Why survival, not churn rates", 2)
    para(doc, "A churn rate divides stops by customers and hides when the stops happen. Contract businesses lose customers at "
              "predictable moments: the first bill, the first credit check, the end of the contract. Survival analysis describes risk "
              "at each point of tenure and uses every customer, including those still active, so it shows when to act, not just how many leave.")
    h(doc, "2.2 What the practice says, and what this data confirms", 2)
    tcap(doc, "Practitioner expectations against the evidence in this solution")
    table(doc, ["Expectation from practice", "What this data shows"], [
        ["Risk concentrates at contract end.", "Confirmed: the daily risk on day 365 is 9 times the baseline, and it rose from 2004 to 2006."],
        ["Where and how a customer was acquired shapes how long they stay.", "Confirmed: market and channel remain the strongest effects after adjustment (Smallville HR 0.56, Store HR 0.62)."],
        ["Price drives churn.", "Only partly: leavers at the anniversary pay less than stayers; the cheapest fee band is the riskiest."],
        ["Voluntary and involuntary churn are different problems.", "Confirmed: involuntary stops peak in months 3-8, voluntary ones at the anniversary."],
        ["Retention improves with tenure.", "Confirmed: after the first year, segments become more alike (conditional survival converges)."],
        ["Value is concentrated.", "Confirmed: the top 20% of segments produce 62% of expected year-two revenue."],
    ], [7.0, 10.0], font_size=8.5)
    h(doc, "2.3 Practical relevance", 2)
    bullets(doc, [
        "**Timing**: an offer at day 330 reaches customers before the anniversary decision; the same offer at day 400 is too late.",
        "**Targeting**: risk scores and value tiers turn 2.39M subscribers into a ranked list a contact centre can work.",
        "**Budgets**: value per start by segment sets acquisition cost limits; revenue at risk sets the retention budget.",
        "**Proof**: sized tests with early-stopping rules stop money going to offers that do not work.",
    ])
    page_break(doc)

    # ---------------------------------------------------------------- 3
    h(doc, "3. Methodology", 1)
    h(doc, "3.1 Techniques applied", 2)
    tcap(doc, "Analysis techniques and the question each answers")
    table(doc, ["Technique", "Question it answers", "Where"], [
        ["Kaplan-Meier survival with left-truncation correction", "What share of customers is still active at each tenure?", "Pages 1, 3, 5"],
        ["Life-table daily hazard with 95% CI", "When is the risk of stopping highest?", "Page 4"],
        ["Nelson-Aalen cumulative hazard", "How fast does risk accumulate by cohort?", "Page 3"],
        ["Log-rank and stratified log-rank tests", "Are segment differences real?", "Pages 1, 3, 5"],
        ["Competing risks (cumulative incidence)", "How much is lost to each stop reason, and when?", "Page 7"],
        ["Cox-equivalent regression (piecewise exponential)", "Which factors matter when the others are held equal?", "Pages 6, 10"],
        ["Fee gap with confidence intervals", "Do leavers pay more or less than stayers?", "Page 6"],
        ["Calendar-window hazards, cohort survival", "Is retention getting better or worse?", "Page 8"],
        ["Restricted mean survival, expected revenue, Pareto", "What is a customer worth, and where is value concentrated?", "Page 9"],
        ["Parametric (Weibull) tail model", "What happens beyond three years of tenure?", "Page 10"],
        ["Survival-based forecast with scenarios, back-test", "How many stops and how much revenue in 2007?", "Page 11"],
        ["Subscriber risk scoring with value tiers", "Whom should we protect first?", "Page 11"],
        ["Group-sequential test design", "How big must a retention test be, and when can it stop?", "Page 12"],
    ], [6.4, 7.0, 3.6], font_size=8)
    h(doc, "3.2 How the numbers are made trustworthy", 2)
    bullets(doc, [
        "**Bias correction**: each customer counts only from the tenure at which they come into view (1 January 2004).",
        "**Independent re-calculation**: all 131 report measures were re-computed in Python from the raw data; 28,713 of 28,713 checks agree to within one part in a billion.",
        "**Exactness at scale**: curves come from exact aggregated tables over all 5.07M subscribers; the interactive custom visual uses a 2% stratified sample that stays within 0.1 points of the exact curves.",
        "**Back-testing**: the forecast method was tested on 2006; it under-predicted stops by about 10%, which is why the plan range leans to the pessimistic side.",
    ])
    page_break(doc)
    h(doc, "3.3 The semantic model", 2)
    para(doc, f"The Power BI model holds {len(tables)} tables, {sum(len(t.measures) for t in tables)} measures and {len(rels)} relationships. "
              "Subscribers is the customer fact table; four survival tables (Survival Input, Survival Curve, the visual sample and the "
              "visual feed) hold the survival layer computed by the validated Python pipeline; Subscriber Analytics adds a risk and value "
              "score to every active subscriber. Dimensions (market, channel, plan, fee band, cohort, stop type, tenure, date) filter all of them.")
    figure(doc, IMG / "model_cards.png", "Semantic model: core tables, fields and relationships (drawn from the saved model definition)", 17)
    tcap(doc, "Measures by area")
    from collections import Counter
    folders = Counter(m.folder for t in tables for m in t.measures)
    table(doc, ["Measure folder", "Measures", "Used for"], [
        [f, str(n), {"00 Narrative": "Generated headline sentences", "01 Base Performance": "Base, starts, stops", "02 Acquisition and Growth": "Year-on-year growth",
                     "03 Survival and Hazard": "Survival, hazard, milestones", "04 Stop Reasons": "Competing risks", "05 Markets and Channels": "Segment comparisons",
                     "06 Price and Rate Plan": "Fee analysis", "07 Customer Value": "Value per start", "08 Statistics and Quality": "Confidence, data quality, validation",
                     "09 Prescriptive": "Test sizing", "10 Subscriber Analytics": "Risk, value, forecast", "99 Helpers": "Building blocks (hidden)"}.get(f, "")]
        for f, n in sorted(folders.items())], [5.2, 2.0, 9.8], font_size=8)
    figure(doc, IMG / "architecture.png", "How data flows from source to report", 16)
    page_break(doc)

    h(doc, "3.4 About the data", 2)
    sp = PROFILE["subscribers"]
    o = PROFILE["outputs"]
    datasets = [
        ("Subscribers (SQLBook)", "Source: SQL Server SQLBook, offline extract data\\raw\\Subscribers.tsv. One row per subscriber.",
         [["Rows", f"{sp['rows_raw']:,} raw; {sp['rows_used']:,} used ({sp['excluded']} excluded for data quality)"],
          ["Fields", ", ".join(sp["columns"])],
          ["Start dates", f"{sp['start_min']} to {sp['start_max']}; {sp['pre2004']:,} started before 2004 (left-truncated)"],
          ["Stops", f"{sp['stopped']:,} stops between {sp['stop_min']} and {sp['stop_max']}: voluntary {sp['stop_types']['V']:,}, involuntary {sp['stop_types']['I']:,}, migration {sp['stop_types']['M']:,}"],
          ["Active at censor date", f"{sp['active']:,}"],
          ["Markets", ", ".join(f"{k} {v:,}" for k, v in sp["markets"].items())],
          ["Channels", ", ".join(f"{k} {v:,}" for k, v in sp["channels"].items())],
          ["Rate plans", ", ".join(f"{k} {v:,}" for k, v in sp["plans"].items())],
          ["Monthly fee", f"mean ${sp['fee_mean']:.2f}, median ${sp['fee_median']:.0f}, range ${sp['fee_min']:.0f}-${sp['fee_max']:.0f}"]],
         "Stops are only recorded from 2004, so pre-2004 starters are counted from their 2004 tenure. Other SQLBook tables (orders, products, census) are out of scope (decision D1)."),
        ("Calendar (SQLBook)", "Source: data\\raw\\Calendar.tsv; becomes the Date table.",
         [["Rows", f"{PROFILE['calendar']['rows']:,} days ({PROFILE['calendar']['min']} to {PROFILE['calendar']['max']}); the model keeps 1958-2008"],
          ["Content", "Day, week, month, quarter, year attributes and holiday flags"]],
         "Used for monthly trends; stop dates use an inactive relationship activated only where needed."),
        ("Survival Input (Python layer)", "Exact aggregated survival data: window x market x channel x plan x fee band x cohort x tenure day.",
         [["Rows", f"{o['survival_input']['rows']:,}"], ["Key fields", "Entries, stops by reason, censored, fee sums"]],
         "Lets any slicer combination produce an exact hazard or survival without touching 5M rows."),
        ("Survival Curve (Python layer)", "Life table by comparison group and survival window, with running totals precomputed.",
         [["Rows", f"{o['survival_curve']['rows']:,}"], ["Key fields", "At risk, stops, hazard, survival, cumulative hazard, Greenwood term, cumulative incidence"]],
         "Feeds the exact curves and milestones; daily curves render in under half a second."),
        ("Survival Visual Sample", "Stratified 2% sample, one row per subscriber, for the custom survival visual.",
         [["Rows", f"{o['survival_visual_sample']['rows']:,}"], ["Key fields", "Entry and exit tenure in days, stop flag, market, channel, plan, fee band, cohort"]],
         "The custom visual needs individual rows and has no weight input; the sample keeps it fast and within 0.1 points of exact."),
        ("Subscriber Analytics (Notebooks 10 and 12)", "One row per active subscriber with a 12-month risk and value score.",
         [["Rows", f"{o['subscriber_analytics']['rows']:,}"],
          ["Risk tiers", ", ".join(f"{k} {v:,}" for k, v in o["subscriber_analytics"]["tiers"].items())],
          ["Priorities", ", ".join(f"{k} {v:,}" for k, v in o["subscriber_analytics"]["priority"].items())]],
         "Drives revenue at risk, the Protect now list and the forecast for the existing base."),
        ("Forecast, hazard ratios, verdicts, test design", "Smaller Python outputs loaded as tables.",
         [["Forecast", f"{o['forecast_stops.csv']['rows']} rows: 2007 stops, revenue and base by scenario, market, channel, month"],
          ["Hazard ratios", f"{o['hazard_ratios.csv']['rows']} adjusted effects with 95% CIs"],
          ["Hypothesis verdicts", f"{o['hypothesis_verdicts.csv']['rows']} hypotheses with evidence and caveats"],
          ["Test sizes / boundaries", f"{o['test_sizes.csv']['rows']} pre-computed test designs; {o['sequential_boundaries.csv']['rows']} interim-look boundaries"]],
         "Each is produced by a named notebook and documented in the outputs dictionary."),
    ]
    for name, src, rows, note in datasets:
        h(doc, name, 3)
        para(doc, src, size=9)
        table(doc, ["Item", "Detail"], rows, [3.6, 13.4], font_size=8, bold_first_col=True)
        para(doc, note, italic=True, color=DARK, size=8.5)
    page_break(doc)

    # ---------------------------------------------------------------- 4
    h(doc, "4. Analysis and Insights: page-by-page walkthrough", 1)
    para(doc, "Each page answers one management question. For every page the full page is shown first, then each visual large, "
              "with what it shows and the decision it informs. Screenshots are of the delivered report with all filters at their "
              "defaults (all subscribers).")
    for i, p in enumerate(pages, 1):
        src = HI / f"{p.title}.png"
        if p.key == "p03" or not src.exists():      # custom visuals finish loading only in the earlier full-page capture
            src = LO / f"{p.title}.png"
        crops = crop_visuals(p, src)
        if i > 1:
            page_break(doc)
        h(doc, f"4.{i} {p.title}", 2)
        para(doc, f"**Question:** {QUESTIONS[p.key]}")
        whole = IMG / "report_cropped" / f"{i:02d}_{p.title.replace(' ', '_')}.png"
        if whole.exists():
            figure(doc, whole, f"{p.title}: full page", 16)
        callout(doc, "Decision this page informs", DECISION[p.key])
        notes = N.get(p.key, {})
        k = 0
        for v, path, box in crops:
            if v == "kpi":
                label, (shows, decide) = "Headline numbers", notes.get("kpi", ("", ""))
            else:
                k += 1
                label = title_of(v) or "Visual"
                shows, decide = notes.get(k, ("", ""))
            wcm = 17.0 if (box[2] - box[0]) > 700 else 13.0
            h(doc, label, 3)
            figure(doc, path, f"{p.title}: {label}", wcm)
            if shows:
                para(doc, f"**What it shows.** {shows}", size=9.5)
            if decide:
                para(doc, f"**Decision it informs.** {decide}", size=9.5, color=RED)

    # ---------------------------------------------------------------- 5
    page_break(doc)
    h(doc, "5. Findings and Conclusion", 1)
    h(doc, "5.1 Key findings", 2)
    tcap(doc, "Key findings")
    table(doc, ["#", "Finding", "Evidence"], [
        ["1", "The base is shrinking because acquisition halved and stops rose.", "Starts -49%, stops +15% in 2006; net adds -352,893 (page 2)"],
        ["2", "The first contract anniversary is the moment of greatest risk, and it is getting worse.", "Day-365 hazard 1.98% vs 0.60%; 1.22% (2004) to 2.33% (2006) (pages 4, 8)"],
        ["3", "Where and how a customer is acquired matters most.", "Smallville HR 0.56, Store HR 0.62 after adjustment; Gotham Chain 44% one-year survival (pages 5, 10)"],
        ["4", "Two kinds of loss with different timing.", "Involuntary peaks in months 3-8, voluntary at the anniversary (page 7)"],
        ["5", "Price is not the main reason at renewal.", "Leavers pay $2.46 a month less than stayers at day 365 (page 6)"],
        ["6", "Value and risk are concentrated.", "Protect now: 610,881 subscribers, $74.8M of $183.1M at risk; top 20% of segments = 62% of year-two revenue (pages 9, 11)"],
        ["7", "2007 will see further decline unless starts recover.", "Year-end base 2.11M-2.28M; 767,000-801,000 stops (page 11)"],
    ], [0.8, 7.4, 8.8], font_size=8.5)
    h(doc, "5.2 Expected business impact", 2)
    para(doc, "Illustrative sizing, using the report's own measures (not a forecast of results, which tests must confirm):")
    tcap(doc, "Illustrative impact of the main interventions")
    table(doc, ["Intervention", "Basis", "Illustrative effect"], [
        ["Anniversary save programme", "Reduce stops in days 330-390 by 15% (HR 0.85), the size the test planner is designed to detect",
         "About 18 stops avoided per 1,000 customers reaching day 330 within 60 days; repeated every month for each new anniversary cohort"],
        ["Protect now outreach", "Reduce 12-month stop probability by 10% in a group with mean 46% risk", "About 28,000 fewer stops and about $7.5M of the $74.8M at risk retained"],
        ["Acquisition mix shift", "Move starts from Gotham Chain ($486 per start) toward Smallville Store ($967)", "Up to about $480 more three-year revenue per start moved"],
        ["Credit policy in risky channels", "Lower involuntary loss in months 3-8", "Fewer bad-debt stops; avoids wasting retention offers on non-payers"],
    ], [4.0, 6.6, 6.4], font_size=8)
    h(doc, "5.3 Strategic decisions", 2)
    bullets(doc, [
        "**Approve** an anniversary save programme, launched as a sized test (about 10,000 customers at day 330) with three interim looks.",
        "**Assign** involuntary stops to credit and collections, with tighter checks for Chain and Mail acquisition in Gotham.",
        "**Direct** proactive retention to the Protect now list, starting with Gotham Dealer ($52.4M at risk).",
        "**Rebalance** acquisition budgets using value per start by segment; set cost-per-acquisition limits accordingly.",
        "**Adopt** the 2.11M-2.28M year-end base as the 2007 planning range and re-forecast quarterly against actual stops.",
        "**Retire** uncorrected churn rates from management reporting; use the survival measures in this report.",
    ])
    callout(doc, "Bottom line", "The business can see when customers leave, why, and what they are worth. The biggest, fastest-growing "
            "risk is the first contract anniversary; acting before it, on the right customers, and proving the offer works, is the "
            "highest-value decision available for 2007.")

    doc.save(OUTFILE)
    print(f"Saved {OUTFILE}")
    print(f"{len(list(VIS.glob('*.png')))} visual crops")


if __name__ == "__main__":
    build()
