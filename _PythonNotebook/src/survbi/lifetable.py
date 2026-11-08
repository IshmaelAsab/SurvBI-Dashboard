"""Discrete-time (daily) survival estimators with left truncation.

Risk-set convention (same as the Power BI model): a subscriber is at risk at tenure t when entry <= t <= exit.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

Z95 = 1.959964


def life_table(entry, exit_, event, event_type=None, weights=None, maxt: int | None = None) -> pd.DataFrame:
    """Dense daily life table: at risk, stops, hazard, Kaplan-Meier S(t), Greenwood log-log 95% band,
    Nelson-Aalen H(t), and cumulative incidence by stop type (V, I, M) when event_type is given."""
    entry = np.asarray(entry, dtype=np.int64)
    exit_ = np.asarray(exit_, dtype=np.int64)
    event = np.asarray(event, dtype=bool)
    w = np.ones(len(entry)) if weights is None else np.asarray(weights, dtype=float)
    m = int(exit_.max()) if maxt is None else int(maxt)
    keep = entry <= m
    entry, ex, ev, w = entry[keep], np.minimum(exit_[keep], m), event[keep] & (exit_[keep] <= m), w[keep]
    n_len = m + 1
    ent = np.bincount(entry, weights=w, minlength=n_len)[:n_len]
    exits = np.bincount(ex, weights=w, minlength=n_len)[:n_len]
    d = np.bincount(ex[ev], weights=w[ev], minlength=n_len)[:n_len]
    n = np.cumsum(ent) - np.concatenate([[0.0], np.cumsum(exits)[:-1]])
    lt = pd.DataFrame({"tenure": np.arange(n_len), "entries": ent, "at_risk": n, "stops": d, "censored": exits - d})
    with np.errstate(divide="ignore", invalid="ignore"):
        h = np.where(n > 0, d / n, 0.0)
        gw = np.where(n > d, d / (n * (n - d)), 0.0)
    s = np.cumprod(1.0 - h)
    lt["hazard"] = np.where(n > 0, h, np.nan)
    lt["S"] = s
    lt["greenwood"] = np.cumsum(gw)
    with np.errstate(divide="ignore", invalid="ignore"):
        se = np.sqrt(lt["greenwood"]) / np.abs(np.log(s))
        lt["S_lo"] = np.where((s > 0) & (s < 1), s ** np.exp(Z95 * se), s)
        lt["S_hi"] = np.where((s > 0) & (s < 1), s ** np.exp(-Z95 * se), s)
    lt["H"] = np.cumsum(h)
    if event_type is not None:
        et = pd.Series(event_type).astype("string").fillna("").to_numpy()[keep]
        s_prev = np.concatenate([[1.0], s[:-1]])
        for k in ("V", "I", "M"):
            sel = ev & (et == k)
            dk = np.bincount(ex[sel], weights=w[sel], minlength=n_len)[:n_len]
            lt[f"stops_{k}"] = dk
            with np.errstate(divide="ignore", invalid="ignore"):
                lt[f"h_{k}"] = np.where(n > 0, dk / n, np.nan)
            lt[f"CIF_{k}"] = np.cumsum(np.where(n > 0, s_prev * dk / np.where(n > 0, n, 1), 0.0))
    return lt


def life_tables(obs: pd.DataFrame, by: str | list | None = None, maxt=None, event_type: bool = True) -> dict:
    """Life tables per group of an observation frame (columns EntryT, ExitT, Event, EventType)."""
    groups = [(None, obs)] if by is None else obs.groupby(by, observed=True)
    out = {}
    for k, g in groups:
        out["All" if k is None else k] = life_table(g["EntryT"], g["ExitT"], g["Event"],
                                                     g["EventType"] if event_type else None, maxt=maxt)
    return out


def from_curve(curve: pd.DataFrame, group_key: str, window: str = "All", maxt=None) -> pd.DataFrame:
    """Dense daily life table from the validated Survival Curve layer (one Compare By group)."""
    g = curve.loc[(curve["GroupKey"] == group_key) & (curve["WindowKey"] == window)].set_index("Tenure").sort_index()
    m = int(g.index.max()) if maxt is None else int(maxt)
    idx = pd.RangeIndex(int(g.index.min()), m + 1)
    lt = pd.DataFrame(index=idx)
    for c in ("AtRisk", "Stops", "StopsV", "StopsI", "StopsM"):
        lt[c] = g[c].reindex(idx)
    lt["Stops"] = lt["Stops"].fillna(0)
    for c in ("Survival", "CumHazard", "CumGreenwood", "CifV", "CifI", "CifM"):
        lt[c] = g[c].reindex(idx).ffill()
    lt.index.name = "tenure"
    return lt.reset_index()


def value_at(lt: pd.DataFrame, t: int, col: str = "S") -> float:
    """Step-function value at tenure t (last row with tenure <= t)."""
    sub = lt.loc[lt["tenure"] <= t, col]
    return float(sub.iloc[-1]) if len(sub) else 1.0


def median_tenure(lt: pd.DataFrame, col: str = "S") -> float:
    hit = lt.loc[lt[col] <= 0.5, "tenure"]
    return float(hit.iloc[0]) if len(hit) else np.nan


def rmst(lt: pd.DataFrame, tau: int, start: int = 0, col: str = "S") -> float:
    """Restricted mean survival: expected days active in [start, tau) per subscriber alive at day 0.
    S(t) holds on [t, t+1); before the first row survival is 1."""
    t = lt["tenure"].to_numpy()
    s = lt[col].to_numpy()
    full = np.ones(tau)
    sel = t < tau
    full[t[sel]] = s[sel]
    full = pd.Series(full).where(np.isin(np.arange(tau), t[sel])).ffill().fillna(1.0).to_numpy()
    return float(full[start:tau].sum())


def conditional_survival(lt: pd.DataFrame, d: int, h: int, col: str = "S") -> float:
    s0 = value_at(lt, d, col)
    return value_at(lt, d + h, col) / s0 if s0 > 0 else np.nan


def survival_array(lt: pd.DataFrame, tail_hazard: float, min_at_risk: int = 1000, maxt: int = 26000) -> np.ndarray:
    """Daily survival S(0..maxt): Kaplan-Meier while at least `min_at_risk` subscribers remain at risk, then a constant
    daily tail hazard (Notebook 08) so long-tenure customers get a stable, extrapolated curve."""
    t = lt["tenure"].to_numpy()
    s = lt["S"].to_numpy()
    ok = t[(lt["at_risk"].to_numpy() >= min_at_risk)]
    last = int(ok.max()) if len(ok) else 0
    out = np.empty(maxt + 1)
    out[: last + 1] = s[: last + 1]
    out[last + 1:] = s[last] * np.exp(-tail_hazard * np.arange(1, maxt - last + 1))
    return out


def expected_days(S: np.ndarray, d: np.ndarray, horizon: int = 365) -> np.ndarray:
    """Expected days active in the next `horizon` days for subscribers still active at tenure d:
    sum_{u=d+1}^{d+h} S(u) / S(d). A subscriber active at the cut-off has survived day d, so S(d) is the conditioning value."""
    c = np.concatenate([[0.0], np.cumsum(S)])
    d = np.asarray(d, dtype=int)
    num = c[d + horizon + 1] - c[d + 1]
    return num / S[d]


def stop_probability(S: np.ndarray, d: np.ndarray, horizon: int = 365) -> np.ndarray:
    """P(stop within the next `horizon` days | active at tenure d) = 1 - S(d + h) / S(d)."""
    d = np.asarray(d, dtype=int)
    return 1 - S[d + horizon] / S[d]


def logrank(tables: dict, tmax: int | None = None) -> dict:
    """k-group log-rank test with delayed entry, from aligned life tables (columns at_risk, stops)."""
    keys = list(tables)
    m = min(int(tables[k]["tenure"].max()) for k in keys)
    m = m if tmax is None else min(m, tmax)
    n = np.vstack([tables[k]["at_risk"].to_numpy()[: m + 1] for k in keys])
    d = np.vstack([tables[k]["stops"].to_numpy()[: m + 1] for k in keys])
    return _logrank_core(n, d, keys)


def _logrank_core(n, d, keys):
    N, D = n.sum(0), d.sum(0)
    ok = N > 1
    n, d, N, D = n[:, ok], d[:, ok], N[ok], D[ok]
    e = n * D / N
    u = (d - e).sum(1)
    f = D * (N - D) / (N - 1)
    k = len(keys)
    V = np.zeros((k, k))
    for i in range(k):
        for j in range(k):
            V[i, j] = np.sum(f * (n[i] / N) * ((i == j) - n[j] / N))
    chi2 = float(u[:-1] @ np.linalg.solve(V[:-1, :-1], u[:-1]))
    return {"groups": keys, "observed": d.sum(1), "expected": e.sum(1), "O_minus_E": u, "chi2": chi2,
            "df": k - 1, "p_value": float(stats.chi2.sf(chi2, k - 1)), "V": V}


def stratified_logrank(tables_by_stratum: dict, tmax: int | None = None) -> dict:
    """Mantel-Haenszel / stratified log-rank: sum O-E and variance across strata (same group keys in each)."""
    total_u, total_V, keys = None, None, None
    for s, tables in tables_by_stratum.items():
        r = logrank(tables, tmax)
        keys = r["groups"]
        total_u = r["O_minus_E"] if total_u is None else total_u + r["O_minus_E"]
        total_V = r["V"] if total_V is None else total_V + r["V"]
    chi2 = float(total_u[:-1] @ np.linalg.solve(total_V[:-1, :-1], total_u[:-1]))
    df = len(keys) - 1
    return {"groups": keys, "O_minus_E": total_u, "chi2": chi2, "df": df, "p_value": float(stats.chi2.sf(chi2, df))}


def hazard_ci(stops, at_risk, z: float = Z95):
    """Binomial (Wilson) 95% interval for a daily hazard."""
    n = np.asarray(at_risk, dtype=float)
    p = np.divide(stops, n, out=np.zeros_like(n), where=n > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        denom = 1 + z ** 2 / n
        centre = (p + z ** 2 / (2 * n)) / denom
        half = z * np.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / denom
    return np.where(n > 0, centre - half, np.nan), np.where(n > 0, centre + half, np.nan)
