"""Profile the datasets behind the solution for the decision-science report ('About the data').

Writes _doc/build/data_profile.json. Reads the raw extract (data/raw) and the Python outputs.
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "_PythonNotebook" / "outputs"
MODEL = OUT / "model"


def subscribers():
    s = pd.read_csv(RAW / "Subscribers.tsv", sep="\t", parse_dates=["StartDate", "StopDate"],
                    dtype={"RatePlan": "category", "Market": "category", "Channel": "category", "StopType": "category"})
    ok = s["StartDate"].notna() & ~(s["StopDate"].notna() & (s["StopDate"] < s["StartDate"]))
    v = s[ok]
    return {
        "rows_raw": int(len(s)), "rows_used": int(len(v)), "excluded": int((~ok).sum()), "columns": list(s.columns),
        "start_min": str(v.StartDate.min().date()), "start_max": str(v.StartDate.max().date()),
        "stop_min": str(v.StopDate.min().date()), "stop_max": str(v.StopDate.max().date()),
        "active": int((v.IsActive == 1).sum()), "stopped": int(v.StopDate.notna().sum()),
        "stop_types": {str(k): int(n) for k, n in v.StopType.value_counts().items()},
        "markets": {str(k): int(n) for k, n in v.Market.value_counts().items()},
        "channels": {str(k): int(n) for k, n in v.Channel.value_counts().items()},
        "plans": {str(k): int(n) for k, n in v.RatePlan.value_counts().items()},
        "fee_mean": float(v.MonthlyFee.mean()), "fee_median": float(v.MonthlyFee.median()),
        "fee_min": float(v.MonthlyFee.min()), "fee_max": float(v.MonthlyFee.max()),
        "pre2004": int((v.StartDate < "2004-01-01").sum()),
        "starts_by_year": {str(k): int(n) for k, n in v.StartDate.dt.year.value_counts().sort_index().items() if k >= 2000},
    }


def calendar():
    c = pd.read_csv(RAW / "Calendar.tsv", sep="\t", usecols=["Date", "NumHolidays"])
    return {"rows": int(len(c)), "min": c.Date.min(), "max": c.Date.max(), "holidays": int((c.NumHolidays > 0).sum())}


def outputs():
    res = {}
    for name in ["survival_input", "survival_curve", "survival_visual_feed", "survival_visual_sample"]:
        d = pd.read_parquet(MODEL / f"{name}.parquet")
        res[name] = {"rows": int(len(d)), "columns": list(d.columns)}
    sa = pd.read_parquet(OUT / "subscriber_analytics.parquet")
    res["subscriber_analytics"] = {"rows": int(len(sa)), "columns": list(sa.columns),
                                   "tiers": {str(k): int(n) for k, n in sa.risk_tier.value_counts().items()},
                                   "priority": {str(k): int(n) for k, n in sa.priority.value_counts().items()}}
    for f in ["forecast_stops.csv", "hazard_ratios.csv", "hypothesis_verdicts.csv"]:
        d = pd.read_csv(OUT / f)
        res[f] = {"rows": int(len(d)), "columns": list(d.columns)}
    for f in ["test_sizes.csv", "sequential_boundaries.csv"]:
        d = pd.read_csv(MODEL / f)
        res[f] = {"rows": int(len(d)), "columns": list(d.columns)}
    return res


if __name__ == "__main__":
    prof = {"subscribers": subscribers(), "calendar": calendar(), "outputs": outputs()}
    (Path(__file__).parent / "data_profile.json").write_text(json.dumps(prof, indent=2, default=str))
    print(json.dumps(prof["subscribers"], indent=1, default=str)[:1500])
    print(prof["calendar"])
