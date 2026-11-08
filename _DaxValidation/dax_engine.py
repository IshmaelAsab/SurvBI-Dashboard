"""Python equivalents of every DAX measure in the SurvBI semantic model.

Each measure is a function of a filter context (Ctx) and the Python-built data layer (pipeline.Layer).
DAX semantics reproduced:
  * BLANK is None. BLANK +/- x = x, BLANK * x = BLANK, DIVIDE(x, 0 or BLANK) = BLANK.
  * COUNTROWS / SUM over no rows return BLANK (not 0); comparisons treat BLANK as 0.
  * SELECTEDVALUE defaults, ALLSELECTED scope for shares and ranks, SAMEPERIODLASTYEAR on whole months.
  * FORMAT rounds half away from zero.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache

import numpy as np
import pandas as pd
from scipy.stats import norm

from pipeline import COHORTS, FEE_BANDS, ROOT, Layer

MAXT = 17703                       # Tenure dimension: 0 .. 17703
DATE_MIN, DATE_MAX = pd.Timestamp("1958-01-01"), pd.Timestamp("2008-12-31")
TRUNC, CENSOR = pd.Timestamp("2004-01-01"), pd.Timestamp("2006-12-28")
Z = 1.959964
WINDOW_LABELS = {"All": "2004-2006 (full window)", "2004": "2004", "2005": "2005", "2006": "2006",
                 "Naive": "Naive (no truncation correction)"}
TENURE_BANDS = {"0-90 days": (0, 90), "91-180 days": (91, 180), "181-365 days": (181, 365),
                "1-2 years": (366, 730), "2-3 years": (731, 1095), "3+ years": (1096, MAXT)}
FEE_KEY = {v: k for k, v in FEE_BANDS.items()}
COHORT_KEY = {v: k for k, v in COHORTS.items()}
STOP_CODE = {"Voluntary": "V", "Involuntary": "I", "Migration": "M", "Active": ""}
COMPARE_BY = ([("All", "All")] + [("Market", m) for m in ("Gotham", "Metropolis", "Smallville")]
              + [("Channel", c) for c in ("Dealer", "Store", "Chain", "Mail")]
              + [("Rate Plan", r) for r in ("Bottom", "Middle", "Top")]
              + [("Fee Band", f) for f in FEE_BANDS.values()] + [("Start Cohort", c) for c in COHORTS.values()]
              + [("Market x Channel", f"{m} | {c}") for m in ("Gotham", "Metropolis", "Smallville")
                 for c in ("Dealer", "Store", "Chain", "Mail")])


# ----------------------------------------------------------------------------- DAX scalar semantics
def nz(x):
    return 0 if x is None else x


def add(a, b):
    return None if a is None and b is None else nz(a) + nz(b)


def sub(a, b):
    return None if a is None and b is None else nz(a) - nz(b)


def mul(a, b):
    return None if a is None or b is None else a * b


def divide(a, b):
    if a is None or b is None or b == 0:
        return None
    return a / b


def dax_round(x: float, digits: int = 0) -> Decimal:
    return Decimal(repr(x)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)


def fmt(x, pattern: str) -> str:
    """Subset of DAX FORMAT used by the narrative measures."""
    if x is None:
        return ""
    if pattern == "#,0;-#,0":
        return ("-" if x < 0 else "") + fmt(abs(x), "#,0")
    if pattern == "#,0":
        return f"{int(dax_round(x, 0)):,}"
    if pattern == "0.0%":
        return f"{dax_round(x * 100, 1)}%"
    if pattern == "0%":
        return f"{int(dax_round(x * 100, 0))}%"
    raise ValueError(pattern)


# ----------------------------------------------------------------------------- filter context
@dataclass(frozen=True)
class Ctx:
    window: str | None = None
    group_dim: str | None = None
    group_member: str | None = None
    group_key: str | None = None
    tenures: tuple | None = None          # explicit tenure set (None = unfiltered)
    market: str | None = None
    channel: str | None = None
    plan: str | None = None
    feeband: str | None = None
    cohort: str | None = None
    stoptype: str | None = None
    date_from: pd.Timestamp | None = None
    date_to: pd.Timestamp | None = None
    horizon: int | None = None
    target_hr: float | None = None
    discount: float | None = None
    min_at_risk: int | None = None
    risk_tier: str | None = None           # 'Subscriber Analytics'[RiskTier]
    scenario: str | None = None            # Forecast[Scenario]

    # derived helpers
    @property
    def date_filtered(self) -> bool:
        return self.date_from is not None

    @property
    def dmin(self):
        return self.date_from if self.date_filtered else DATE_MIN

    @property
    def dmax(self):
        return self.date_to if self.date_filtered else DATE_MAX

    @property
    def tmin(self):
        return 0 if self.tenures is None else (min(self.tenures) if self.tenures else None)

    @property
    def tmax(self):
        return MAXT if self.tenures is None else (max(self.tenures) if self.tenures else None)

    @property
    def tenure_one(self) -> bool:
        return self.tenures is not None and len(self.tenures) == 1

    def with_tenure(self, t):
        return replace(self, tenures=(t,) if t is not None and 0 <= t <= MAXT else ())

    def without_segments(self, cohort=False):
        return replace(self, market=None, channel=None, plan=None, feeband=None, cohort=None if cohort else self.cohort)

    def compare_by_keys(self):
        keys = [(d, m) for d, m in COMPARE_BY
                if (self.group_dim is None or d == self.group_dim) and (self.group_member is None or m == self.group_member)
                and (self.group_key is None or f"{d}|{m}" == self.group_key)]
        return keys

    @property
    def compare_by_filtered(self) -> bool:
        return any(v is not None for v in (self.group_dim, self.group_member, self.group_key))


# ----------------------------------------------------------------------------- engine
class Engine:
    SI_COLS = ["Entries", "Stops", "StopsV", "StopsI", "StopsM", "Censored", "FeeEntries", "FeeSqEntries",
               "FeeExits", "FeeSqExits", "FeeStops", "FeeSqStops"]

    def __init__(self, layer: Layer):
        self.L = layer
        s = layer.subscribers
        self.s = {c: s[c].to_numpy() for c in ["Market", "Channel", "RatePlan", "FeeBandKey", "StartCohortKey",
                                                 "StopTypeName", "StopType", "Tenure", "IsActive", "StopFlag",
                                                 "IsLeftTruncated", "MonthlyFee"]}
        self.s["StopType"] = s["StopType"].fillna("").astype(str).to_numpy()   # plain strings: NA breaks == masks
        self.s["StartDate"] = s["StartDate"].to_numpy(dtype="datetime64[ns]")
        self.s["StopDate"] = s["StopDate"].to_numpy(dtype="datetime64[ns]")
        self.last_data_date = pd.Timestamp(max(s["StartDate"].max(), s["StopDate"].max()))
        si = layer.survival_input.copy()
        si["EntriesT"] = si["Entries"] * si["Tenure"]
        si["Exits"] = si["Stops"] + si["Censored"]
        si["ExitsT"] = si["Exits"] * si["Tenure"]
        self.si = si
        self._si_cache: dict = {}
        self.curve = {}
        for (w, k), g in layer.survival_curve.groupby(["WindowKey", "GroupKey"], sort=False):
            g = g.sort_values("Tenure")
            self.curve[(w, k)] = {c: g[c].to_numpy() for c in g.columns if c not in ("WindowKey", "GroupDim", "GroupMember", "GroupKey")}

    # ------------------------------------------------------------- Subscribers access
    def sub_mask(self, ctx: Ctx, date_rel: str | None = "start", tenure=True):
        s, m = self.s, np.ones(len(self.s["Tenure"]), dtype=bool)
        for col, val in (("Market", ctx.market), ("Channel", ctx.channel), ("RatePlan", ctx.plan),
                         ("StopTypeName", ctx.stoptype)):
            if val is not None:
                m &= s[col] == val
        if ctx.feeband is not None:
            m &= s["FeeBandKey"] == FEE_KEY[ctx.feeband]
        if ctx.cohort is not None:
            m &= s["StartCohortKey"] == COHORT_KEY[ctx.cohort]
        if tenure and ctx.tenures is not None:
            m &= np.isin(s["Tenure"], np.asarray(ctx.tenures))
        if ctx.risk_tier is not None:   # bidirectional 1:1 with Subscriber Analytics
            sa = self._outputs()
            scored = np.isin(self.L.subscribers["SubscriberId"].to_numpy(), sa["CustomerKey"].to_numpy())
            if ctx.risk_tier == "(blank)":
                m &= ~scored
            else:
                ids = sa.loc[sa["risk_tier"] == ctx.risk_tier, "CustomerKey"].to_numpy()
                m &= np.isin(self.L.subscribers["SubscriberId"].to_numpy(), ids)
        if ctx.date_filtered and date_rel:
            col = s["StartDate"] if date_rel == "start" else s["StopDate"]
            m &= (col >= np.datetime64(ctx.date_from)) & (col <= np.datetime64(ctx.date_to))
        return m

    @staticmethod
    def count(mask):
        n = int(mask.sum())
        return n if n else None

    def sum_sub(self, col, mask):
        return float(self.s[col][mask].sum()) if mask.any() else None

    # ------------------------------------------------------------- Survival Input dense arrays
    def si_arrays(self, ctx: Ctx, window: str):
        key = (window, ctx.market, ctx.channel, ctx.plan, ctx.feeband, ctx.cohort)
        if key not in self._si_cache:
            si = self.si
            m = si["WindowKey"].to_numpy() == window
            for col, val in (("Market", ctx.market), ("Channel", ctx.channel), ("RatePlan", ctx.plan)):
                if val is not None:
                    m &= si[col].to_numpy() == val
            if ctx.feeband is not None:
                m &= si["FeeBandKey"].to_numpy() == FEE_KEY[ctx.feeband]
            if ctx.cohort is not None:
                m &= si["StartCohortKey"].to_numpy() == COHORT_KEY[ctx.cohort]
            sub = si.loc[m]
            t = sub["Tenure"].to_numpy()
            arr = {"rows": np.bincount(t, minlength=MAXT + 1).astype(float)}
            for c in self.SI_COLS + ["EntriesT", "Exits", "ExitsT"]:
                arr[c] = np.bincount(t, weights=sub[c].to_numpy(dtype=float), minlength=MAXT + 1)
            arr["cum"] = {c: np.cumsum(v) for c, v in arr.items()}
            self._si_cache[key] = arr
        return self._si_cache[key]

    def si_sum(self, ctx, window, col, lo, hi):
        """SUM(col) over tenure lo..hi inclusive; BLANK when no rows."""
        if lo is None or hi is None or hi < lo or hi < 0:
            return None
        lo, hi = max(lo, 0), min(hi, MAXT)
        a = self.si_arrays(ctx, window)
        c, rows = a["cum"][col], a["cum"]["rows"]
        nrows = rows[hi] - (rows[lo - 1] if lo > 0 else 0)
        if nrows == 0:
            return None
        v = c[hi] - (c[lo - 1] if lo > 0 else 0)
        return float(v)

    def si_sum_set(self, ctx, window, col, tenures):
        """SUM(col) over the tenures in context."""
        if tenures is None:
            return self.si_sum(ctx, window, col, 0, MAXT)
        a = self.si_arrays(ctx, window)
        idx = np.asarray([t for t in tenures if 0 <= t <= MAXT], dtype=int)
        if idx.size == 0 or a["rows"][idx].sum() == 0:
            return None
        return float(a[col][idx].sum())

    # ------------------------------------------------------------- Survival Curve access
    def group_key(self, ctx: Ctx):
        keys = ctx.compare_by_keys()
        if len(keys) == 1:
            return f"{keys[0][0]}|{keys[0][1]}"
        return "All|All" if not ctx.compare_by_filtered else None

    @staticmethod
    def window(ctx: Ctx):
        return ctx.window if ctx.window is not None else "All"

    def cv(self, k, w):
        return self.curve.get((w, k)) if k is not None else None

    def cbounds(self, k, w):
        g = self.cv(k, w)
        return (None, None) if g is None else (int(g["Tenure"][0]), int(g["Tenure"][-1]))

    def c_at(self, k, w, t, col):
        """Value of col on the row at exactly tenure t (BLANK if no row)."""
        g = self.cv(k, w)
        if g is None or t is None:
            return None
        i = np.searchsorted(g["Tenure"], t)
        if i < len(g["Tenure"]) and g["Tenure"][i] == t:
            v = g[col][i]
            return None if (isinstance(v, float) and math.isnan(v)) else float(v)
        return None

    def c_last(self, k, w, t, col):
        """Value of col on the last row with Tenure <= t (t BLANK compares as 0); (row tenure, value)."""
        g = self.cv(k, w)
        if g is None:
            return None, None
        i = np.searchsorted(g["Tenure"], nz(t), side="right") - 1
        if i < 0:
            return None, None
        v = g[col][i]
        return int(g["Tenure"][i]), (None if (isinstance(v, float) and math.isnan(v)) else float(v))

    def surv_stored(self, k, w, t):
        """[Survival (Stored)] at tenure t (t BLANK when the Tenure filter matched no row)."""
        mn, mx = self.cbounds(k, w)
        if k is None or mx is None or not (nz(t) >= mn and nz(t) <= mx):
            return None
        tt, s = self.c_last(k, w, t, "Survival")
        return 1.0 if tt is None else s

    def area(self, k, w, h):
        """[Area Under Survival] up to horizon h."""
        mn, mx = self.cbounds(k, w)
        if not (k is not None and mx is not None and mn <= 1 and nz(h) <= mx):
            return None
        g = self.cv(k, w)
        sel = g["Tenure"] < nz(h)
        if not sel.any():
            return h
        ten, nxt, sv = g["Tenure"][sel], g["NextTenure"][sel], g["Survival"][sel]
        nxt = np.where(np.isnan(nxt.astype(float)), h, nxt)
        area = float(np.sum(sv * (np.minimum(nxt, h) - ten)))
        return min(int(ten[0]), h) + area

    # ===================================================================== measures
    # ---- 99 helpers / constants
    def m_selected_window_key(self, c): return self.window(c)
    def m_selected_group_key(self, c): return self.group_key(c)
    def m_tenure_range_start(self, c): return c.tmin
    def m_tenure_range_end(self, c): return c.tmax
    def m_selected_horizon(self, c): return c.horizon if c.horizon is not None else 365
    def m_selected_hr(self, c): return c.target_hr if c.target_hr is not None else 0.9
    def m_selected_discount(self, c): return c.discount if c.discount is not None else 0.1
    def m_selected_min_at_risk(self, c): return c.min_at_risk if c.min_at_risk is not None else 100
    def m_test_alpha(self, c): return 0.05
    def m_test_power(self, c): return 0.8
    def m_truncation_date(self, c): return TRUNC
    def m_censor_date(self, c): return CENSOR
    def m_last_data_date(self, c): return self.last_data_date

    # ---- 01 base performance
    def m_subscribers(self, c): return self.count(self.sub_mask(c))
    def m_active(self, c): return self.count(self.sub_mask(c) & (self.s["IsActive"] == 1))
    def m_stopped(self, c): return self.count(self.sub_mask(c) & (self.s["StopFlag"] == 1))
    def m_active_rate(self, c): return divide(self.m_active(c), self.m_subscribers(c))

    def m_starts(self, c):
        return self.m_subscribers(c) if c.dmin <= self.last_data_date else None

    def m_stops(self, c, code=None):
        if not c.dmin <= self.last_data_date:
            return None
        m = self.sub_mask(c, date_rel="stop") & (self.s["StopFlag"] == 1)
        if code is not None:
            m &= self.s["StopType"] == code
        return self.count(m)

    def m_vol(self, c): return self.m_stops(c, "V")
    def m_invol(self, c): return self.m_stops(c, "I")
    def m_mig(self, c): return self.m_stops(c, "M")
    def m_vol_share(self, c): return divide(self.m_vol(c), self.m_stops(c))

    def _pre_trunc(self, c):
        return c.date_filtered and c.dmin < TRUNC

    def m_net_adds(self, c):
        return None if self._pre_trunc(c) else sub(self.m_starts(c), self.m_stops(c))

    def m_stop_start(self, c):
        return None if self._pre_trunc(c) else divide(self.m_stops(c), self.m_starts(c))

    def m_run_rate(self, c):
        m = self.sub_mask(c) & (self.s["IsActive"] == 1)
        return self.sum_sub("MonthlyFee", m)

    def m_avg_fee(self, c):
        m = self.sub_mask(c)
        return float(self.s["MonthlyFee"][m].mean()) if m.any() else None

    def _active_at(self, c, d):
        m = self.sub_mask(c, date_rel=None)
        d64 = np.datetime64(d)
        stop = self.s["StopDate"]
        m &= (self.s["StartDate"] <= d64) & (np.isnat(stop) | (stop > d64))
        return self.count(m)

    def m_base_end(self, c):
        d = min(c.dmax, self.last_data_date)
        if c.dmin <= self.last_data_date and d >= TRUNC - pd.Timedelta(days=1):
            return self._active_at(c, d)
        return None

    def m_base_start(self, c):
        d = c.dmin - pd.Timedelta(days=1)
        if d >= TRUNC - pd.Timedelta(days=1) and d < self.last_data_date:
            return self._active_at(c, d)
        return None

    # ---- 02 acquisition and growth
    @staticmethod
    def _sply(c: Ctx) -> Ctx:
        """SAMEPERIODLASTYEAR on a contiguous range of whole months or days."""
        a, b = c.date_from - pd.DateOffset(years=1), c.date_to - pd.DateOffset(years=1)
        if c.date_to.is_month_end:
            b = b + pd.offsets.MonthEnd(0)
        return replace(c, date_from=a, date_to=b)

    def m_starts_py(self, c): return self.m_starts(self._sply(c)) if c.date_filtered else None
    def m_stops_py(self, c): return self.m_stops(self._sply(c)) if c.date_filtered else None

    def m_starts_yoy(self, c):
        cur, py = self.m_starts(c), self.m_starts_py(c)
        return divide(sub(cur, py), py) if cur is not None else None

    def m_stops_yoy(self, c):
        cur, py = self.m_stops(c), self.m_stops_py(c)
        return divide(sub(cur, py), py) if cur is not None else None

    def m_net_growth(self, c): return divide(self.m_net_adds(c), self.m_base_start(c))

    def m_starts_share(self, c):
        return divide(self.m_starts(c), self.m_starts(replace(c, market=None, channel=None, plan=None, feeband=None)))

    # ---- 03 survival and hazard (Survival Input: any slicer combination)
    def m_pop_at_risk(self, c):
        w, t = self.window(c), c.tmin
        if t is None:
            return None
        e = self.si_sum(c, w, "Entries", 0, t)
        x = self.si_sum(c, w, "Exits", 0, t - 1)
        return None if e is None else e - nz(x)

    def m_stops_range(self, c): return self.si_sum_set(c, self.window(c), "Stops", c.tenures)

    def m_hazard(self, c):
        return divide(self.m_stops_range(c), self.m_pop_at_risk(c)) if c.tenure_one else None

    def m_hazard_se(self, c):
        h, n = self.m_hazard(c), self.m_pop_at_risk(c)
        return math.sqrt(h * (1 - h) / n) if nz(n) > 0 and h is not None else None

    def m_hazard_lo(self, c):
        h = self.m_hazard(c)
        return None if h is None else max(0, h - Z * nz(self.m_hazard_se(c)))

    def m_hazard_hi(self, c):
        h = self.m_hazard(c)
        return None if h is None else h + Z * nz(self.m_hazard_se(c))

    def m_naive_hazard(self, c): return self.m_hazard(replace(c, window="Naive"))

    def m_trunc_bias(self, c):
        corrected = self.m_hazard(replace(c, window="All"))
        return divide(sub(self.m_naive_hazard(c), corrected), corrected)

    def m_exposure(self, c):
        w, a, b = self.window(c), c.tmin, c.tmax
        if a is None:
            return None
        eb = self.si_sum(c, w, "Entries", 0, a - 1)
        xb = self.si_sum(c, w, "Exits", 0, a - 1)
        ei = self.si_sum(c, w, "Entries", a, b)
        eit = self.si_sum(c, w, "EntriesT", a, b)
        xi = self.si_sum(c, w, "Exits", a, b - 1)
        xit = self.si_sum(c, w, "ExitsT", a, b - 1)
        if eb is None and ei is None:
            return None
        return (b - a + 1) * (nz(eb) - nz(xb)) + (b + 1) * nz(ei) - nz(eit) - b * nz(xi) + nz(xit)

    def m_stop_rate(self, c): return divide(mul(self.m_stops_range(c), 1000), self.m_exposure(c))

    def m_hr_vs_all(self, c):
        return divide(self.m_stop_rate(c), self.m_stop_rate(c.without_segments(cohort=True)))

    def _cause_hazard(self, c, col):
        if not c.tenure_one:
            return None
        return divide(self.si_sum_set(c, self.window(c), col, c.tenures), self.m_pop_at_risk(c))

    def m_haz_v(self, c): return self._cause_hazard(c, "StopsV")
    def m_haz_i(self, c): return self._cause_hazard(c, "StopsI")
    def m_haz_m(self, c): return self._cause_hazard(c, "StopsM")

    def m_vol_share_tenure(self, c):
        w = self.window(c)
        return divide(self.si_sum_set(c, w, "StopsV", c.tenures), self.si_sum_set(c, w, "Stops", c.tenures))

    def m_low_at_risk(self, c):
        n = self.m_pop_at_risk(c)
        return None if n is None else (1 if n < self.m_selected_min_at_risk(c) else 0)

    # ---- 06 price (fee gap)
    def _fee_le_lt(self, c, entries_col, exits_col):
        w, t = self.window(c), c.tmin
        if t is None:
            return None
        return sub(self.si_sum(c, w, entries_col, 0, t), self.si_sum(c, w, exits_col, 0, t - 1))

    def m_fee_at_risk(self, c): return self._fee_le_lt(c, "FeeEntries", "FeeExits")
    def m_feesq_at_risk(self, c): return self._fee_le_lt(c, "FeeSqEntries", "FeeSqExits")
    def m_avg_fee_at_risk(self, c): return divide(self.m_fee_at_risk(c), self.m_pop_at_risk(c))

    def m_avg_fee_stoppers(self, c):
        return divide(self.si_sum_set(c, self.window(c), "FeeStops", c.tenures), self.m_stops_range(c))

    def m_avg_fee_survivors(self, c):
        if not c.tenure_one:
            return None
        fs = self.si_sum_set(c, self.window(c), "FeeStops", c.tenures)
        return divide(sub(self.m_fee_at_risk(c), fs), sub(self.m_pop_at_risk(c), self.m_stops_range(c)))

    def m_fee_gap(self, c):
        s, v = self.m_avg_fee_stoppers(c), self.m_avg_fee_survivors(c)
        return s - v if s is not None and v is not None else None

    def m_fee_gap_se(self, c):
        w = self.window(c)
        ns = self.m_stops_range(c)
        nv = sub(self.m_pop_at_risk(c), ns)
        if not (c.tenure_one and nz(ns) > 1 and nz(nv) > 1):
            return None
        ss = self.si_sum_set(c, w, "FeeStops", c.tenures)
        qs = self.si_sum_set(c, w, "FeeSqStops", c.tenures)
        sv = sub(self.m_fee_at_risk(c), ss)
        qv = sub(self.m_feesq_at_risk(c), qs)
        vs = divide(qs - ss * ss / ns, ns - 1)
        vv = divide(qv - sv * sv / nv, nv - 1)
        return math.sqrt(max(nz(vs), 0) / ns + max(nz(vv), 0) / nv)

    def m_fee_gap_lo(self, c):
        g = self.m_fee_gap(c)
        return None if g is None else g - Z * nz(self.m_fee_gap_se(c))

    def m_fee_gap_hi(self, c):
        g = self.m_fee_gap(c)
        return None if g is None else g + Z * nz(self.m_fee_gap_se(c))

    # ---- 03 survival curve (Survival Curve: Compare By group)
    def _curve_guard(self, c):
        k, w, t = self.group_key(c), self.window(c), c.tmax
        mn, mx = self.cbounds(k, w)
        ok = k is not None and mx is not None and t is not None and mn <= t <= mx
        return k, w, t, ok

    def _direct_or_last(self, c, col, k, w, t, default_zero=True):
        if c.tenure_one:
            v = self.c_at(k, w, t, col)
            if v is not None:
                return v
        _, v = self.c_last(k, w, t, col)
        return nz(v) if default_zero else v

    def m_survival(self, c):
        k, w, t, ok = self._curve_guard(c)
        if not ok:
            return None
        if c.tenure_one:
            v = self.c_at(k, w, t, "Survival")
            if v is not None:
                return v
        return self.surv_stored(k, w, t)

    def m_survival_stored(self, c):
        return self.surv_stored(self.group_key(c), self.window(c), c.tmax)

    def m_survival_check(self, c):
        k, w, t, ok = self._curve_guard(c)
        if not ok:
            return None
        g = self.cv(k, w)
        sel = g["Tenure"] <= t
        if g["ZeroFlag"][sel].sum() > 0:
            return 0.0
        return math.exp(float(np.nansum(g["LogSurvTerm"][sel])))

    def m_greenwood(self, c):
        k, w, t = self.group_key(c), self.window(c), c.tmax
        if c.tenure_one:
            v = self.c_at(k, w, t, "CumGreenwood")
            if v is not None:
                return v
        _, v = self.c_last(k, w, t, "CumGreenwood")
        return nz(v)

    def _band(self, c, sign):
        s = self.m_survival(c)
        if s is None:
            return None
        if s <= 0:
            return 0
        if s >= 1:
            return 1
        v = self.m_greenwood(c)
        return s ** math.exp(sign * Z * math.sqrt(v) / abs(math.log(s)))

    def m_surv_lo(self, c): return self._band(c, +1)
    def m_surv_hi(self, c): return self._band(c, -1)

    def m_cum_churn(self, c):
        s = self.m_survival(c)
        return None if s is None else 1 - s

    def _cum(self, c, col):
        k, w, t, ok = self._curve_guard(c)
        return self._direct_or_last(c, col, k, w, t) if ok else None

    def m_cum_hazard(self, c): return self._cum(c, "CumHazard")
    def m_cif_v(self, c): return self._cum(c, "CifV")
    def m_cif_i(self, c): return self._cum(c, "CifI")
    def m_cif_m(self, c): return self._cum(c, "CifM")

    def m_hazard_group(self, c):
        k, w, t = self.group_key(c), self.window(c), c.tmax
        mn, mx = self.cbounds(k, w)
        if not (c.tenure_one and k is not None and t >= nz(mn) and t <= nz(mx)):
            return None
        n = self.c_at(k, w, t, "AtRisk")
        return 0 if n is None else divide(self.c_at(k, w, t, "Stops"), n)

    def m_at_risk_group(self, c):
        return self.c_at(self.group_key(c), self.window(c), c.tmax, "AtRisk") if c.tenure_one else None

    def _hazard_group_band(self, c, sign):
        h, n = self.m_hazard_group(c), self.m_at_risk_group(c)
        if nz(n) > 0:
            v = h + sign * Z * math.sqrt(h * (1 - h) / n)
            return max(0, v) if sign < 0 else v
        return h

    def m_hazard_group_lo(self, c): return self._hazard_group_band(c, -1)
    def m_hazard_group_hi(self, c): return self._hazard_group_band(c, +1)

    def _cause_group(self, c, col):
        if not c.tenure_one:
            return None
        return divide(self.c_at(self.group_key(c), self.window(c), c.tmax, col), self.m_at_risk_group(c))

    def m_haz_v_group(self, c): return self._cause_group(c, "StopsV")
    def m_haz_i_group(self, c): return self._cause_group(c, "StopsI")

    def m_area(self, c): return self.area(self.group_key(c), self.window(c), c.tmax)

    # milestones
    def _s_at(self, c, n):
        return self.surv_stored(self.group_key(c), self.window(c), n if 0 <= n <= MAXT else None)

    def m_s90(self, c): return self._s_at(c, 90)
    def m_s1y(self, c): return self._s_at(c, 365)
    def m_s2y(self, c): return self._s_at(c, 730)
    def m_s3y(self, c): return self._s_at(c, 1095)
    def m_s_horizon(self, c): return self._s_at(c, self.m_selected_horizon(c))

    def m_median(self, c):
        k = self.group_key(c)
        g = self.cv(k, self.window(c))
        if k is None or g is None:
            return None
        sel = g["Survival"] <= 0.5
        return int(g["Tenure"][sel].min()) if sel.any() else None

    def _area_at(self, c, h):
        return self.area(self.group_key(c), self.window(c), h if 0 <= h <= MAXT else None)

    def m_rmst_365(self, c): return self._area_at(c, 365)
    def m_rmst_h(self, c): return self._area_at(c, self.m_selected_horizon(c))

    def m_const_hazard(self, c):
        s = self.m_s1y(c)
        return 1 - s ** (1 / 365) if nz(s) > 0 else None

    def m_half_life(self, c):
        s = self.m_s1y(c)
        return 365 * math.log(0.5) / math.log(s) if nz(s) > 0 and nz(s) < 1 else None

    # ---- 05 comparisons
    def _all_ctx(self, c): return replace(c, group_dim=None, group_member=None, group_key=None)

    def m_surv_gap(self, c):
        s = self.m_s1y(c)
        return None if s is None else s - nz(self.m_s1y(self._all_ctx(c)))

    def m_median_gap(self, c):
        m = self.m_median(c)
        return None if m is None else m - nz(self.m_median(self._all_ctx(c)))

    def m_rank(self, c):
        members = {m for d, m in c.compare_by_keys()}
        if len(members) != 1 or self.m_s1y(c) is None:
            return None
        scope = replace(c, group_member=None, group_key=None)
        vals = []
        for d, m in scope.compare_by_keys():
            v = self.m_s1y(replace(scope, group_member=m))
            if v is not None:
                vals.append(v)
        mine = self.m_s1y(c)
        return 1 + len({v for v in vals if v > mine})

    # ---- 07 value
    def m_group_fee(self, c):
        keys = c.compare_by_keys()
        dims = {d for d, _ in keys}
        mems = {m for _, m in keys}
        dim = dims.pop() if len(dims) == 1 else "All"
        mem = mems.pop() if len(mems) == 1 else "All"
        if dim == "Market":
            return self.m_avg_fee(replace(c, market=mem))
        if dim == "Channel":
            return self.m_avg_fee(replace(c, channel=mem))
        if dim == "Rate Plan":
            return self.m_avg_fee(replace(c, plan=mem))
        if dim == "Fee Band":
            return self.m_avg_fee(replace(c, feeband=mem))
        if dim == "Start Cohort":
            return self.m_avg_fee(replace(c, cohort=mem))
        if dim == "Market x Channel":
            mk, ch = mem.split(" | ")
            return self.m_avg_fee(replace(c, market=mk, channel=ch))
        return self.m_avg_fee(c)

    def m_rev_h(self, c): return divide(mul(self.m_group_fee(c), self.m_rmst_h(c)), 30.4)

    def m_rev_y2(self, c):
        a1, a2 = self._area_at(c, 365), self._area_at(c, 730)
        return divide(mul(self.m_group_fee(c), sub(a2, a1)), 30.4) if a2 is not None else None

    def m_rev_disc(self, c):
        if self.m_rmst_h(c) is None:
            return None
        k, w, h, r = self.group_key(c), self.window(c), self.m_selected_horizon(c), self.m_selected_discount(c)
        g = self.cv(k, w)
        sel = g["Tenure"] < h
        if not sel.any():
            days = h
        else:
            ten, nxt, sv = g["Tenure"][sel], g["NextTenure"][sel], g["Survival"][sel]
            nxt = np.where(np.isnan(nxt.astype(float)), h, nxt)
            days = min(int(ten[0]), h) + float(np.sum(sv * (np.minimum(nxt, h) - ten) * (1 + r) ** (-ten / 365)))
        return divide(mul(self.m_group_fee(c), days), 30.4)

    def _d(self, c): return c.tmin if c.tenures is not None else 0

    def m_cond_next_year(self, c):
        d = self._d(c)
        return divide(self._s_at(c, d + 365), self._s_at(c, d))

    def m_days_next_year(self, c):
        d = self._d(c)
        s0 = self._s_at(c, d)
        a0 = 0 if d == 0 else self._area_at(c, d)
        a1 = self._area_at(c, d + 365)
        return divide(sub(a1, a0), s0) if a1 is not None else None

    # ---- 09 prescriptive
    def m_control_p(self, c):
        s = self.m_s_horizon(c)
        return None if s is None else 1 - s

    def m_treat_p(self, c):
        s = self.m_s_horizon(c)
        return None if s is None else 1 - s ** self.m_selected_hr(c)

    def m_avoided(self, c): return mul(1000, sub(self.m_control_p(c), self.m_treat_p(c)))

    def m_req_stops(self, c):
        za, zb, hr = norm.ppf(1 - 0.05 / 2), norm.ppf(0.8), self.m_selected_hr(c)
        return math.ceil(4 * (za + zb) ** 2 / math.log(hr) ** 2) if hr != 1 else None

    def m_req_subs(self, c):
        p = add(self.m_control_p(c), self.m_treat_p(c))
        p = None if p is None else p / 2
        return math.ceil(divide(self.m_req_stops(c), p)) if nz(p) > 0 else None

    # ---- 08 quality
    def m_dq(self, c): return len(self.L.dq)
    def m_left_trunc(self, c): return self.count(self.sub_mask(c) & (self.s["IsLeftTruncated"] == 1))
    def m_left_trunc_share(self, c): return divide(self.m_left_trunc(c), self.m_subscribers(c))

    # ---- 10 subscriber analytics (Phase 4 tables, read independently from the Python outputs)
    def _outputs(self):
        if not hasattr(self, "_sa"):
            out = ROOT / "_PythonNotebook" / "outputs"
            sa = pd.read_parquet(out / "subscriber_analytics.parquet")
            sa["FeeBandLabel"] = sa["FeeBand"]
            self._sa = sa
            self._fc = pd.read_csv(out / "forecast_stops.csv")
            self._hv = pd.read_csv(out / "hypothesis_verdicts.csv")
            self._vs = pd.read_parquet(out / "model" / "survival_visual_sample.parquet")
        return self._sa

    def sa_rows(self, c: Ctx, tier=None):
        sa = self._outputs()
        m = np.ones(len(sa), dtype=bool)
        for col, val in (("Market", c.market), ("Channel", c.channel), ("RatePlan", c.plan), ("FeeBandLabel", c.feeband),
                         ("Cohort", c.cohort), ("risk_tier", c.risk_tier)):
            if val is not None:
                m &= sa[col].to_numpy() == val
        if tier is not None:
            m &= sa["risk_tier"].isin(tier).to_numpy()
        if c.tenures is not None:
            m &= np.isin(sa["Tenure"].to_numpy(), np.asarray(c.tenures))
        if c.date_filtered:
            sd = sa["StartDate"].to_numpy(dtype="datetime64[ns]")
            m &= (sd >= np.datetime64(c.date_from)) & (sd <= np.datetime64(c.date_to))
        return sa.loc[m]

    @staticmethod
    def _sum(s): return float(s.sum()) if len(s) else None
    @staticmethod
    def _avg(s): return float(s.mean()) if len(s) else None
    @staticmethod
    def _cnt(s): return len(s) if len(s) else None

    def m_scored(self, c): return self._cnt(self.sa_rows(c))
    def m_avg_p(self, c): return self._avg(self.sa_rows(c)["p_stop_365"])
    def m_exp_stops(self, c): return self._sum(self.sa_rows(c)["p_stop_365"])
    def m_exp_rev(self, c): return self._sum(self.sa_rows(c)["exp_revenue_365"])
    def m_rev_risk(self, c): return self._sum(self.sa_rows(c)["revenue_at_risk_365"])
    def m_rev_risk_share(self, c): return divide(self.m_rev_risk(c), add(self.m_exp_rev(c), self.m_rev_risk(c)))
    def m_exp_days(self, c): return self._avg(self.sa_rows(c)["exp_days_365"])
    def m_high_risk(self, c): return self._cnt(self.sa_rows(c, ["High", "Very high"]))
    def m_vhigh_risk(self, c): return self._cnt(self.sa_rows(c, ["Very high"]))
    def m_high_share(self, c): return divide(self.m_high_risk(c), self.m_scored(c))
    def m_high_rev_risk(self, c): return self._sum(self.sa_rows(c, ["High", "Very high"])["revenue_at_risk_365"])

    def _protect(self, c):
        r = self.sa_rows(c)
        return r.loc[r["priority"] == "Protect now"]

    def m_protect(self, c): return self._cnt(self._protect(c))
    def m_protect_risk(self, c): return self._sum(self._protect(c)["revenue_at_risk_365"])
    def m_avg_p_km(self, c): return self._avg(self.sa_rows(c)["p_stop_365_segment_km"])

    def _fc_rows(self, c):
        self._outputs()
        s = c.scenario if c.scenario is not None else "central"
        return self._fc.loc[self._fc["scenario"] == s]

    def m_sel_scenario(self, c): return c.scenario if c.scenario is not None else "central"
    def m_fc_stops(self, c): return self._sum(self._fc_rows(c)["stops"])
    def m_fc_existing(self, c):
        f = self._fc_rows(c)
        return self._sum(f.loc[f["component"] == "existing base", "stops"])
    def m_fc_rev(self, c): return self._sum(self._fc_rows(c)["revenue"])

    def m_fc_base_end(self, c):
        f = self._fc_rows(c)
        e = self._sum(f.loc[(f["component"] == "existing base") & (f["month"] == "2007-12"), "active_end"])
        n = self._sum(f.loc[f["component"] == "new starts (cohort of month)", "active_end"])
        return add(e, n)

    def m_fc_net(self, c): return sub(self.m_fc_base_end(c), self.m_active(Ctx()))
    def m_h_supported(self, c): self._outputs(); return int((self._hv["verdict"] == "Supported").sum()) or None
    def m_h_partly(self, c): self._outputs(); return int((self._hv["verdict"] == "Partly Supported").sum()) or None
    def m_vis_sample(self, c): self._outputs(); return len(self._vs)

    # ---- 00 narrative
    def m_headline(self, c):
        net06 = self.m_net_adds(replace(c, date_from=pd.Timestamp("2006-01-01"), date_to=pd.Timestamp("2006-12-31")))
        return ("Active base " + fmt(self.m_active(c), "#,0") + " | 1-year survival " + fmt(self.m_s1y(c), "0.0%")
                + " | median tenure " + fmt(self.m_median(c), "#,0") + " days" + " | 2006 net adds " + fmt(net06, "#,0;-#,0"))

    def m_sentence(self, c):
        s1 = self.m_s1y(c)
        if s1 is None:
            return None
        return (fmt(s1, "0%") + " of new subscribers are still active after one year and " + fmt(self.m_s2y(c), "0%")
                + " after two; half have left by day " + fmt(self.m_median(c), "#,0") + ".")

    def m_context_text(self, c):
        keys = c.compare_by_keys()
        dims = {d for d, _ in keys}
        mems = {m for _, m in keys}
        label = WINDOW_LABELS[c.window] if c.window is not None else "2004-2006 (full window)"
        return ("Window: " + label + " | Group: " + (dims.pop() if len(dims) == 1 else "All")
                + (" - " + mems.pop() if len(mems) == 1 else ""))


MEASURES = {
    "Selected Window Key": "m_selected_window_key", "Selected Group Key": "m_selected_group_key",
    "Tenure Range Start": "m_tenure_range_start", "Tenure Range End": "m_tenure_range_end",
    "Selected Horizon (Days)": "m_selected_horizon", "Selected Target Hazard Ratio": "m_selected_hr",
    "Selected Discount Rate": "m_selected_discount", "Selected Min At Risk": "m_selected_min_at_risk",
    "Test Alpha": "m_test_alpha", "Test Power": "m_test_power", "Truncation Date": "m_truncation_date",
    "Censor Date": "m_censor_date", "Last Data Date": "m_last_data_date",
    "Subscribers": "m_subscribers", "Active Subscribers": "m_active", "Stopped Subscribers": "m_stopped",
    "Active Rate %": "m_active_rate", "Starts": "m_starts", "Stops": "m_stops", "Voluntary Stops": "m_vol",
    "Involuntary Stops": "m_invol", "Migration Stops": "m_mig", "Voluntary Stop Share %": "m_vol_share",
    "Net Adds": "m_net_adds", "Stop-to-Start Ratio": "m_stop_start", "Monthly Fee Run-Rate": "m_run_rate",
    "Average Monthly Fee": "m_avg_fee", "Active Base (End of Period)": "m_base_end",
    "Active Base (Start of Period)": "m_base_start", "Starts PY": "m_starts_py", "Starts YoY %": "m_starts_yoy",
    "Stops PY": "m_stops_py", "Stops YoY %": "m_stops_yoy", "Net Growth Rate %": "m_net_growth",
    "Starts Share of Selection %": "m_starts_share",
    "Population at Risk": "m_pop_at_risk", "Stops in Tenure Range": "m_stops_range", "Hazard": "m_hazard",
    "Hazard Standard Error": "m_hazard_se", "Hazard Lower 95": "m_hazard_lo", "Hazard Upper 95": "m_hazard_hi",
    "Naive Hazard": "m_naive_hazard", "Truncation Bias %": "m_trunc_bias", "Subscriber-Days at Risk": "m_exposure",
    "Stop Rate per 1,000 Subscriber-Days": "m_stop_rate", "Hazard Ratio vs All Segments": "m_hr_vs_all",
    "Hazard Voluntary": "m_haz_v", "Hazard Involuntary": "m_haz_i", "Hazard Migration": "m_haz_m",
    "Voluntary Share of Stops at Tenure": "m_vol_share_tenure", "Low At-Risk Flag": "m_low_at_risk",
    "Fee at Risk": "m_fee_at_risk", "Fee Squared at Risk": "m_feesq_at_risk",
    "Avg Fee of Subscribers at Risk": "m_avg_fee_at_risk", "Avg Fee of Stoppers": "m_avg_fee_stoppers",
    "Avg Fee of Survivors": "m_avg_fee_survivors", "Fee Gap (Stoppers minus Survivors)": "m_fee_gap",
    "Fee Gap Standard Error": "m_fee_gap_se", "Fee Gap Lower 95": "m_fee_gap_lo", "Fee Gap Upper 95": "m_fee_gap_hi",
    "Survival": "m_survival", "Survival (Stored)": "m_survival_stored", "Survival Check (DAX Accumulated)": "m_survival_check",
    "Greenwood Variance Sum": "m_greenwood", "Survival Lower 95": "m_surv_lo", "Survival Upper 95": "m_surv_hi",
    "Cumulative Churn %": "m_cum_churn", "Cumulative Hazard": "m_cum_hazard",
    "Cumulative Incidence Voluntary": "m_cif_v", "Cumulative Incidence Involuntary": "m_cif_i",
    "Cumulative Incidence Migration": "m_cif_m", "Hazard (Group)": "m_hazard_group", "At Risk (Group)": "m_at_risk_group",
    "Hazard (Group) Lower 95": "m_hazard_group_lo", "Hazard (Group) Upper 95": "m_hazard_group_hi",
    "Hazard Voluntary (Group)": "m_haz_v_group", "Hazard Involuntary (Group)": "m_haz_i_group",
    "Area Under Survival": "m_area", "Survival at 90 Days": "m_s90", "Survival at 1 Year": "m_s1y",
    "Survival at 2 Years": "m_s2y", "Survival at 3 Years": "m_s3y", "Survival at Horizon": "m_s_horizon",
    "Median Tenure (Days)": "m_median", "Expected Customer-Days in Year 1": "m_rmst_365",
    "Expected Customer-Days to Horizon": "m_rmst_h", "Constant-Hazard Equivalent": "m_const_hazard",
    "Half-Life (Days)": "m_half_life", "Survival Gap vs All at 1 Year": "m_surv_gap",
    "Median Tenure Gap vs All (Days)": "m_median_gap", "Segment Survival Rank": "m_rank",
    "Group Average Monthly Fee": "m_group_fee", "Expected Revenue per Start to Horizon": "m_rev_h",
    "Year-Two Revenue per Start": "m_rev_y2", "Discounted Revenue per Start to Horizon": "m_rev_disc",
    "Conditional Survival Next Year": "m_cond_next_year", "Expected Days Active Next Year": "m_days_next_year",
    "Control Stop Probability": "m_control_p", "Treatment Stop Probability": "m_treat_p",
    "Stops Avoided per 1,000": "m_avoided", "Required Stops for Test": "m_req_stops",
    "Required Subscribers for Test": "m_req_subs", "Excluded Subscribers (DQ)": "m_dq",
    "Left-Truncated Subscribers": "m_left_trunc", "Left-Truncated Share %": "m_left_trunc_share",
    "Headline Text": "m_headline", "Survival Sentence": "m_sentence", "Selection Context Text": "m_context_text",
    "Scored Subscribers": "m_scored", "Avg 12m Stop Probability": "m_avg_p", "Expected Stops 12m": "m_exp_stops",
    "Expected Revenue 12m": "m_exp_rev", "Revenue at Risk 12m": "m_rev_risk", "Revenue at Risk Share %": "m_rev_risk_share",
    "Expected Days Active 12m": "m_exp_days", "High-Risk Subscribers": "m_high_risk", "Very-High-Risk Subscribers": "m_vhigh_risk",
    "High-Risk Share %": "m_high_share", "High-Risk Revenue at Risk": "m_high_rev_risk", "Protect Now Subscribers": "m_protect",
    "Protect Now Revenue at Risk": "m_protect_risk", "Avg 12m Stop Probability (Segment Curve)": "m_avg_p_km",
    "Selected Forecast Scenario": "m_sel_scenario", "Forecast Stops 2007": "m_fc_stops", "Forecast Existing-Base Stops 2007": "m_fc_existing",
    "Forecast Revenue 2007": "m_fc_rev", "Forecast Active Base End 2007": "m_fc_base_end", "Forecast Net Change in Base 2007": "m_fc_net",
    "Hypotheses Supported": "m_h_supported", "Hypotheses Partly Supported": "m_h_partly", "Visual Sample Subscribers": "m_vis_sample",
}


def evaluate(engine: Engine, measure: str, ctx: Ctx):
    return getattr(engine, MEASURES[measure])(ctx)
