# %% [markdown]
# # 11 · Forecast: stops, base and revenue for 2007
#
# **Introduction.** Planning needs to know how many customers and how much revenue the business will lose next year if nothing changes, and the range around that number.
#
# **Hypotheses.** None. The notebook produces the 2007 forecast and its range for the Forecast and Risk page.
#
# **Review.** Reference set 1 ("How long", pattern 19) forecasts stops for the existing base from conditional survival at each customer's current tenure, adds new starts with their own survival, extends the curve beyond the observed tenure, and audits the forecast. Notebook 09 back-tested this approach: trailing survival under-predicted 2006 stops by 9.8%.
#
# **Methodology.**
# * **Existing base (2.39M active on 28 Dec 2006):** each subscriber's daily survival from their market-channel life table, conditional on current tenure, extended with the tail hazard (Notebook 08). Expected stops and revenue by month for the 12 months to 28 Dec 2007.
# * **New starts:** monthly starts under three scenarios (low = 2006 monthly average less 20%; central = 2006 average; high = 2005 average), with survival from 2005-2006 starters.
# * **Range:** *central* uses 2004-2006 survival. *High-risk* inflates hazards for existing customers by the 2006 back-test bias (+10.9% on stops: actual 876,809 / predicted 790,898). *Low-risk* deflates them by the same amount. Forecasts are always shown as a range, never as a single number.

# %%
import sys
sys.path.insert(0, "src")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from survbi import data, plots, report, lifetable as lt
from survbi.config import CENSOR
plots.style(); pd.set_option("display.width", 200)
subs = data.load("subscribers")
obs = data.load("observations_2004_2006")
TAIL_H = report.load_results(8)["tail_daily_hazard_1500_3000"]
BIAS = 876809 / 790897.577          # Notebook 09 back-test: actual / predicted 2006 stops
months = pd.period_range("2007-01", "2007-12", freq="M")
day_month = pd.date_range(CENSOR + pd.DateOffset(days=1), periods=365).to_period("M")   # forecast day k -> month
month_idx = np.array([months.get_loc(m) if m in months else 11 for m in day_month])

# %% [markdown]
# ## Analysis
# ### 1 · Existing base

# %%
seg_tabs = lt.life_tables(obs, ["Market", "Channel"], event_type=False)
act = subs.loc[subs.IsActive == 1, ["Market", "Channel", "MonthlyFee", "Tenure"]]
def base_forecast(scale):
    rows = []
    for (m, c), t in seg_tabs.items():
        S = lt.survival_array(t, TAIL_H)
        if scale != 1:                                   # proportional hazards shift: S' = S ^ scale after current tenure
            S = S ** scale
        g = act.loc[(act.Market == m) & (act.Channel == c)]
        d = g.Tenure.to_numpy()
        # survival to each forecast day k = 1..365, conditional on being active at tenure d
        cond = S[d[:, None] + np.arange(1, 366)[None, :]] / S[d][:, None]
        alive_prev = np.hstack([np.ones((len(d), 1)), cond[:, :-1]])
        stops_day = (alive_prev - cond).sum(0)
        fee_day = (g.MonthlyFee.to_numpy()[:, None] / 30.4 * cond).sum(0)
        rows.append(pd.DataFrame({"market": m, "channel": c, "month": months[month_idx].astype(str),
                                  "stops": stops_day, "revenue": fee_day, "active_end": cond.sum(0) * 0 + np.r_[cond.sum(0)]})
                    .groupby(["market", "channel", "month"], as_index=False).agg(stops=("stops", "sum"), revenue=("revenue", "sum"), active_end=("active_end", "last")))
    return pd.concat(rows, ignore_index=True)
existing = {k: base_forecast(s) for k, s in (("low", 1 / BIAS), ("central", 1.0), ("high", BIAS))}
summ = pd.DataFrame({k: {"stops 2007": v.stops.sum(), "revenue 2007 ($M)": v.revenue.sum() / 1e6,
                         "active on 28 Dec 2007": v.groupby(["market", "channel"]).active_end.last().sum()} for k, v in existing.items()}).T
summ.round(0)

# %% [markdown]
# ### 2 · New starts in 2007

# %%
st = subs.groupby(subs.StartDate.dt.to_period("M")).size()
avg06, avg05 = st.loc["2006-01":"2006-12"].mean(), st.loc["2005-01":"2005-12"].mean()
new_obs = obs.loc[obs.StartYear >= 2005]
S_new = lt.survival_array(lt.life_table(new_obs.EntryT, new_obs.ExitT, new_obs.Event), TAIL_H)
fee_new = subs.loc[subs.StartYear == 2006, "MonthlyFee"].mean()
def new_forecast(per_month):
    rows = []
    for i, mth in enumerate(months):
        start_day = (mth.start_time - (CENSOR + pd.DateOffset(days=1))).days
        days_left = 365 - start_day
        alive = S_new[: days_left + 1]
        rows.append({"month_start": str(mth), "starts": per_month, "stops_in_2007": per_month * (1 - alive[-1]),
                     "revenue_2007": per_month * fee_new / 30.4 * alive[:-1].sum(), "active_end": per_month * alive[-1]})
    return pd.DataFrame(rows)
new = {k: new_forecast(v) for k, v in (("low", avg06 * 0.8), ("central", avg06), ("high", avg05))}
pd.DataFrame({k: {"starts 2007": v.starts.sum(), "stops among 2007 starters": v.stops_in_2007.sum(), "revenue ($M)": v.revenue_2007.sum() / 1e6,
                  "active on 28 Dec 2007": v.active_end.sum()} for k, v in new.items()}).T.round(0)

# %% [markdown]
# ### 3 · Combined forecast with range

# %%
# The pessimistic scenario pairs high existing-base risk with low starts; the optimistic pairs low risk with high starts.
combos = {"pessimistic": ("high", "low"), "central": ("central", "central"), "optimistic": ("low", "high")}
rows = []
for name, (r, s) in combos.items():
    e, n = existing[r], new[s]
    rows.append({"scenario": name, "existing-base stops": e.stops.sum(), "new-start stops": n.stops_in_2007.sum(),
                 "total stops": e.stops.sum() + n.stops_in_2007.sum(), "starts": n.starts.sum(),
                 "active base end-2007": e.groupby(["market", "channel"]).active_end.last().sum() + n.active_end.sum(),
                 "revenue 2007 ($M)": (e.revenue.sum() + n.revenue_2007.sum()) / 1e6})
fc = pd.DataFrame(rows).set_index("scenario")
fc["net change in base"] = fc["active base end-2007"] - len(act)
fc.round(0)

# %%
mstops = pd.DataFrame({k: existing[k].groupby("month").stops.sum() for k in existing})
fig, ax = plt.subplots(figsize=(9, 3.6))
x = np.arange(12)
ax.fill_between(x, mstops["low"], mstops["high"], color=plots.PALETTE[0], alpha=0.2, lw=0)
ax.plot(x, mstops["central"], color=plots.PALETTE[0], marker="o", ms=4)
hist = subs.loc[(subs.StopDate >= "2006-01-01")].groupby(subs.StopDate.dt.month).size().reindex(range(1, 13)).to_numpy()
ax.plot(x, hist, color=plots.NEUTRAL, ls="--")
ax.set_xticks(x, [m.strftime("%b") for m in months.to_timestamp()]); plots.thousands(ax); ax.set_ylabel("Stops per month (existing base)")
ax.set_title("2007 stops from today's base: central forecast with back-test range")
plots.label_lines(ax, [11, 11], [mstops["central"].iat[-1], hist[-1]], ["2007 forecast", "2006 actual (all stops)"], [plots.PALETTE[0], plots.NEUTRAL])
plots.save(fig, 11, "monthly_stop_forecast"); plt.show()

# %%
seg = existing["central"].groupby(["market", "channel"]).agg(stops=("stops", "sum"), revenue=("revenue", "sum")).reset_index()
seg["active_now"] = seg.apply(lambda r: int(((act.Market == r.market) & (act.Channel == r.channel)).sum()), axis=1)
seg["stop rate 2007"] = seg.stops / seg.active_now
seg.sort_values("stops", ascending=False).round(3)

# %% [markdown]
# ### 4 · Export

# %%
out = []
for r in ("low", "central", "high"):
    e = existing[r].assign(scenario={"low": "optimistic", "central": "central", "high": "pessimistic"}[r], component="existing base")
    out.append(e)
for s in ("low", "central", "high"):
    n = new[s]
    out.append(pd.DataFrame({"market": "All", "channel": "All", "month": n.month_start, "stops": n.stops_in_2007, "revenue": n.revenue_2007,
                             "active_end": n.active_end, "scenario": {"low": "pessimistic", "central": "central", "high": "optimistic"}[s],
                             "component": "new starts (cohort of month)"}))
forecast = pd.concat(out, ignore_index=True)
forecast.to_csv(data.OUTPUTS / "forecast_stops.csv", index=False)
report.save_results(11, {"total_stops": fc["total stops"].round(0).to_dict(), "revenue_2007_M": fc["revenue 2007 ($M)"].round(1).to_dict(),
                         "base_end_2007": fc["active base end-2007"].round(0).to_dict(), "bias_factor": BIAS})
print(f"Saved forecast_stops.csv: {len(forecast):,} rows")

# %% [markdown]
# ## Conclusion
# *(From the results above.)*
#
# **Today's base will lose between about 600,000 and 710,000 customers in 2007** (central about 653,000, or 27% of the 2.39M active). That is roughly $945M to $975M of revenue from the existing base instead of the $1,125M run-rate. Gotham Dealer alone accounts for 261,000 of the central stops (37% of its base), four times more than any other segment.
#
# **Whether the base shrinks depends on acquisition:**
# * **Central** (starts at the 2006 level, survival as 2004-2006): about 767,000 stops in total, the base falls by about **111,000 (−4.7%)** to about 2.28M, and revenue is about $1.10bn.
# * **Pessimistic** (risk rising as it did in 2006, starts 20% lower): the base falls by about **277,000 (−11.6%)**.
# * **Optimistic** (2005-level starts, risk easing): the base grows by about 470,000. This needs acquisition back at 2005 volumes, which 2006 did not achieve.
#
# The range is anchored on the Notebook 09 back-test, in which trailing survival under-predicted actual stops by about 10%. The central case should therefore be read as *optimistic about retention* unless the 2006 deterioration reverses. Monthly stops peak early in the year and decline as the at-risk base shrinks.
#
# ## Recommendations
# * Plan 2007 on the **central-to-pessimistic** range: a shrinking base of 2.1M to 2.3M unless starts recover.
# * Set a retention target in stops avoided: for example, reducing existing-base hazard by 10% avoids about 50,000 to 60,000 stops (the gap between central and the low-risk case).
# * Prioritise Gotham Dealer: 40% of forecast existing-base stops.
# * Refresh the forecast quarterly with re-estimated survival and compare it to actuals.
