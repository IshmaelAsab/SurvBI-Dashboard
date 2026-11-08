"""Reconcile Power BI reference values (reference/*.csv) against the Python engine (dax_engine.py).

Tolerance: |python - powerbi| <= TOL * max(1, |powerbi|)  (relative 1e-9 with an absolute floor of 1e-9).
Text and dates must match exactly; BLANK must match BLANK.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from dax_engine import MEASURES, TENURE_BANDS, Ctx, Engine, evaluate

HERE = Path(__file__).resolve().parent
REF = HERE / "reference"
RESULTS = HERE / "results"
TOL = 1e-9

GRAIN = {"Year", "YearMonth", "Market", "Channel", "RatePlan", "FeeBand", "StartCohort", "StopTypeName", "Tenure",
         "TenureBand", "WindowKey", "GroupDim", "GroupMember", "GroupKey", "Horizon Days", "Target Hazard Ratio",
         "Discount Rate", "Min At Risk", "RiskTier", "Scenario", "IsTotal"}


def is_blank(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v)) or (isinstance(v, str) and v == "")


def context(row: pd.Series) -> Ctx:
    kw: dict = {}
    if "Year" in row:
        y = int(row["Year"])
        kw.update(date_from=pd.Timestamp(y, 1, 1), date_to=pd.Timestamp(y, 12, 31))
    if "YearMonth" in row:
        a = pd.Timestamp(row["YearMonth"] + "-01")
        kw.update(date_from=a, date_to=a + pd.offsets.MonthEnd(0))
    if "Tenure" in row:
        kw["tenures"] = (int(row["Tenure"]),)
    if "TenureBand" in row:
        lo, hi = TENURE_BANDS[row["TenureBand"]]
        kw["tenures"] = tuple(range(lo, hi + 1))
    simple = {"Market": "market", "Channel": "channel", "RatePlan": "plan", "FeeBand": "feeband", "StartCohort": "cohort",
              "StopTypeName": "stoptype", "WindowKey": "window", "GroupDim": "group_dim", "GroupMember": "group_member",
              "GroupKey": "group_key"}
    for col, attr in simple.items():
        if col in row and not is_blank(row[col]):
            kw[attr] = str(row[col])
    if "Horizon Days" in row:
        kw["horizon"] = int(row["Horizon Days"])
    if "Target Hazard Ratio" in row:
        kw["target_hr"] = float(row["Target Hazard Ratio"])
    if "Discount Rate" in row:
        kw["discount"] = float(row["Discount Rate"])
    if "Min At Risk" in row:
        kw["min_at_risk"] = int(row["Min At Risk"])
    if "RiskTier" in row:   # a blank tier is the blank member: subscribers with no score (stopped)
        kw["risk_tier"] = "(blank)" if is_blank(row["RiskTier"]) else str(row["RiskTier"])
    if "Scenario" in row and not is_blank(row["Scenario"]) and not (str(row.get("IsTotal", "")).lower() == "true"):
        kw["scenario"] = str(row["Scenario"])
    return Ctx(**kw)


def compare(pbi, py) -> tuple[bool, float | None, float | None]:
    if is_blank(pbi) and is_blank(py):
        return True, 0.0, 0.0
    if is_blank(pbi) or is_blank(py):
        return False, None, None
    if isinstance(py, pd.Timestamp):
        return pd.Timestamp(pbi).normalize() == py.normalize(), 0.0, 0.0
    if isinstance(py, str):
        return str(pbi) == py, 0.0, 0.0
    a, b = float(py), float(pbi)
    d = abs(a - b)
    return d <= TOL * max(1.0, abs(b)), d, (d / abs(b) if b else d)


def run(engine: Engine, files=None) -> dict[str, pd.DataFrame]:
    checks = []
    for f in sorted(REF.glob("R*.csv")):
        if files and f.stem not in files:
            continue
        df = pd.read_csv(f, keep_default_na=True, dtype={"YearMonth": str})
        grain = [c for c in df.columns if c in GRAIN]
        measures = [c for c in df.columns if c not in GRAIN or c in MEASURES]
        measures = [m for m in measures if m in MEASURES and not (m in GRAIN and m not in MEASURES)]
        for i, row in df.iterrows():
            ctx = context(row[grain])
            label = "; ".join(f"{g}={row[g]}" for g in grain) or "(no filter)"
            for m in measures:
                pbi = row[m]
                try:
                    py = evaluate(engine, m, ctx)
                    err = ""
                except Exception as e:  # engine defect
                    py, err = None, f"{type(e).__name__}: {e}"
                ok, d, r = compare(pbi, py)
                checks.append({"query": f.stem, "row": i, "context": label, "measure": m,
                               "powerbi": None if is_blank(pbi) else pbi, "python": py, "abs_diff": d, "rel_diff": r,
                               "pass": ok and not err, "error": err})
    checks = pd.DataFrame(checks)
    catalog = pd.DataFrame(json.loads((REF / "measures_catalog.json").read_text()))
    score = (checks.groupby("measure")
             .agg(checks=("pass", "size"), passed=("pass", "sum"), max_abs_diff=("abs_diff", "max"),
                  max_rel_diff=("rel_diff", "max"), queries=("query", lambda s: ", ".join(sorted(set(s)))))
             .reset_index())
    score["pass_rate"] = score["passed"] / score["checks"]
    score = catalog[["name", "displayFolder", "isHidden"]].rename(columns={"name": "measure"}).merge(score, on="measure", how="left")
    score["covered"] = score["checks"].fillna(0) > 0
    score["status"] = np.where(~score["covered"], "NOT COVERED", np.where(score["pass_rate"] == 1, "PASS", "FAIL"))
    nonblank = checks.assign(nonblank=checks["powerbi"].notna()).groupby("measure")["nonblank"].sum()
    score["nonblank_checks"] = score["measure"].map(nonblank).fillna(0).astype(int)
    coverage = pd.DataFrame({
        "measures_in_model": [len(catalog)], "measures_covered": [int(score["covered"].sum())],
        "measures_passing": [int((score["status"] == "PASS").sum())], "total_checks": [len(checks)],
        "checks_passing": [int(checks["pass"].sum())], "tolerance": [TOL]})
    return {"checks": checks, "scorecard": score.sort_values(["status", "displayFolder", "measure"]),
            "discrepancies": checks.loc[~checks["pass"]], "coverage": coverage}


def save(res: dict[str, pd.DataFrame], tag: str = "") -> None:
    RESULTS.mkdir(exist_ok=True)
    res["scorecard"].to_csv(RESULTS / f"scorecard{tag}.csv", index=False)
    res["discrepancies"].to_csv(RESULTS / f"discrepancies{tag}.csv", index=False)
    res["coverage"].to_csv(RESULTS / f"coverage{tag}.csv", index=False)
    res["checks"].astype({"powerbi": str, "python": str}).to_parquet(RESULTS / f"all_checks{tag}.parquet", index=False)
