"""Data access. The transformation rules live in one place: the validated Phase 2 pipeline
(_DaxValidation/pipeline.py), which reproduces the Power BI model's SQL exactly."""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from .config import OUTPUTS, PARQUET, VALIDATION  # noqa: F401  (OUTPUTS re-exported for notebooks)

sys.path.insert(0, str(VALIDATION))
import pipeline as _pipeline  # noqa: E402

FEE_BANDS = _pipeline.FEE_BANDS
COHORTS = _pipeline.COHORTS
WINDOWS = _pipeline.WINDOWS
month_floor = _pipeline.month_floor
build_all = _pipeline.build_all
verify_raw = _pipeline.verify_raw

LAYERS = ["subscribers", "dq", "survival_input", "survival_curve", "visual_feed"]


def load(name: str) -> pd.DataFrame:
    """Load a clean layer written by Notebook 01."""
    return pd.read_parquet(PARQUET / f"{name}.parquet")


def observe(subs: pd.DataFrame, w0, w1) -> pd.DataFrame:
    """Entry/exit tenure and stop event for each subscriber observed in window [w0, w1].
    Same rule as _base.sql: entry = max(0, w0 - start); exit = tenure if the stop falls in the window,
    else days from start to w1. Extra subscriber columns are carried through."""
    w0, w1 = pd.Timestamp(w0), pd.Timestamp(w1)
    inc = (subs["StartDate"] <= w1) & (subs["StopDate"].isna() | (subs["StopDate"] >= w0))
    o = subs.loc[inc].copy()
    o["EntryT"] = np.where(o["StartDate"] >= w0, 0, (w0 - o["StartDate"]).dt.days).astype("int64")
    stopped_in = o["StopDate"].notna() & (o["StopDate"] <= w1)
    o["ExitT"] = np.where(stopped_in, o["Tenure"], (w1 - o["StartDate"]).dt.days).astype("int64")
    o["Event"] = stopped_in.astype("int64")
    o["EventType"] = o["StopType"].where(stopped_in, pd.NA)
    return o
