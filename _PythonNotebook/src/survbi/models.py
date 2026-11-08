"""Hazard regression on the full population: piecewise-exponential (Poisson) model.

With a baseline that is constant within tenure intervals, the Poisson GLM on (events, subscriber-days)
gives the same hazard ratios as a Cox model with a piecewise-constant baseline, and handles left
truncation exactly because exposure is counted only from each subscriber's entry tenure."""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

DEFAULT_CUTS = [0, 30, 90, 180, 330, 360, 390, 545, 700, 730, 760, 1095, 1460, 2190, 100000]


def interval_labels(cuts):
    return [f"{a}-{b - 1}" if b < 100000 else f"{a}+" for a, b in zip(cuts[:-1], cuts[1:])]


def split_exposure(obs: pd.DataFrame, covariates: list, cuts=DEFAULT_CUTS) -> pd.DataFrame:
    """Aggregate subscriber-days at risk and stops by tenure interval x covariates.
    Days at risk in [a, b): max(0, min(exit, b-1) - max(entry, a) + 1); a stop at exit counts in its interval."""
    e, x, ev = obs["EntryT"].to_numpy(), obs["ExitT"].to_numpy(), obs["Event"].to_numpy()
    labels = interval_labels(cuts)
    parts = []
    for (a, b), lab in zip(zip(cuts[:-1], cuts[1:]), labels):
        days = np.minimum(x, b - 1) - np.maximum(e, a) + 1
        sel = days > 0
        if not sel.any():
            continue
        p = obs.loc[sel, covariates].copy()
        p["days"] = days[sel]
        p["events"] = (ev[sel] == 1) & (x[sel] >= a) & (x[sel] < b)
        p["interval"] = lab
        parts.append(p.groupby(covariates + ["interval"], observed=True).agg(days=("days", "sum"),
                                                                           events=("events", "sum")).reset_index())
    out = pd.concat(parts, ignore_index=True)
    out["interval"] = pd.Categorical(out["interval"], categories=labels, ordered=True)
    return out.loc[out["days"] > 0]


def fit_pem(agg: pd.DataFrame, formula: str):
    """Poisson GLM with log(subscriber-days) offset. Returns fitted model."""
    return smf.glm(formula, data=agg, family=sm.families.Poisson(), offset=np.log(agg["days"])).fit()


def hazard_ratios(fit, prefix_map: dict | None = None) -> pd.DataFrame:
    ci = fit.conf_int()
    hr = pd.DataFrame({"term": fit.params.index, "coef": fit.params.values, "se": fit.bse.values,
                       "HR": np.exp(fit.params.values), "HR_lo": np.exp(ci[0].values), "HR_hi": np.exp(ci[1].values),
                       "p_value": fit.pvalues.values})
    hr = hr.loc[~hr["term"].str.startswith(("Intercept", "C(interval"))].reset_index(drop=True)
    if prefix_map:
        def nice(t):
            for k, v in prefix_map.items():
                if t.startswith(k):
                    return v, t.split("[T.")[-1].rstrip("]")
            return t, t
        hr[["factor", "level"]] = hr["term"].apply(lambda t: pd.Series(nice(t)))
    return hr
