"""Rebuild the Power BI data layer in Python from the offline extract (data/raw).

Mirrors the SQL rules in _staging/sql exactly:
  subscribers.sql, dq_exclusions.sql, _base.sql + survival_input.sql / survival_curve.sql / survival_visual_feed.sql
Arithmetic is done in IEEE double precision; month floors use integer arithmetic (SQL decimal semantics).
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CACHE = Path(__file__).resolve().parent / "cache"

TRUNCATION = pd.Timestamp("2004-01-01")
CENSOR = pd.Timestamp("2006-12-28")
WINDOWS = {  # key: (W0, W1)
    "All": (pd.Timestamp("2004-01-01"), CENSOR),
    "2004": (pd.Timestamp("2004-01-01"), pd.Timestamp("2004-12-31")),
    "2005": (pd.Timestamp("2005-01-01"), pd.Timestamp("2005-12-31")),
    "2006": (pd.Timestamp("2006-01-01"), CENSOR),
    "Naive": (pd.Timestamp("1900-01-01"), CENSOR),
}
FEE_BANDS = {1: "Under $30", 2: "$30-$39", 3: "$40-$49", 4: "$50-$69", 5: "$70-$99", 6: "$100+"}
COHORTS = {1999: "Before 2000", 2001: "2000-2001", 2003: "2002-2003", 2004: "2004", 2005: "2005", 2006: "2006"}
SEG = ["Market", "Channel", "RatePlan", "FeeBandKey", "StartCohortKey"]
GROUP_SETS = [("All", []), ("Market", ["Market"]), ("Channel", ["Channel"]), ("Rate Plan", ["RatePlan"]),
              ("Fee Band", ["FeeBandKey"]), ("Start Cohort", ["StartCohortKey"]), ("Market x Channel", ["Market", "Channel"])]


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def verify_raw(tables=("Subscribers", "Calendar")) -> pd.DataFrame:
    """Check row counts and SHA-256 of the raw files against data/raw/_manifest.csv."""
    man = pd.read_csv(RAW / "_manifest.csv")
    out = []
    for t in tables:
        m = man.loc[man["table"] == t].iloc[0]
        p = RAW / m["file"]
        out.append({"table": t, "manifest_rows": int(m["rows"]), "manifest_sha256": m["sha256"],
                    "file_sha256": file_sha256(p), "sha256_match": file_sha256(p) == m["sha256"]})
    return pd.DataFrame(out)


def load_subscribers_raw() -> pd.DataFrame:
    df = pd.read_csv(RAW / "Subscribers.tsv", sep="\t", engine="pyarrow",
                     dtype={"SubscriberId": "int64", "RatePlan": "string", "MonthlyFee": "float64", "Market": "string",
                            "Channel": "string", "StopType": "string", "Tenure": "float64", "IsActive": "int64"})
    df["Tenure"] = df["Tenure"].astype("Int64")   # 144 rows have no tenure (all lack a start date: DQ-excluded)
    for c in ("StartDate", "StopDate"):
        df[c] = pd.to_datetime(df[c], errors="coerce")
    df["StopType"] = df["StopType"].where(df["StopType"].str.strip().fillna("") != "", pd.NA)
    return df


def month_floor(days: np.ndarray) -> np.ndarray:
    """FLOOR(days / 30.4) with exact decimal semantics: floor(days * 10 / 304)."""
    return np.floor_divide(days.astype(np.int64) * 10, 304)


def build_subscribers(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """subscribers.sql + dq_exclusions.sql."""
    dq_mask = (raw["StartDate"].isna() | (raw["Tenure"] < 0)).fillna(True).astype(bool)
    dq = raw.loc[dq_mask].copy()
    dq["ExclusionReason"] = np.where(dq["StartDate"].isna(), "Missing start date", "Stop before start (negative tenure)")
    s = raw.loc[~dq_mask].copy().reset_index(drop=True)
    s["Tenure"] = s["Tenure"].astype("int64")
    s["StopFlag"] = 1 - s["IsActive"]
    s["EntryTenure"] = np.where(s["StartDate"] >= TRUNCATION, 0, (TRUNCATION - s["StartDate"]).dt.days).astype("int64")
    s["IsLeftTruncated"] = (s["StartDate"] < TRUNCATION).astype("int64")
    y = s["StartDate"].dt.year
    s["StartYear"] = y.astype("int64")
    s["StartCohortKey"] = np.select([y < 2000, y < 2002, y < 2004], [1999, 2001, 2003], y).astype("int64")
    f = s["MonthlyFee"]
    s["FeeBandKey"] = np.select([f < 30, f < 40, f < 50, f < 70, f < 100], [1, 2, 3, 4, 5], 6).astype("int64")
    s["TenureMonth"] = month_floor(s["Tenure"].to_numpy())
    s["StopTypeName"] = s["StopType"].map({"V": "Voluntary", "I": "Involuntary", "M": "Migration"}).fillna("Active")
    return s, dq


def observations(s: pd.DataFrame, window: str) -> pd.DataFrame:
    """obs CTE of _base.sql for one window."""
    w0, w1 = WINDOWS[window]
    inc = (s["StartDate"] <= w1) & (s["StopDate"].isna() | (s["StopDate"] >= w0))
    o = s.loc[inc, SEG + ["MonthlyFee", "StartDate", "StopDate", "StopType", "Tenure"]]
    entry = np.where(o["StartDate"] >= w0, 0, (w0 - o["StartDate"]).dt.days)
    stopped_in = o["StopDate"].notna() & (o["StopDate"] <= w1)
    exit_ = np.where(stopped_in, o["Tenure"], (w1 - o["StartDate"]).dt.days)
    ev = o["StopType"].where(stopped_in, pd.NA)
    return pd.DataFrame({**{c: o[c].to_numpy() for c in SEG}, "Fee": o["MonthlyFee"].to_numpy(),
                         "EntryT": entry.astype("int64"), "ExitT": exit_.astype("int64"), "EventType": ev.to_numpy()})


def build_survival_input(s: pd.DataFrame) -> pd.DataFrame:
    """_base.sql + survival_input.sql."""
    parts = []
    for w in WINDOWS:
        o = observations(s, w)
        o["Fee2"] = o["Fee"] * o["Fee"]
        ent = o.groupby(SEG + ["EntryT"], sort=False).agg(Entries=("Fee", "size"), FeeEntries=("Fee", "sum"),
                                                         FeeSqEntries=("Fee2", "sum")).reset_index().rename(columns={"EntryT": "Tenure"})
        et = o["EventType"]
        o["StopsV"] = (et == "V").fillna(False).astype("int64")
        o["StopsI"] = (et == "I").fillna(False).astype("int64")
        o["StopsM"] = (et == "M").fillna(False).astype("int64")
        o["Censored"] = et.isna().astype("int64")
        stopped = 1 - o["Censored"]
        o["FeeStops"] = o["Fee"] * stopped
        o["FeeSqStops"] = o["Fee2"] * stopped
        ex = o.groupby(SEG + ["ExitT"], sort=False).agg(
            StopsV=("StopsV", "sum"), StopsI=("StopsI", "sum"), StopsM=("StopsM", "sum"), Censored=("Censored", "sum"),
            FeeExits=("Fee", "sum"), FeeSqExits=("Fee2", "sum"), FeeStops=("FeeStops", "sum"), FeeSqStops=("FeeSqStops", "sum"),
        ).reset_index().rename(columns={"ExitT": "Tenure"})
        m = ent.merge(ex, on=SEG + ["Tenure"], how="outer")
        num = ["Entries", "StopsV", "StopsI", "StopsM", "Censored"]
        m[num] = m[num].fillna(0).astype("int64")
        fees = ["FeeEntries", "FeeSqEntries", "FeeExits", "FeeSqExits", "FeeStops", "FeeSqStops"]
        m[fees] = m[fees].fillna(0.0)
        m["Stops"] = m["StopsV"] + m["StopsI"] + m["StopsM"]
        m.insert(0, "WindowKey", w)
        parts.append(m)
    return pd.concat(parts, ignore_index=True)


def group_label(dim: str, row: pd.DataFrame) -> pd.Series:
    if dim == "All":
        return pd.Series("All", index=row.index)
    if dim == "Market x Channel":
        return row["Market"].astype(str) + " | " + row["Channel"].astype(str)
    col = {"Market": "Market", "Channel": "Channel", "Rate Plan": "RatePlan"}.get(dim)
    if col:
        return row[col].astype(str)
    if dim == "Fee Band":
        return row["FeeBandKey"].map(FEE_BANDS)
    return row["StartCohortKey"].map(COHORTS)


def _sql_decimal_hazard(d: np.ndarray, n: np.ndarray):
    """Emulate SQL Server `1.0 * Stops / AtRisk`: decimal division truncated to 12 decimal places.
    Returns (hazard as float, LOG(1.0 - hazard) as float). Diagnostic only."""
    from decimal import ROUND_DOWN, Decimal
    q = Decimal("1e-12")
    h = np.full(len(d), np.nan)
    lg = np.full(len(d), np.nan)
    for i, (di, ni) in enumerate(zip(d.astype(np.int64), n.astype(np.int64))):
        if ni > 0:
            hd = (Decimal(int(di)) / Decimal(int(ni))).quantize(q, rounding=ROUND_DOWN)
            h[i] = float(hd)
            if ni > di:
                lg[i] = math.log(float(Decimal(1) - hd))
    return h, lg


def build_survival_curve(si: pd.DataFrame, emulate_sql_decimal: bool = False) -> pd.DataFrame:
    """survival_curve.sql: grouping sets, risk set, hazard, Kaplan-Meier, Greenwood, cumulative incidence.
    emulate_sql_decimal=True reproduces SQL Server's 12-decimal truncation of the hazard (diagnostic)."""
    num = ["Entries", "StopsV", "StopsI", "StopsM", "Censored"]
    parts = []
    for dim, cols in GROUP_SETS:
        g = si.groupby(["WindowKey"] + cols + ["Tenure"], sort=False)[num].sum().reset_index()
        g["GroupDim"] = dim
        g["GroupMember"] = group_label(dim, g).to_numpy()
        parts.append(g[["WindowKey", "GroupDim", "GroupMember", "Tenure"] + num])
    c = pd.concat(parts, ignore_index=True)
    c["GroupKey"] = c["GroupDim"] + "|" + c["GroupMember"]
    c = c.sort_values(["WindowKey", "GroupKey", "Tenure"], kind="mergesort").reset_index(drop=True)
    c["Stops"] = c["StopsV"] + c["StopsI"] + c["StopsM"]
    part = [c["WindowKey"], c["GroupKey"]]
    x = c["Stops"] + c["Censored"]
    c["AtRisk"] = (c.groupby(part)["Entries"].cumsum() - x.groupby(part).cumsum() + x).astype("int64")
    n = c["AtRisk"].to_numpy(dtype=float)
    d = c["Stops"].to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        c["Hazard"] = np.where(n > 0, d / n, np.nan)
        c["LogSurvTerm"] = np.where(n > d, np.log(1.0 - d / n), np.nan)
        c["ZeroFlag"] = ((n > 0) & (d >= n)).astype("int64")
        c["GreenwoodTerm"] = np.where(n > d, d / (n * (n - d)), np.nan)
    if emulate_sql_decimal:
        c["Hazard"], c["LogSurvTerm"] = _sql_decimal_hazard(d, n)
    zero_cum = c.groupby(part)["ZeroFlag"].cumsum()
    log_cum = c["LogSurvTerm"].fillna(0.0).groupby(part).cumsum()
    c["Survival"] = np.where(zero_cum > 0, 0.0, np.exp(log_cum))
    c["SurvivalPrior"] = c.groupby(part)["Survival"].shift(1).fillna(1.0)
    c["NextTenure"] = c.groupby(part)["Tenure"].shift(-1)
    with np.errstate(divide="ignore", invalid="ignore"):
        for k in "VIM":
            c[f"CifTerm{k}"] = np.where(n > 0, c["SurvivalPrior"].to_numpy() * c[f"Stops{k}"].to_numpy() / n, 0.0)
    c["CumHazard"] = c["Hazard"].fillna(0.0).groupby(part).cumsum()
    c["CumGreenwood"] = c["GreenwoodTerm"].fillna(0.0).groupby(part).cumsum()
    for k in "VIM":
        c[f"Cif{k}"] = c[f"CifTerm{k}"].groupby(part).cumsum()
    return c


def build_visual_feed(s: pd.DataFrame) -> pd.DataFrame:
    """survival_visual_feed.sql (window All)."""
    o = observations(s, "All")
    o["EntryMonth"] = month_floor(o["EntryT"].to_numpy())
    o["TenureMonth"] = month_floor(o["ExitT"].to_numpy())
    o["StopFlag"] = o["EventType"].notna().astype("int64")
    parts = []
    for dim, cols in GROUP_SETS[:-1]:
        g = o.groupby(cols + ["EntryMonth", "TenureMonth", "StopFlag"], sort=False).size().reset_index(name="SubscriberCount")
        g["GroupDim"] = dim
        g["GroupMember"] = group_label(dim, g).to_numpy()
        parts.append(g[["GroupDim", "GroupMember", "EntryMonth", "TenureMonth", "StopFlag", "SubscriberCount"]])
    f = pd.concat(parts, ignore_index=True)
    f["GroupKey"] = f["GroupDim"] + "|" + f["GroupMember"]
    return f


@dataclass
class Layer:
    subscribers: pd.DataFrame
    dq: pd.DataFrame
    survival_input: pd.DataFrame
    survival_curve: pd.DataFrame
    visual_feed: pd.DataFrame


def build_all(use_cache: bool = True) -> Layer:
    CACHE.mkdir(exist_ok=True)
    src = (RAW / "_manifest.csv").read_bytes() + Path(__file__).read_bytes()
    tag = hashlib.sha256(src).hexdigest()[:12]
    names = ["subscribers", "dq", "survival_input", "survival_curve", "visual_feed"]
    paths = {n: CACHE / f"{n}_{tag}.parquet" for n in names}
    if use_cache and all(p.exists() for p in paths.values()):
        return Layer(*(pd.read_parquet(paths[n]) for n in names))
    raw = load_subscribers_raw()
    subs, dq = build_subscribers(raw)
    si = build_survival_input(subs)
    sc = build_survival_curve(si)
    vf = build_visual_feed(subs)
    layer = Layer(subs, dq, si, sc, vf)
    for n in names:
        getattr(layer, n).to_parquet(paths[n], index=False)
    return layer
