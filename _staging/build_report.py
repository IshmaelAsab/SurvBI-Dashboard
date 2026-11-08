"""Phase 5: generate the leadership report (PBIR) for SurvBIDashboard.

Deterministic: IDs are hashes of page/visual keys, so re-running rewrites the same files.
Run from the project root:  .venv\\Scripts\\python.exe _staging\\build_report.py
Then validate:              powerbi-report-author validate SurvBIDashboard.Report
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "SurvBIDashboard.Report"
DEF = REPORT / "definition"
PAGES = DEF / "pages"
RES = REPORT / "StaticResources" / "RegisteredResources"
IMAGES = ROOT / "_PythonNotebook" / "images"

VC_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.9.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
M = "_Measures"
CV = "telecomSurvivalKM6F3A9C2E8B1D4"
THEME = "SurvivalRed-5e21c0a7.json"

# ---- colours -------------------------------------------------------------
RED = "#E60000"        # header band (brand)
RISK = "#D03B3B"       # stops / risk series
INK = "#333333"
MUTED = "#666666"
PAL = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6b6b6b", "#8a5cc2"]
BLUE, ORANGE, GREEN, AMBER = PAL[0], PAL[1], PAL[2], PAL[3]
GREY_CI = "#9AA5B1"

W, H = 1920, 1080
X0, XR = 40, 1880          # content left / right
GAP = 16
FOOT_Y = 1040

NOTE_KM = ("Kaplan-Meier with left truncation (observation starts 1 Jan 2004) and right censoring at 28 Dec 2006. "
           "Exact curves read from the validated life table (Python notebooks; DAX validated at 1e-9).")
NOTE_SAMPLE = ("Interactive curves use the custom survival visual on a stratified 2% subscriber sample (101,355 subscribers, "
               "delayed entry for left truncation); within 0.1 pts of the exact curves. The visual's data warning: 85 sample rows (0.08%) "
               "start and end on the same day and carry no time at risk. Headline numbers are exact.")

# Fixed colour per segment member, so a market or channel keeps its colour on every page.
SERIES_COL = {
    "Gotham": PAL[0], "Metropolis": PAL[1], "Smallville": PAL[2],
    "Dealer": PAL[0], "Store": PAL[1], "Chain": PAL[2], "Mail": PAL[3],
    "Bottom": PAL[0], "Middle": PAL[1], "Top": PAL[2],
    "Under $30": PAL[0], "$30-$39": PAL[1], "$40-$49": PAL[2], "$50-$69": PAL[3], "$70-$99": PAL[4], "$100+": PAL[5],
    "Before 2000": PAL[6], "2000-2001": PAL[7], "2002-2003": PAL[4], "2004": PAL[0], "2005": PAL[1], "2006": PAL[2],
    "Voluntary": PAL[1], "Involuntary": "#D03B3B", "Migration": "#9AA5B1",
    "2004-2006 (full window)": PAL[0], "Naive (no truncation correction)": "#9AA5B1",
    "central": PAL[0], "optimistic": PAL[2], "pessimistic": PAL[1],
}
SERIES_VALUES = {
    ("Compare By", "GroupMember"): ["Gotham", "Metropolis", "Smallville", "Dealer", "Store", "Chain", "Mail", "Bottom", "Middle",
                                    "Top", "Under $30", "$30-$39", "$40-$49", "$50-$69", "$70-$99", "$100+", "Before 2000",
                                    "2000-2001", "2002-2003", "2004", "2005", "2006"],
    ("Market", "Market"): ["Gotham", "Metropolis", "Smallville"],
    ("Channel", "Channel"): ["Dealer", "Store", "Chain", "Mail"],
    ("Stop Type", "StopTypeName"): ["Voluntary", "Involuntary", "Migration"],
    ("Survival Window", "Window"): ["2004-2006 (full window)", "2004", "2005", "2006", "Naive (no truncation correction)"],
    ("Forecast", "Scenario"): ["central", "optimistic", "pessimistic"],
}


# ---- expression helpers -----------------------------------------------------
def hid(*parts: str) -> str:
    return hashlib.md5("|".join(parts).encode()).hexdigest()[:20]


def lit(v: str) -> dict:
    return {"expr": {"Literal": {"Value": v}}}


def s(text: str) -> dict:          # string literal
    return lit("'" + text.replace("'", "''") + "'")


def num(v) -> dict:
    return lit(f"{v}D")


def b(v: bool) -> dict:
    return lit("true" if v else "false")


def color(hex_: str) -> dict:
    return {"solid": {"color": lit("'" + hex_ + "'")}}


def col(entity: str, prop: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def meas(entity: str, prop: str) -> dict:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def P(kind: str, entity: str, prop: str, display: str | None = None, agg: int | None = None) -> dict:
    """Projection. kind: 'c' column, 'm' measure, 'a' aggregation (agg = function id)."""
    if kind == "m":
        p = {"field": meas(entity, prop), "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}
    elif kind == "a":
        fn = {0: "Sum", 1: "Avg", 2: "Count", 3: "Min", 4: "Max", 5: "CountNonNull"}[agg]
        p = {"field": {"Aggregation": {"Expression": col(entity, prop), "Function": agg}},
             "queryRef": f"{fn}({entity}.{prop})", "nativeQueryRef": f"{fn} of {prop}"}
    else:
        p = {"field": col(entity, prop), "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}
    if display:
        p["displayName"] = display
    return p


def Mx(name: str, display: str | None = None) -> dict:
    return P("m", M, name, display)


def Cx(entity: str, prop: str, display: str | None = None) -> dict:
    return P("c", entity, prop, display)


# ---- filters ----------------------------------------------------------------
def _src(alias: str, prop: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Source": alias}}, "Property": prop}}


def _litv(v) -> dict:
    if isinstance(v, str):
        return {"Literal": {"Value": "'" + v.replace("'", "''") + "'"}}
    return {"Literal": {"Value": f"{v}L"}}


def f_in(entity: str, prop: str, values: list) -> dict:
    return {
        "name": "Filter" + hashlib.md5(f"{entity}{prop}{values}".encode()).hexdigest()[:24],
        "field": col(entity, prop), "type": "Categorical",
        "filter": {"Version": 2, "From": [{"Name": "t", "Entity": entity, "Type": 0}],
                   "Where": [{"Condition": {"In": {"Expressions": [_src("t", prop)],
                                                   "Values": [[_litv(v)] for v in values]}}}]},
        "howCreated": "User"}


def f_between(entity: str, prop: str, lo: int, hi: int) -> dict:
    left = {"Comparison": {"ComparisonKind": 2, "Left": _src("t", prop), "Right": _litv(lo)}}
    right = {"Comparison": {"ComparisonKind": 4, "Left": _src("t", prop), "Right": _litv(hi)}}
    return {
        "name": "Filter" + hashlib.md5(f"{entity}{prop}{lo}{hi}".encode()).hexdigest()[:24],
        "field": col(entity, prop), "type": "Advanced",
        "filter": {"Version": 2, "From": [{"Name": "t", "Entity": entity, "Type": 0}],
                   "Where": [{"Condition": {"And": {"Left": left, "Right": right}}}]},
        "howCreated": "User"}


YEARS = lambda: f_in("Date", "Year", [2004, 2005, 2006])          # noqa: E731
MONTHS36 = lambda: f_between("Tenure", "TenureMonth", 0, 36)       # noqa: E731
DAYS3Y = lambda: f_between("Tenure", "Tenure", 0, 1095)            # noqa: E731


def uniq_filters(filters: list[dict], scope: str) -> list[dict]:
    """Filter names must be unique across the report: salt with the visual scope."""
    out = []
    for f in filters:
        g = json.loads(json.dumps(f))
        g["name"] = "Filter" + hashlib.md5((scope + f["name"]).encode()).hexdigest()[:24]
        out.append(g)
    return out


# ---- visual containers -----------------------------------------------------------
class Page:
    def __init__(self, key: str, title: str, question: str, number: str, foot: str | None):
        self.key, self.title, self.question, self.number, self.foot = key, title, question, number, foot
        self.name = hid("page", key)
        self.visuals: list[dict] = []
        self.z = 0
        self.extra: dict = {}

    def add(self, key: str, x, y, w, h, visual: dict, vco: dict | None = None, filters: list | None = None,
            title: str | None = None):
        self.z += 1000
        name = hid(self.key, key)
        vc = visual.setdefault("visualContainerObjects", {})
        if visual["visualType"] not in ("textbox", "shape", "actionButton"):
            vc["subTitle"] = [{"properties": {"show": b(False)}}]
        if vco:
            vc.update(vco)
        if title is not None:
            vc["title"] = [{"properties": {"show": b(True), "text": s(title)}}]
        vis = {"$schema": VC_SCHEMA, "name": name,
               "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z},
               "visual": visual}
        if filters:
            vis["filterConfig"] = {"filters": uniq_filters(filters, self.key + key)}
        if not vc:
            visual.pop("visualContainerObjects")
        self.visuals.append(vis)
        return name


def no_chrome(pad: int = 0) -> dict:
    return {"background": [{"properties": {"show": b(False)}}],
            "border": [{"properties": {"show": b(False)}}],
            "title": [{"properties": {"show": b(False)}}],
            "visualHeader": [{"properties": {"show": b(False)}}],
            "padding": [{"properties": {k: num(pad) for k in ("top", "bottom", "left", "right")}}]}


def textbox(runs: list[list[tuple[str, dict]]], align: str = "left") -> dict:
    paras = []
    for line in runs:
        paras.append({"textRuns": [{"value": t, "textStyle": st} for t, st in line],
                      "horizontalTextAlignment": align})
    return {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": paras}}]}}


def ts(size: int, colour: str = INK, bold: bool = False) -> dict:
    return {"fontFamily": "Segoe UI Semibold" if bold else "Segoe UI", "fontSize": f"{size}px", "color": colour}


def shape_rect(fill: str) -> dict:
    return {"visualType": "shape", "objects": {
        "shape": [{"properties": {"tileShape": s("rectangle")}}],
        "fill": [{"properties": {"fillColor": color(fill), "transparency": num(0)}, "selector": {"id": "default"}}],
        "outline": [{"properties": {"show": b(False)}, "selector": {"id": "default"}}]}}


def card(measures: list[dict], value_size: int = 26, label_size: int = 12, show_label: bool = True,
         filters_note: str | None = None) -> dict:
    objs = {
        "value": [{"properties": {"fontSize": num(value_size), "fontColor": color(INK), "labelDisplayUnits": num(1)},
                   "selector": {"id": "default"}}],
        "label": [{"properties": {"show": b(show_label), "fontSize": num(label_size), "fontColor": color(MUTED)},
                   "selector": {"id": "default"}}],
        "padding": [{"properties": {"paddingUniform": num(8)}, "selector": {"id": "default"}}],
        "layout": [{"properties": {"paddingUniform": num(0)}, "selector": {"id": "default"}}],
        "accentBar": [{"properties": {"show": b(False)}, "selector": {"id": "default"}}],
    }
    return {"visualType": "cardVisual", "query": {"queryState": {"Data": {"projections": measures}}}, "objects": objs}


def chart(vtype: str, category: list[dict], y: list[dict], series: list[dict] | None = None,
          colours: dict[str, str] | None = None, x_title: str | None = None, y_title: str | None = None,
          legend: bool = True, labels: bool = False, sort: dict | None = None, extra_objects: dict | None = None,
          line_widths: dict[str, int] | None = None, units: int | None = None, y_start: float | None = None) -> dict:
    qs = {"Category": {"projections": category}, "Y": {"projections": y}}
    if series:
        qs["Series"] = {"projections": series}
    vaxis = {"showAxisTitle": b(bool(y_title)), **({"titleText": s(y_title)} if y_title else {}),
             "gridlineShow": b(True), "gridlineColor": color("#E6E6E6")}
    if units:
        vaxis["labelDisplayUnits"] = num(units)
    if y_start is not None:
        vaxis["start"] = num(y_start)
    objs: dict = {
        "legend": [{"properties": {"show": b(legend), "position": s("Top")}}],
        "categoryAxis": [{"properties": {"showAxisTitle": b(bool(x_title)), **({"titleText": s(x_title)} if x_title else {}),
                                         "gridlineShow": b(False)}}],
        "valueAxis": [{"properties": vaxis}],
    }
    if labels:
        lp = {"show": b(True), "fontSize": num(10), "color": color(INK)}
        if units:
            lp["labelDisplayUnits"] = num(units)
        objs["labels"] = [{"properties": lp}]
    dp = []
    if colours and not series and len(y) == 1:
        dp.append({"properties": {"defaultColor": color(next(iter(colours.values())))}})
    elif colours:
        dp += [{"properties": {"fill": color(c)}, "selector": {"metadata": q}} for q, c in colours.items()]
    if series:
        f = series[0]["field"]["Column"]
        key = (f["Expression"]["SourceRef"]["Entity"], f["Property"])
        for v in SERIES_VALUES.get(key, []):
            dp.append({"properties": {"fill": color(SERIES_COL[v])},
                       "selector": {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0, "Left": col(*key),
                                                                          "Right": {"Literal": {"Value": f"'{v}'"}}}}}]}})
    if dp:
        objs["dataPoint"] = dp
    if line_widths:
        objs["lineStyles"] = [{"properties": {"strokeWidth": num(w)}, "selector": {"metadata": q}} for q, w in line_widths.items()]
    if extra_objects:
        objs.update(extra_objects)
    v = {"visualType": vtype, "query": {"queryState": qs}, "objects": objs}
    if sort:
        v["query"]["sortDefinition"] = sort
    return v


def table(values: list[dict], sort: dict | None = None, font: int = 11, widths: dict[str, int] | None = None) -> dict:
    v = {"visualType": "tableEx", "query": {"queryState": {"Values": {"projections": values}}},
         "objects": {"columnHeaders": [{"properties": {"columnAdjustment": s("growToFit"), "autoSizeColumnWidth": b(not widths),
                                                       "fontSize": num(font), "fontColor": color("#FFFFFF"),
                                                       "backColor": color("#4D4D4D")}}],
                     "values": [{"properties": {"fontSize": num(font), "wordWrap": b(True)}}],
                     "total": [{"properties": {"totals": b(False)}}]}}
    if widths:
        v["objects"]["columnWidth"] = [{"properties": {"value": num(w)}, "selector": {"metadata": q}} for q, w in widths.items()]
    if sort:
        v["query"]["sortDefinition"] = sort
    return v


def matrix(rows: list[dict], columns: list[dict], values: list[dict]) -> dict:
    return {"visualType": "pivotTable", "query": {"queryState": {
        "Rows": {"projections": rows}, "Columns": {"projections": columns}, "Values": {"projections": values}}},
        "objects": {"columnHeaders": [{"properties": {"columnAdjustment": s("growToFit"), "autoSizeColumnWidth": b(True),
                                                      "fontSize": num(11)}}],
                    "values": [{"properties": {"fontSize": num(11)}}],
                    "subTotals": [{"properties": {"rowSubtotals": b(False), "columnSubtotals": b(False)}}]}}


def slicer(entity: str, prop: str, header: str, mode: str = "Dropdown") -> dict:
    return {"visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [Cx(entity, prop)]}}},
            "objects": {"data": [{"properties": {"mode": s(mode)}}],
                        "header": [{"properties": {"show": b(True), "text": s(header), "fontColor": color(INK)}}]},
            "visualContainerObjects": {"padding": [{"properties": {k: num(8) for k in ("top", "bottom", "left", "right")}}]}}


def survival_visual(group: tuple[str, str] | None, measure: str = "S", max_days: int = 1095, tick: int = 180,
                    log_rank: bool = True) -> dict:
    E = "Survival Visual Sample"
    qs = {"id": {"projections": [Cx(E, "SampleId")]},
          "time": {"projections": [Cx(E, "TenureDays")]},
          "event": {"projections": [Cx(E, "StopFlag")]},
          "entry": {"projections": [Cx(E, "EntryDays")]}}
    if group:
        qs["group"] = {"projections": [Cx(*group)]}
    return {"visualType": CV, "query": {"queryState": qs}, "objects": {
        "survival": [{"properties": {"measure": s(measure), "showCI": b(True), "confLevel": s("0.95"),
                                     "showCensor": b(False), "showMedian": b(True), "zoomY": b(measure != "S")}}],
        "eventCoding": [{"properties": {"eventValues": s("1"), "censorValues": s("0")}}],
        "riskTable": [{"properties": {"show": b(True), "tickInterval": num(tick)}}],
        "support": [{"properties": {"minAtRisk": lit("50L"), "fadeTail": b(True)}}],
        "axes": [{"properties": {"timeUnit": s("days"), "maxTime": num(max_days)}}],
        "cohorts": [{"properties": {"maxCohorts": lit("8L"), "showLogRank": b(log_rank)}}],
        "text": [{"properties": {"textSize": num(12), "autoScale": b(True)}}]}}


def image(item: str) -> dict:
    return {"visualType": "image", "objects": {
        "general": [{"properties": {"imageUrl": {"expr": {"ResourcePackageItem": {
            "PackageName": "RegisteredResources", "PackageType": 1, "ItemName": item}}}}}],
        "imageScaling": [{"properties": {"imageScalingType": s("Fit")}}]}}


def sort_by(field: dict, desc: bool = False) -> dict:
    return {"sort": [{"field": field, "direction": "Descending" if desc else "Ascending"}], "isDefaultSort": False}


# ---- page furniture -----------------------------------------------------------------
def header(p: Page):
    p.add("hdr_band", 0, 0, W, 96, shape_rect(RED), vco=no_chrome())
    p.add("hdr_title", X0, 10, 1400, 46, textbox([[(p.title, ts(28, "#FFFFFF", True))]]), vco=no_chrome())
    p.add("hdr_q", X0, 54, 1500, 34, textbox([[(p.question, ts(16, "#FFFFFF"))]]), vco=no_chrome())
    p.add("hdr_no", 1560, 30, 320, 36, textbox([[("Survival Analytics  |  " + p.number, ts(13, "#FFFFFF"))]], "right"),
          vco=no_chrome())
    if p.foot:
        p.add("foot", X0, FOOT_Y, 1840, 32, textbox([[(p.foot, ts(11, MUTED))]]), vco=no_chrome())


def slicer_row(p: Page, specs: list[tuple[str, str, str]], y: int = 112, w: int = 260):
    x = X0
    for ent, prop, hdr in specs:
        p.add(f"sl_{ent}_{prop}", x, y, w, 80, slicer(ent, prop, hdr))
        x += w + GAP


def kpis(p: Page, measures: list[dict], y: int, x: int = X0, w: int = 1840, h: int = 100, title: str | None = None,
         filters: list | None = None):
    vco = None
    if title:
        vco = {"title": [{"properties": {"show": b(True), "text": s(title), "fontSize": num(11)}}]}
        h += 22
    p.add("kpi_" + "_".join(m["nativeQueryRef"][:6] for m in measures), x, y, w, h, card(measures), vco=vco, filters=filters)
    return y + h + GAP


def cols(n: int, x: int = X0, total: int = 1840, widths: list[int] | None = None):
    if widths:
        out, cx = [], x
        for w in widths:
            out.append((cx, w))
            cx += w + GAP
        return out
    w = (total - GAP * (n - 1)) // n
    return [(x + i * (w + GAP), w) for i in range(n)]


def two_rows(top: int):
    avail = 1030 - top
    h1 = (avail - GAP) // 2
    return (top, h1), (top + h1 + GAP, avail - h1 - GAP)


# ---- measure colours ----------------------------------------------------------------------
def mq(name: str) -> str:
    return f"{M}.{name}"


TENURE_M = [Cx("Tenure", "TenureMonth")]
TENURE_D = [Cx("Tenure", "Tenure")]
GROUP_MEMBER = [Cx("Compare By", "GroupMember")]


def group_curve(p: Page, key: str, dim: str, x, y, w, h, title: str, measure: str = "Survival", y_title="Still subscribed"):
    p.add(key, x, y, w, h,
          chart("lineChart", TENURE_M, [Mx(measure)], series=GROUP_MEMBER, x_title="Tenure (months)", y_title=y_title,
                y_start=0),
          title=title, filters=[f_in("Compare By", "GroupDim", [dim]), MONTHS36()])


# ============================================================================== pages
def build_pages() -> list[Page]:
    pages: list[Page] = []

    # 1 ------------------------------------------------------------------ Executive Summary
    p = Page("p01", "Executive Summary", "Is the base healthy, and where should leadership focus?", "1 / 13", NOTE_KM)
    header(p)
    y = kpis(p, [Mx("Active Subscribers"), Mx("Monthly Fee Run-Rate"), Mx("Survival at 1 Year"),
                 Mx("Median Tenure (Days)", "Median tenure (days)"), Mx("Revenue at Risk 12m", "Revenue at risk, next 12m"),
                 Mx("Forecast Stops 2007", "Forecast stops 2007 (central)")], 112)
    p.add("headline", X0, y, 1840, 52, card([Mx("Headline Text")], value_size=15, show_label=False))
    p.add("sentence", X0, y + 56, 1840, 52, card([Mx("Survival Sentence")], value_size=15, show_label=False))
    y += 108 + GAP
    (ya, ha), (yb, hb) = two_rows(y)
    p.add("km_market", X0, y, 900, 1030 - y, survival_visual(("Survival Visual Sample", "Market")),
          title="Still subscribed by market: Kaplan-Meier with 95% CI, numbers at risk and log-rank test")
    p.add("base_trend", 956, ya, 924, ha,
          chart("lineChart", [Cx("Date", "MonthStart")], [Mx("Active Base (End of Period)", "Active base")],
                colours={mq("Active Base (End of Period)"): BLUE}, legend=False, y_title="Active subscribers"),
          title="Active base at month end, 2004-2006: contraction through 2006", filters=[YEARS()])
    p.add("verdicts", 956, yb, 560, hb,
          table([Cx("Hypothesis Verdicts", "HypothesisId", "ID"), Cx("Hypothesis Verdicts", "Verdict"),
                 Cx("Hypothesis Verdicts", "Hypothesis")], sort=sort_by(col("Hypothesis Verdicts", "HypothesisId")), font=10,
                widths={"Hypothesis Verdicts.HypothesisId": 40, "Hypothesis Verdicts.Verdict": 120, "Hypothesis Verdicts.Hypothesis": 360}),
          title="What the analysis found (hypotheses H1-H10)")
    p.add("rar_market", 1532, yb, 348, hb,
          chart("clusteredBarChart", [Cx("Market", "Market")], [Mx("Revenue at Risk 12m", "Revenue at risk")],
                colours={mq("Revenue at Risk 12m"): RISK}, legend=False, labels=True, units=1000000),
          title="Revenue at risk, next 12 months")
    pages.append(p)

    # 2 ------------------------------------------------------------------ Base Dynamics
    p = Page("p02", "Base Dynamics", "Are we losing customers faster than we win them?", "2 / 13",
             "Starts and stops by calendar month from Subscribers (182 data-quality exclusions removed). Stop types: V voluntary, I involuntary, M migration.")
    header(p)
    slicer_row(p, [("Market", "Market", "Market"), ("Channel", "Channel", "Channel"), ("Rate Plan", "RatePlan", "Rate plan"),
                   ("Date", "Year", "Year")])
    y = kpis(p, [Mx("Starts"), Mx("Stops"), Mx("Net Adds"), Mx("Stop-to-Start Ratio"), Mx("Voluntary Stop Share %"),
                 Mx("Active Base (End of Period)", "Active base (end)")], 208)
    (ya, ha), (yb, hb) = two_rows(y)
    p.add("flow", X0, ya, 1840, ha,
          chart("clusteredColumnChart", [Cx("Date", "MonthStart")], [Mx("Starts"), Mx("Stops")],
                colours={mq("Starts"): BLUE, mq("Stops"): RISK}, y_title="Subscribers"),
          title="Starts and stops by month: stops have exceeded starts since early 2006", filters=[YEARS()])
    c = cols(3)
    p.add("netadds", c[0][0], yb, c[0][1], hb,
          chart("lineChart", [Cx("Date", "MonthStart")], [Mx("Net Adds")], colours={mq("Net Adds"): BLUE}, legend=False),
          title="Net adds by month", filters=[YEARS()])
    p.add("stoptype", c[1][0], yb, c[1][1], hb,
          chart("columnChart", [Cx("Date", "Year")], [Mx("Stops")], series=[Cx("Stop Type", "StopTypeName")]),
          title="Stops by year and stop type", filters=[YEARS()])
    p.add("base_mkt", c[2][0], yb, c[2][1], hb,
          chart("clusteredColumnChart", [Cx("Date", "Year")], [Mx("Active Base (End of Period)", "Active base")],
                series=[Cx("Market", "Market")]),
          title="Active base at year end by market", filters=[YEARS()])
    pages.append(p)

    # 3 ------------------------------------------------------------------ Survival Curves (custom visual)
    p = Page("p03", "Survival Curves", "How long do customers last, by segment?", "3 / 13", NOTE_SAMPLE)
    header(p)
    slicer_row(p, [("Market", "Market", "Market"), ("Channel", "Channel", "Channel"), ("Rate Plan", "RatePlan", "Rate plan"),
                   ("Start Cohort", "StartCohort", "Start cohort")])
    y = kpis(p, [Mx("Visual Sample Subscribers", "Subscribers in curves"), Mx("Survival at 90 Days"), Mx("Survival at 1 Year"),
                 Mx("Survival at 2 Years"), Mx("Survival at 3 Years"), Mx("Median Tenure (Days)", "Median tenure (days)")], 208,
             title="Exact milestones, all subscribers (life table); curve count follows the slicers")
    (ya, ha), (yb, hb) = two_rows(y)
    c = cols(2)
    p.add("km_mkt", c[0][0], ya, c[0][1], ha, survival_visual(("Survival Visual Sample", "Market")),
          title="Survival S(t) by market")
    p.add("km_ch", c[1][0], ya, c[1][1], ha, survival_visual(("Survival Visual Sample", "Channel")),
          title="Survival S(t) by acquisition channel")
    p.add("km_plan", c[0][0], yb, c[0][1], hb, survival_visual(("Survival Visual Sample", "RatePlan"), measure="F"),
          title="Cumulative churn 1 - S(t) by rate plan")
    p.add("na_cohort", c[1][0], yb, c[1][1], hb, survival_visual(("Survival Visual Sample", "StartCohortKey"), measure="H"),
          title="Cumulative hazard H(t), Nelson-Aalen, by start year (2004-2006 starters, observed from day 0)",
          filters=[f_in("Survival Visual Sample", "StartCohortKey", [2004, 2005, 2006])])
    pages.append(p)

    # 4 ------------------------------------------------------------------ Hazard and Anniversary Risk
    p = Page("p04", "Hazard and Anniversary Risk", "When is the risk of stopping highest?", "4 / 13",
             "Daily hazard = stops / subscribers at risk on that tenure day (life table, all subscribers), 95% binomial CI. "
             "Stop rates by tenure band use the exact aggregated survival input and follow the market and channel slicers.")
    header(p)
    slicer_row(p, [("Survival Window", "Window", "Survival window"), ("Market", "Market", "Market (stop rates)"),
                   ("Channel", "Channel", "Channel (stop rates)")], w=300)
    y = kpis(p, [Mx("Stop Rate per 1,000 Subscriber-Days"), Mx("Stops in Tenure Range", "Stops"),
                 Mx("Subscriber-Days at Risk"), Mx("Half-Life (Days)"), Mx("Constant-Hazard Equivalent")], 208)
    (ya, ha), (yb, hb) = two_rows(y)
    p.add("daily", X0, ya, 1840, ha,
          chart("lineChart", TENURE_D, [Mx("Hazard (Group)", "Daily hazard"), Mx("Hazard (Group) Lower 95", "Lower 95%"),
                                        Mx("Hazard (Group) Upper 95", "Upper 95%")],
                colours={mq("Hazard (Group)"): RISK, mq("Hazard (Group) Lower 95"): GREY_CI, mq("Hazard (Group) Upper 95"): GREY_CI},
                line_widths={mq("Hazard (Group)"): 2, mq("Hazard (Group) Lower 95"): 1, mq("Hazard (Group) Upper 95"): 1},
                x_title="Tenure (days)", y_title="Daily hazard"),
          title="Daily hazard over the first three years: spikes at the 1st and 2nd contract anniversaries", filters=[DAYS3Y()])
    c = cols(3)
    p.add("anniv", c[0][0], yb, c[0][1], hb,
          chart("clusteredColumnChart", TENURE_D, [Mx("Hazard (Group)", "Daily hazard")], colours={mq("Hazard (Group)"): RISK},
                legend=False, x_title="Tenure (days)"),
          title="Anniversary window: days 335-395", filters=[f_between("Tenure", "Tenure", 335, 395)])
    p.add("haz_mkt", c[1][0], yb, c[1][1], hb,
          chart("lineChart", TENURE_D, [Mx("Hazard (Group)", "Daily hazard")], series=GROUP_MEMBER, x_title="Tenure (days)"),
          title="Daily hazard by market", filters=[f_in("Compare By", "GroupDim", ["Market"]), DAYS3Y()])
    p.add("band_heat", c[2][0], yb, c[2][1], hb,
          matrix([Cx("Tenure", "TenureBand")], [Cx("Market", "Market")], [Mx("Stop Rate per 1,000 Subscriber-Days", "Stops per 1,000 days")]),
          title="Stops per 1,000 subscriber-days by tenure band and market")
    pages.append(p)

    # 5 ------------------------------------------------------------------ Markets and Channels
    p = Page("p05", "Markets and Channels", "Where and through which channel do we keep customers longest?", "5 / 13",
             NOTE_KM + " Hazard ratio = stop rate of the segment / stop rate of all segments (aggregated survival input).")
    header(p)
    slicer_row(p, [("Survival Window", "Window", "Survival window")], w=300)
    (ya, ha), (yb, hb) = two_rows(208)
    c = cols(2)
    group_curve(p, "s_mkt", "Market", c[0][0], ya, c[0][1], ha, "Survival by market (exact, monthly steps)")
    group_curve(p, "s_ch", "Channel", c[1][0], ya, c[1][1], ha, "Survival by acquisition channel (exact)")
    c = cols(3, widths=[760, 520, 528])
    p.add("milestones", c[0][0], yb, c[0][1], hb,
          table([Cx("Compare By", "GroupDim", "Dimension"), Cx("Compare By", "GroupMember", "Segment"),
                 Mx("Survival at 1 Year", "1-year survival"), Mx("Survival Gap vs All at 1 Year", "Gap vs all"),
                 Mx("Median Tenure (Days)", "Median days"), Mx("Median Tenure Gap vs All (Days)", "Gap (days)")],
                sort=sort_by(col("Compare By", "GroupKeySort"))),
          title="Segment scorecard (milestones from the life table)",
          filters=[f_in("Compare By", "GroupDim", ["Market", "Channel", "Market x Channel"])])
    p.add("hr_seg", c[1][0], yb, c[1][1], hb,
          chart("clusteredBarChart", [Cx("Market", "Market")], [Mx("Hazard Ratio vs All Segments", "Hazard ratio")],
                series=[Cx("Channel", "Channel")]),
          title="Hazard ratio vs all segments (1.0 = average)")
    p.add("img_hr_heat", c[2][0], yb, c[2][1], hb, image("py_05_hazard_ratio_heatmap.png"),
          title="Python: hazard ratio by tenure band (Notebook 05)")
    pages.append(p)

    # 6 ------------------------------------------------------------------ Price and Rate Plan
    p = Page("p06", "Price and Rate Plan", "Does what customers pay change how long they stay?", "6 / 13",
             "Fee gap = average monthly fee of subscribers who stop at a tenure minus those still active there; 95% CI. "
             "Plan and fee-band curves are exact life-table curves. Hazard ratios: piecewise-exponential model (Notebook 07), reference $30-$39.")
    header(p)
    slicer_row(p, [("Market", "Market", "Market"), ("Channel", "Channel", "Channel")])
    kpis(p, [Mx("Average Monthly Fee", "Average monthly fee, all")], 208, w=380, title="All subscribers")
    y = kpis(p, [Mx("Avg Fee of Stoppers", "Stoppers"), Mx("Avg Fee of Survivors", "Still active"),
                 Mx("Fee Gap (Stoppers minus Survivors)", "Fee gap"), Mx("Fee Gap Lower 95", "Gap, lower 95%"),
                 Mx("Fee Gap Upper 95", "Gap, upper 95%")], 208, x=436, w=1444,
             title="At the first contract anniversary (tenure day 365)", filters=[f_in("Tenure", "Tenure", [365])])
    (ya, ha), (yb, hb) = two_rows(y)
    c = cols(2)
    p.add("fees", c[0][0], ya, c[0][1], ha,
          chart("lineChart", TENURE_D, [Mx("Avg Fee of Stoppers", "Stoppers"), Mx("Avg Fee of Survivors", "Still active")],
                colours={mq("Avg Fee of Stoppers"): RISK, mq("Avg Fee of Survivors"): BLUE}, x_title="Tenure (days)",
                y_title="Average monthly fee"),
          title="Average fee of stoppers vs subscribers still active, by tenure day", filters=[DAYS3Y()])
    p.add("gap", c[1][0], ya, c[1][1], ha,
          chart("lineChart", TENURE_D, [Mx("Fee Gap (Stoppers minus Survivors)", "Fee gap"), Mx("Fee Gap Lower 95", "Lower 95%"),
                                        Mx("Fee Gap Upper 95", "Upper 95%")],
                colours={mq("Fee Gap (Stoppers minus Survivors)"): ORANGE, mq("Fee Gap Lower 95"): GREY_CI, mq("Fee Gap Upper 95"): GREY_CI},
                x_title="Tenure (days)", y_title="Fee gap ($)"),
          title="Fee gap with 95% CI around the first anniversary (days 300-430): below zero = stoppers pay less",
          filters=[f_between("Tenure", "Tenure", 300, 430)])
    c = cols(3)
    group_curve(p, "s_plan", "Rate Plan", c[0][0], yb, c[0][1], hb, "Survival by rate plan")
    group_curve(p, "s_fee", "Fee Band", c[1][0], yb, c[1][1], hb, "Survival by fee band")
    p.add("hr_fee", c[2][0], yb, c[2][1], hb,
          chart("clusteredBarChart", [Cx("Hazard Ratios", "Level")], [P("a", "Hazard Ratios", "HR", "Hazard ratio", agg=0)],
                colours={"Sum(Hazard Ratios.HR)": ORANGE}, legend=False, labels=True),
          title="Adjusted hazard ratio by fee band (vs $30-$39)", filters=[f_in("Hazard Ratios", "Factor", ["Fee band"])])
    pages.append(p)

    # 7 ------------------------------------------------------------------ Stop Reasons
    p = Page("p07", "Stop Reasons", "Why do customers leave, and when?", "7 / 13",
             "Cumulative incidence (Aalen-Johansen) shares out the loss by reason and adds up to 1 - S(t). "
             "Cause-specific daily hazards from the life table. V voluntary, I involuntary (credit), M migration.")
    header(p)
    slicer_row(p, [("Survival Window", "Window", "Survival window"), ("Market", "Market", "Market (counts)"),
                   ("Channel", "Channel", "Channel (counts)")], w=300)
    y = kpis(p, [Mx("Voluntary Stops"), Mx("Involuntary Stops"), Mx("Migration Stops"), Mx("Voluntary Stop Share %")], 208)
    (ya, ha), (yb, hb) = two_rows(y)
    c = cols(2)
    p.add("cif", c[0][0], ya, c[0][1], ha,
          chart("stackedAreaChart", TENURE_M, [Mx("Cumulative Incidence Voluntary", "Voluntary"),
                                               Mx("Cumulative Incidence Involuntary", "Involuntary"),
                                               Mx("Cumulative Incidence Migration", "Migration")],
                colours={mq("Cumulative Incidence Voluntary"): ORANGE, mq("Cumulative Incidence Involuntary"): RISK,
                         mq("Cumulative Incidence Migration"): GREY_CI}, x_title="Tenure (months)", y_title="Share of starters lost"),
          title="Cumulative incidence of stopping by reason", filters=[MONTHS36()])
    p.add("cause_haz", c[1][0], ya, c[1][1], ha,
          chart("lineChart", TENURE_D, [Mx("Hazard Voluntary (Group)", "Voluntary"), Mx("Hazard Involuntary (Group)", "Involuntary")],
                colours={mq("Hazard Voluntary (Group)"): ORANGE, mq("Hazard Involuntary (Group)"): RISK}, x_title="Tenure (days)",
                y_title="Daily hazard"),
          title="Cause-specific daily hazards: voluntary stops peak at the anniversary", filters=[DAYS3Y()])
    c = cols(3)
    p.add("vshare", c[0][0], yb, c[0][1], hb,
          chart("clusteredColumnChart", [Cx("Tenure", "TenureBand")], [Mx("Voluntary Share of Stops at Tenure", "Voluntary share")],
                colours={mq("Voluntary Share of Stops at Tenure"): ORANGE}, legend=False, labels=True),
          title="Voluntary share of stops by tenure band")
    p.add("stops_mkt", c[1][0], yb, c[1][1], hb,
          chart("columnChart", [Cx("Market", "Market")], [Mx("Stops")], series=[Cx("Stop Type", "StopTypeName")]),
          title="Stops 2004-2006 by market and stop type")
    p.add("img_cif", c[2][0], yb, c[2][1], hb, image("py_06_cif_by_market.png"),
          title="Python: cumulative incidence by market (Notebook 06)")
    pages.append(p)

    # 8 ------------------------------------------------------------------ Cohorts and Trends
    p = Page("p08", "Cohorts and Trends", "Is retention getting better or worse?", "8 / 13",
             "Window curves use only stops observed in that calendar year (left truncation at the window start). "
             "Pre-2004 start cohorts enter the data late, so their curves start at the tenure they had on 1 Jan 2004.")
    header(p)
    slicer_row(p, [("Market", "Market", "Market (starts, stops)"), ("Channel", "Channel", "Channel (starts, stops)")], w=300)
    y = kpis(p, [Mx("Starts"), Mx("Starts YoY %"), Mx("Stops"), Mx("Stops YoY %"), Mx("Net Growth Rate %")], 208,
             title="2006 compared with 2005", filters=[f_in("Date", "Year", [2006])])
    (ya, ha), (yb, hb) = two_rows(y)
    c = cols(2)
    p.add("win", c[0][0], ya, c[0][1], ha,
          chart("lineChart", TENURE_M, [Mx("Survival")], series=[Cx("Survival Window", "Window")], x_title="Tenure (months)",
                y_title="Still subscribed", y_start=0),
          title="Survival by calendar window: risk rose in 2006",
          filters=[f_in("Survival Window", "WindowKey", ["2004", "2005", "2006"]), MONTHS36()])
    group_curve(p, "s_cohort", "Start Cohort", c[1][0], ya, c[1][1], ha, "Survival by start year (cohort)")
    c = cols(3)
    p.add("yr", c[0][0], yb, c[0][1], hb,
          chart("clusteredColumnChart", [Cx("Date", "Year")], [Mx("Starts"), Mx("Stops")],
                colours={mq("Starts"): BLUE, mq("Stops"): RISK}, labels=True),
          title="Starts and stops by year", filters=[YEARS()])
    p.add("img_h365", c[1][0], yb, c[1][1], hb, image("py_04_hazard365_calendar.png"),
          title="Python: 365-day hazard over calendar time (Notebook 04)")
    p.add("img_win", c[2][0], yb, c[2][1], hb, image("py_09_calendar_window_hazards.png"),
          title="Python: hazard by calendar window and tenure band (Notebook 09)")
    pages.append(p)

    # 9 ------------------------------------------------------------------ Customer Value
    p = Page("p09", "Customer Value", "What is the base worth and where is value concentrated?", "9 / 13",
             "Expected customer-days = area under the survival curve (RMST). Revenue per start = average fee x expected days / 30.4, "
             "discounted at the selected annual rate. Expected 12-month revenue and revenue at risk are per active subscriber (Notebook 10).")
    header(p)
    slicer_row(p, [("Param Horizon", "Horizon Days", "Horizon (days)"), ("Param Discount Rate", "Discount Rate", "Discount rate"),
                   ("Market", "Market", "Market (active base)"), ("Channel", "Channel", "Channel (active base)")])
    y = kpis(p, [Mx("Expected Customer-Days in Year 1", "Expected days, year 1"), Mx("Expected Revenue per Start to Horizon", "Revenue per start"),
                 Mx("Year-Two Revenue per Start"), Mx("Discounted Revenue per Start to Horizon", "Discounted per start"),
                 Mx("Expected Revenue 12m", "Expected revenue, 12m"), Mx("Revenue at Risk 12m", "Revenue at risk, 12m")], 208)
    (ya, ha), (yb, hb) = two_rows(y)
    c = cols(2)
    p.add("value_seg", c[0][0], ya, c[0][1], ha,
          table([Cx("Compare By", "GroupDim", "Dimension"), Cx("Compare By", "GroupMember", "Segment"),
                 Mx("Expected Customer-Days in Year 1", "Days, year 1"), Mx("Expected Revenue per Start to Horizon", "Revenue per start"),
                 Mx("Year-Two Revenue per Start", "Year-two revenue"), Mx("Discounted Revenue per Start to Horizon", "Discounted")],
                sort=sort_by(col("Compare By", "GroupKeySort"))),
          title="Value of a new subscriber by segment (selected horizon)",
          filters=[f_in("Compare By", "GroupDim", ["Market", "Channel", "Rate Plan"])])
    p.add("value_tier", c[1][0], ya, c[1][1], ha,
          chart("clusteredBarChart", [Cx("Subscriber Analytics", "ValueTier")],
                [Mx("Expected Revenue 12m", "Expected revenue"), Mx("Revenue at Risk 12m", "Revenue at risk")],
                colours={mq("Expected Revenue 12m"): BLUE, mq("Revenue at Risk 12m"): RISK}, labels=True, units=1000000),
          title="Active base: expected revenue and revenue at risk by value tier, next 12 months")
    c = cols(3)
    p.add("img_pareto", c[0][0], yb, c[0][1], hb, image("py_10_yr2_revenue_pareto.png"),
          title="Python: year-two revenue concentration (Notebook 10)")
    p.add("img_front", c[1][0], yb, c[1][1], hb, image("py_10_monetisation_frontier.png"),
          title="Python: monetisation frontier, fee vs tenure (Notebook 10)")
    p.add("img_vps", c[2][0], yb, c[2][1], hb, image("py_10_value_per_start.png"),
          title="Python: value per start by segment (Notebook 10)")
    pages.append(p)

    # 10 ----------------------------------------------------------------- Survival Drivers
    p = Page("p10", "Survival Drivers", "What drives survival once everything else is held equal?", "10 / 13",
             "Adjusted hazard ratios from a piecewise-exponential (Cox-equivalent) model with market, channel, fee band and start cohort "
             "(Notebook 07); below 1 = customers stay longer than the reference. Hypothesis tests from Notebooks 02-10.")
    header(p)
    y = kpis(p, [Mx("Hypotheses Supported"), Mx("Hypotheses Partly Supported")], 112, w=600)
    (ya, ha), (yb, hb) = two_rows(y)
    c = cols(3)
    p.add("hr", c[0][0], ya, c[0][1], ha,
          chart("clusteredBarChart", [Cx("Hazard Ratios", "FactorLevel")], [P("a", "Hazard Ratios", "HR", "Hazard ratio", agg=0)],
                colours={"Sum(Hazard Ratios.HR)": BLUE}, legend=False, labels=True,
                sort=sort_by(col("Hazard Ratios", "FactorLevel"))),
          title="Adjusted hazard ratios (1.0 = reference level)")
    p.add("img_forest", c[1][0], ya, c[1][1], ha, image("py_07_hazard_ratio_forest.png"),
          title="Python: forest plot with 95% CIs (Notebook 07)")
    p.add("img_fits", c[2][0], ya, c[2][1], ha, image("py_08_whole_curve_fits.png"),
          title="Python: parametric fits and tail extrapolation (Notebook 08)")
    p.add("verdicts", X0, yb, 1840, hb,
          table([Cx("Hypothesis Verdicts", "HypothesisId", "ID"), Cx("Hypothesis Verdicts", "Verdict"),
                 Cx("Hypothesis Verdicts", "Hypothesis"), Cx("Hypothesis Verdicts", "Evidence")],
                sort=sort_by(col("Hypothesis Verdicts", "HypothesisId")), font=10,
                widths={"Hypothesis Verdicts.HypothesisId": 40, "Hypothesis Verdicts.Verdict": 120,
                        "Hypothesis Verdicts.Hypothesis": 470, "Hypothesis Verdicts.Evidence": 1150}),
          title="Hypothesis verdicts and evidence")
    pages.append(p)

    # 11 ----------------------------------------------------------------- Forecast and Risk
    p = Page("p11", "Forecast and Risk", "How many customers and how much revenue will we lose next year?", "11 / 13",
             "2007 forecast: survival model on the end-2006 base plus new starts (Notebook 11). Pessimistic = rising risk, starts 20% below 2006; "
             "optimistic = easing risk, 2005-level starts (more stops, larger base). Risk tiers: Notebook 12. Slicers filter risk visuals only.")
    header(p)
    slicer_row(p, [("Forecast", "Scenario", "Forecast scenario"), ("Market", "Market", "Market (risk)"),
                   ("Channel", "Channel", "Channel (risk)")], w=300)
    y = kpis(p, [Mx("Forecast Stops 2007", "Forecast stops 2007"), Mx("Forecast Revenue 2007", "Forecast revenue 2007"),
                 Mx("Forecast Active Base End 2007", "Base at end 2007"), Mx("Forecast Net Change in Base 2007", "Net change in base"),
                 Mx("Expected Stops 12m", "Expected stops, scored base"), Mx("Revenue at Risk 12m", "Revenue at risk, 12m")], 208)
    (ya, ha), (yb, hb) = two_rows(y)
    c = cols(3, widths=[912, 448, 448])
    p.add("fc", c[0][0], ya, c[0][1], ha,
          chart("lineChart", [Cx("Forecast", "MonthStart")], [Mx("Forecast Stops 2007", "Stops")], series=[Cx("Forecast", "Scenario")],
                y_title="Stops per month"),
          title="Forecast stops by month, 2007, by scenario")
    p.add("fc_base", c[1][0], ya, c[1][1], ha,
          chart("clusteredColumnChart", [Cx("Forecast", "Scenario")], [Mx("Forecast Active Base End 2007", "Base at end 2007")],
                colours={mq("Forecast Active Base End 2007"): BLUE}, legend=False, labels=True, units=1000000,
                extra_objects={"labels": [{"properties": {"show": b(True), "fontSize": num(10), "color": color(INK),
                                                          "labelDisplayUnits": num(1000000), "labelPrecision": lit("2L")}}]}),
          title="Active base at end 2007 by scenario")
    p.add("tier", c[2][0], ya, c[2][1], ha,
          chart("clusteredColumnChart", [Cx("Subscriber Analytics", "RiskTier")], [Mx("Revenue at Risk 12m", "Revenue at risk")],
                colours={mq("Revenue at Risk 12m"): RISK}, legend=False, labels=True, units=1000000),
          title="Revenue at risk by risk tier, next 12m")
    c = cols(3, widths=[700, 676, 432])
    p.add("tier_value", c[0][0], yb, c[0][1], hb,
          matrix([Cx("Subscriber Analytics", "RiskTier")], [Cx("Subscriber Analytics", "ValueTier")], [Mx("Scored Subscribers", "Subscribers")]),
          title="Active subscribers by risk tier and value tier")
    p.add("protect", c[1][0], yb, c[1][1], hb,
          table([Cx("Market", "Market"), Cx("Channel", "Channel"), Mx("Protect Now Subscribers", "Protect now"),
                 Mx("Protect Now Revenue at Risk", "Revenue at risk"), Mx("High-Risk Share %", "High-risk share")],
                sort=sort_by(meas(M, "Protect Now Revenue at Risk"), desc=True)),
          title="Protect now: high risk and high value, by segment")
    p.add("img_bt", c[2][0], yb, c[2][1], hb, image("py_12_backtest_calibration.png"),
          title="Python: back-test calibration (Notebook 12)")
    pages.append(p)

    # 12 ----------------------------------------------------------------- Retention Test Planner
    p = Page("p12", "Retention Test Planner", "How big and how long must a retention test be?", "12 / 13",
             "Schoenfeld sample size for a two-arm test (two-sided 5%, 80% power). Lan-DeMets O'Brien-Fleming boundaries for three equally "
             "spaced looks. Notebook 12 also sized a non-inferiority test (margin HR 1.10: 3,457 stops) and found cluster randomisation "
             "by market x channel impractical (design effect 3,390x).")
    header(p)
    slicer_row(p, [("Param Target Hazard Ratio", "Target Hazard Ratio", "Target hazard ratio"),
                   ("Param Horizon", "Horizon Days", "Follow-up (days)"), ("Market", "Market", "Market"),
                   ("Channel", "Channel", "Channel")])
    y = kpis(p, [Mx("Control Stop Probability"), Mx("Treatment Stop Probability"), Mx("Stops Avoided per 1,000"),
                 Mx("Required Stops for Test"), Mx("Required Subscribers for Test")], 208)
    (ya, ha), (yb, hb) = two_rows(y)
    c = cols(2, widths=[1240, 584])
    T = "Test Sizes"
    p.add("sizes", c[0][0], ya, c[0][1], ha,
          table([Cx(T, "Population"), Cx(T, "ControlStopProbability", "Control stop prob."),
                 Cx(T, "TargetHazardRatio", "Target HR"), Cx(T, "StopsNeeded", "Stops needed"),
                 Cx(T, "SubscribersNeeded", "Subscribers needed"), Cx(T, "StopsAvoidedPer1000", "Stops avoided / 1,000")]),
          title="Pre-computed test sizes for the main target populations (Notebook 12)")
    SB = "Sequential Boundaries"
    p.add("bounds", c[1][0], ya, c[1][1], ha,
          chart("clusteredColumnChart", [Cx(SB, "Look")], [P("a", SB, "ZBoundary", "Z boundary", agg=0)],
                colours={"Sum(Sequential Boundaries.ZBoundary)": BLUE}, legend=False, labels=True, x_title="Interim look"),
          title="Stop early only if |Z| exceeds the boundary")
    c = cols(2, widths=[1240, 584])
    p.add("bounds_tbl", c[0][0], yb, c[0][1], hb,
          table([Cx(SB, "Look"), Cx(SB, "InformationFraction", "Information fraction"),
                 Cx(SB, "CumulativeAlphaSpent", "Cumulative alpha spent"), Cx(SB, "ZBoundary", "Z boundary"),
                 Cx(SB, "NominalP", "Nominal p")]),
          title="Group-sequential design: O'Brien-Fleming spending")
    p.add("howto", c[1][0], yb, c[1][1], hb, textbox([
        [("How to use this page", ts(15, INK, True))],
        [("1. Pick the hazard ratio the retention offer should achieve (0.85 = 15% fewer stops).", ts(13))],
        [("2. Pick the follow-up period and the target segment with the slicers.", ts(13))],
        [("3. The cards show the stops and subscribers needed in total, both arms.", ts(13))],
        [("4. Randomise individuals within market and channel; check at three looks against the boundaries.", ts(13))],
    ]), vco={"padding": [{"properties": {k: num(16) for k in ("top", "bottom", "left", "right")}}]})
    pages.append(p)

    # 13 ----------------------------------------------------------------- Method and Data Quality
    p = Page("p13", "Method and Data Quality", "Can we trust these numbers?", "13 / 13",
             "Naive = treating every subscriber as observed from day 0, ignoring that pre-2004 stops are missing. "
             "Every DAX measure is re-computed independently in Python from the raw files (_DaxValidation).")
    header(p)
    y = kpis(p, [Mx("Truncation Date", "Observation starts"), Mx("Censor Date", "Censor date"), Mx("Left-Truncated Share %", "Left-truncated subscribers"),
                 Mx("Excluded Subscribers (DQ)", "Excluded (data quality)"), Mx("Visual Sample Subscribers", "Visual sample size")],
             112, w=1460)
    kpis(p, [Mx("Truncation Bias %", "Naive vs corrected hazard, day 100")], 112, x=1516, w=364,
         filters=[f_in("Tenure", "Tenure", [100])])
    (ya, ha), (yb, hb) = two_rows(y)
    c = cols(2)
    p.add("naive", c[0][0], ya, c[0][1], ha,
          chart("lineChart", TENURE_M, [Mx("Survival")], series=[Cx("Survival Window", "Window")], x_title="Tenure (months)",
                y_title="Still subscribed", y_start=0),
          title="Why the correction matters: naive survival overstates retention",
          filters=[f_in("Survival Window", "WindowKey", ["All", "Naive"]), MONTHS36()])
    p.add("naive_h", c[1][0], ya, c[1][1], ha,
          chart("lineChart", TENURE_D, [Mx("Hazard", "Corrected hazard"), Mx("Naive Hazard", "Naive hazard")],
                colours={mq("Hazard"): RISK, mq("Naive Hazard"): GREY_CI}, x_title="Tenure (days)", y_title="Daily hazard"),
          title="Corrected vs naive daily hazard, first year", filters=[f_between("Tenure", "Tenure", 0, 365)])
    c = cols(3)
    p.add("dq", c[0][0], yb, c[0][1], hb,
          table([Cx("DQ Exclusions", "ExclusionReason", "Reason"), P("a", "DQ Exclusions", "SubscriberId", "Subscribers", agg=5)]),
          title="Data-quality register: excluded records")
    p.add("valid", c[1][0], yb, c[1][1], hb, textbox([
        [("Validation record", ts(15, INK, True))],
        [("131 of 131 measures reproduced in Python; 28,713 of 28,713 checks agree within 1e-9.", ts(13))],
        [("All 18 table totals reconciled; independent Kaplan-Meier check agrees to 1e-15.", ts(13))],
        [("5 defects found and fixed during validation (logged in _DaxValidation\\defect_log.csv).", ts(13))],
        [("Python results (Notebooks 01-13) reconcile with Power BI: expected stops 726,921 and revenue at risk $183.09M in both.", ts(13))],
    ]), vco={"padding": [{"properties": {k: num(16) for k in ("top", "bottom", "left", "right")}}]})
    p.add("img_prec", c[2][0], yb, c[2][1], hb, image("py_03_hazard_precision_vs_at_risk.png"),
          title="Python: hazard precision vs number at risk (Notebook 03)")
    pages.append(p)

    # 14 ----------------------------------------------------------------- Segment Detail (drill-through)
    p = Page("p14", "Segment Detail", "Everything about one market (right-click a market > Drill through)", "Drill-through", NOTE_SAMPLE)
    header(p)
    fid = "Filter" + hid("drill", "market")[:20] + "0000"
    p.extra = {"filterConfig": {"filters": [{"name": fid, "field": col("Market", "Market"), "type": "Categorical",
                                             "howCreated": "Drillthrough"}]},
               "pageBinding": {"name": "Pod", "type": "Drillthrough",
                               "parameters": [{"name": "Param_" + fid, "boundFilter": fid, "fieldExpr": col("Market", "Market")}]},
               "visibility": "HiddenInViewMode"}
    p.add("back", 1700, 112, 180, 48, {"visualType": "actionButton", "objects": {
        "icon": [{"properties": {"shapeType": s("back")}, "selector": {"id": "default"}}],
        "text": [{"properties": {"show": b(True), "text": s("Back"), "fontColor": color("#FFFFFF"), "fontSize": num(14)},
                  "selector": {"id": "default"}}],
        "fill": [{"properties": {"show": b(True), "fillColor": color(INK), "transparency": num(0)}, "selector": {"id": "default"}}]},
        "visualContainerObjects": {"visualLink": [{"properties": {"show": b(True), "type": s("Back")}}]}})
    y = kpis(p, [Mx("Active Subscribers"), Mx("Stops"), Mx("Average Monthly Fee"), Mx("Stop Rate per 1,000 Subscriber-Days"),
                 Mx("Revenue at Risk 12m"), Mx("High-Risk Share %")], 176)
    (ya, ha), (yb, hb) = two_rows(y)
    c = cols(2)
    p.add("km_ch", c[0][0], ya, c[0][1], ha, survival_visual(("Survival Visual Sample", "Channel")),
          title="Survival by channel within the selected market")
    p.add("band", c[1][0], ya, c[1][1], ha,
          chart("clusteredColumnChart", [Cx("Tenure", "TenureBand")], [Mx("Stop Rate per 1,000 Subscriber-Days", "Stops per 1,000 days")],
                colours={mq("Stop Rate per 1,000 Subscriber-Days"): RISK}, legend=False, labels=True),
          title="Stop rate by tenure band")
    p.add("flow", c[0][0], yb, c[0][1], hb,
          chart("clusteredColumnChart", [Cx("Date", "MonthStart")], [Mx("Starts"), Mx("Stops")],
                colours={mq("Starts"): BLUE, mq("Stops"): RISK}),
          title="Starts and stops by month", filters=[YEARS()])
    p.add("tier", c[1][0], yb, c[1][1], hb,
          chart("clusteredColumnChart", [Cx("Subscriber Analytics", "RiskTier")], [Mx("Scored Subscribers", "Subscribers"), ],
                colours={mq("Scored Subscribers"): BLUE}, legend=False, labels=True),
          title="Active subscribers by risk tier")
    pages.append(p)

    # 15 ----------------------------------------------------------------- Glossary
    p = Page("p15", "Glossary", "What do the terms mean?", "Reference", None)
    header(p)
    terms = [
        ("Survival S(t)", "Share of new subscribers still active t days after starting."),
        ("Kaplan-Meier", "Standard estimator of S(t) that uses every subscriber, including those still active (censored)."),
        ("Left truncation", "Stops before 1 Jan 2004 are not in the data, so older subscribers only count from the tenure they had on that date."),
        ("Censoring", "Subscribers still active on 28 Dec 2006: we know they lasted at least that long."),
        ("Hazard", "Chance that a subscriber at a given tenure stops on that day."),
        ("Cumulative hazard H(t)", "Running total of daily hazards (Nelson-Aalen); grows faster when risk is high."),
        ("Median tenure", "Tenure by which half of new subscribers have stopped."),
        ("Hazard ratio", "Risk of one group divided by a reference group; 1.2 = 20% more likely to stop at any tenure."),
        ("Log-rank test", "Tests whether survival curves of groups differ by more than chance."),
        ("Cumulative incidence", "Share of starters lost to each stop reason by tenure t; reasons add up to 1 - S(t)."),
        ("RMST / expected days", "Area under the survival curve: average days a new subscriber stays within a horizon."),
        ("Revenue at risk", "Fee revenue expected to be lost in the next 12 months from subscribers' stop probabilities."),
        ("Risk tier", "Active subscribers grouped by 12-month stop probability (Low, Medium, High, Very high)."),
        ("Protect now", "High or very-high risk subscribers in the top value tiers: the first target list."),
        ("Group-sequential test", "Retention test with planned interim looks; stop early only past the boundary."),
        ("Visual sample", "Stratified 2% of subscribers behind the interactive custom survival visual."),
    ]
    half = (len(terms) + 1) // 2
    for i, chunk in enumerate([terms[:half], terms[half:]]):
        runs = []
        for t, d in chunk:
            runs.append([(t, ts(19, INK, True))])
            runs.append([(d, ts(16, MUTED))])
            runs.append([(" ", ts(10, MUTED))])
        p.add(f"gloss{i}", X0 + i * 928, 120, 912, 900, textbox(runs),
              vco={"padding": [{"properties": {k: num(20) for k in ("top", "bottom", "left", "right")}}]})
    pages.append(p)
    return pages


# ============================================================================== writers
PY_IMAGES = ["05_hazard_ratio_heatmap", "06_cif_by_market", "04_hazard365_calendar", "09_calendar_window_hazards",
             "10_yr2_revenue_pareto", "10_monetisation_frontier", "10_value_per_start", "07_hazard_ratio_forest",
             "08_whole_curve_fits", "12_backtest_calibration", "03_hazard_precision_vs_at_risk"]


def write_theme():
    theme = {
        "name": THEME,
        "dataColors": PAL,
        "good": "#1baf7a", "neutral": "#eda100", "bad": RISK,
        "maximum": RISK, "center": "#F5C6C6", "minimum": "#FFFFFF",
        "foreground": INK, "foregroundNeutralSecondary": MUTED, "background": "#FFFFFF", "tableAccent": RED,
        "textClasses": {
            "callout": {"fontSize": 26, "fontFace": "Segoe UI Semibold", "color": INK},
            "title": {"fontSize": 13, "fontFace": "Segoe UI Semibold", "color": INK},
            "header": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": INK},
            "label": {"fontSize": 11, "fontFace": "Segoe UI", "color": MUTED},
        },
        "visualStyles": {
            "*": {"*": {
                "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                "border": [{"show": True, "color": {"solid": {"color": "#DDDDDD"}}, "radius": 6}],
                "title": [{"show": True, "fontColor": {"solid": {"color": INK}}, "fontSize": 13, "fontFamily": "Segoe UI Semibold"}],
                "padding": [{"top": 8, "bottom": 8, "left": 12, "right": 12}],
                "dropShadow": [{"show": False}],
            }},
            "page": {"*": {
                "background": [{"color": {"solid": {"color": "#F2F2F2"}}, "transparency": 0}],
                "outspace": [{"color": {"solid": {"color": "#F2F2F2"}}, "transparency": 0}],
            }},
        },
    }
    RES.mkdir(parents=True, exist_ok=True)
    for old in RES.glob("SurvivalRed-*.json"):
        old.unlink()
    (RES / THEME).write_text(json.dumps(theme, indent=2), encoding="utf-8")


def write_report_json():
    path = DEF / "report.json"
    rep = json.loads(path.read_text(encoding="utf-8"))
    base = rep["themeCollection"]["baseTheme"]
    rep["themeCollection"]["customTheme"] = {"name": THEME, "reportVersionAtImport": base["reportVersionAtImport"],
                                             "type": "RegisteredResources"}
    items = [{"name": THEME, "path": THEME, "type": "CustomTheme"}]
    for img in PY_IMAGES:
        fn = f"py_{img}.png"
        shutil.copyfile(IMAGES / f"{img}.png", RES / fn)
        items.append({"name": fn, "path": fn, "type": "Image"})
    rep["resourcePackages"] = [r for r in rep["resourcePackages"] if r["type"] != "RegisteredResources"]
    rep["resourcePackages"].append({"name": "RegisteredResources", "type": "RegisteredResources", "items": items})
    path.write_text(json.dumps(rep, indent=2), encoding="utf-8")


def write_pages(pages: list[Page]):
    for d in PAGES.iterdir():
        if d.is_dir():
            shutil.rmtree(d)
    for p in pages:
        pd_ = PAGES / p.name
        (pd_ / "visuals").mkdir(parents=True)
        page = {"$schema": PAGE_SCHEMA, "name": p.name, "displayName": p.title, "displayOption": "FitToPage",
                "height": H, "width": W}
        page.update(p.extra)
        (pd_ / "page.json").write_text(json.dumps(page, indent=2), encoding="utf-8")
        for v in p.visuals:
            vd = pd_ / "visuals" / v["name"]
            vd.mkdir()
            (vd / "visual.json").write_text(json.dumps(v, indent=2), encoding="utf-8")
    meta = {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
            "pageOrder": [p.name for p in pages], "activePageName": pages[0].name}
    (PAGES / "pages.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


def main():
    pages = build_pages()
    write_theme()
    write_report_json()
    write_pages(pages)
    n = sum(len(p.visuals) for p in pages)
    print(f"{len(pages)} pages, {n} visuals written")
    for p in pages:
        print(f"  {p.name}  {p.title}  ({len(p.visuals)} visuals)")


if __name__ == "__main__":
    main()
