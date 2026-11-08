# %% [markdown]
# # 04 · Hazard profile and contract-anniversary risk
#
# **Introduction.** Survival tells management how many customers remain. The hazard tells them **when to act**: the days on which a customer still active is most likely to leave.
#
# **Hypothesis H3.** Stop risk spikes around contract anniversaries (about day 365 and day 730).
#
# **Review.** Reference set 1 ("How long", patterns 9 and 10) studies the contract-expiration window, conditional survival after day 390, and how the 365-day hazard changes over calendar time. Reference set 2 (life-table and hazard studies) uses pointwise intervals to separate real spikes from noise.
#
# **Methodology.**
# 1. Daily hazard (left-truncation corrected) with Wilson 95% intervals.
# 2. Spike finder: each day's hazard divided by the median hazard of the surrounding 31 days; flag ratios above 1.5 that are statistically significant.
# 3. Anniversary windows: hazard in days 360 to 370 (and 725 to 735) versus a baseline of days 300 to 350 (and 665 to 715), split by stop reason.
# 4. Calendar time: the 365-day hazard for each anniversary month from 2004 to 2006.

# %%
import sys
sys.path.insert(0, "src")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from survbi import data, plots, report, lifetable as lt
from survbi.config import TRUNCATION, CENSOR
plots.style(); pd.set_option("display.width", 180)
obs = data.load("observations_2004_2006")
subs = data.load("subscribers")
tab = lt.life_table(obs.EntryT, obs.ExitT, obs.Event, obs.EventType)
tab["lo"], tab["hi"] = lt.hazard_ci(tab.stops, tab.at_risk)

# %% [markdown]
# ## Analysis
# ### 1 · Daily hazard over the first three years

# %%
v = tab.loc[tab.tenure <= 1095]
fig, ax = plt.subplots(figsize=(11, 3.8))
ax.fill_between(v.tenure, v.lo, v.hi, color=plots.PALETTE[0], alpha=0.25, lw=0)
ax.plot(v.tenure, v.hazard, color=plots.PALETTE[0], lw=1)
plots.pct(ax, decimals=1); ax.set_xlim(0, 1095); ax.set_xlabel("Tenure (days)"); ax.set_ylabel("Daily hazard")
ax.set_title("Daily stop risk: early-life decline, a sharp spike at the first anniversary, a smaller one at the second")
for d in (365, 730, 1095):
    ax.annotate(f"day {d}: {tab.at[d, 'hazard']:.2%}", (d, tab.at[d, "hazard"]), xytext=(8, -4), textcoords="offset points", fontsize=8)
plots.save(fig, 4, "daily_hazard"); plt.show()

# %% [markdown]
# ### 2 · Spike finder

# %%
h = tab.set_index("tenure").hazard
base = h.rolling(31, center=True, min_periods=15).median()
spk = pd.DataFrame({"hazard": h, "baseline": base, "ratio": h / base, "lo": tab.set_index("tenure").lo,
                    "at_risk": tab.set_index("tenure").at_risk}).loc[1:1460]
spk["significant"] = spk.lo > spk.baseline
spikes = spk.loc[(spk.ratio > 1.5) & spk.significant].sort_values("ratio", ascending=False)
print(f"{len(spikes)} significant spikes (ratio > 1.5) in days 1-1,460")
spikes.head(12)

# %% [markdown]
# ### 3 · The anniversary windows, by stop reason

# %%
def window_rate(a, b, col="stops"):
    s = tab.loc[tab.tenure.between(a, b)]
    return s[col].sum() / s.at_risk.sum()
rows = []
for name, peak, basewin in (("1st anniversary", (360, 370), (300, 350)), ("2nd anniversary", (725, 735), (665, 715)),
                            ("3rd anniversary", (1090, 1100), (1030, 1080))):
    for reason, col in (("All stops", "stops"), ("Voluntary", "stops_V"), ("Involuntary", "stops_I")):
        p, b = window_rate(*peak, col), window_rate(*basewin, col)
        rows.append({"window": name, "reason": reason, "peak_rate": p, "baseline_rate": b, "lift": p / b})
anniv = pd.DataFrame(rows)
anniv

# %%
z = tab.loc[tab.tenure.between(330, 400)]
fig, ax = plt.subplots(figsize=(9, 3.6))
ax.plot(z.tenure, z.h_V, color=plots.PALETTE[0]); ax.plot(z.tenure, z.h_I, color=plots.PALETTE[1])
plots.pct(ax, decimals=1); ax.set_xlabel("Tenure (days)"); ax.set_ylabel("Daily cause-specific hazard")
ax.set_title("The day-365 spike is voluntary: involuntary risk barely moves")
plots.label_lines(ax, [400, 400], [z.h_V.iloc[-1], z.h_I.iloc[-1]], ["Voluntary", "Involuntary"], plots.PALETTE[:2])
plots.save(fig, 4, "anniversary_by_reason"); plt.show()

# %% [markdown]
# ### 4 · The 365-day hazard over calendar time
# For each month, the subscribers whose 365th day of tenure fell in that month and who were still active on it, and the share who stopped that day.

# %%
s = subs.loc[subs.Tenure >= 365].copy()
s["anniv"] = s.StartDate + pd.to_timedelta(365, unit="D")
s = s.loc[(s.anniv >= TRUNCATION) & (s.anniv <= CENSOR)]
s["stop365"] = (s.StopFlag == 1) & (s.Tenure == 365)
ts = s.groupby(s.anniv.dt.to_period("M")).agg(at_risk=("stop365", "size"), stops=("stop365", "sum"))
ts["hazard"] = ts.stops / ts.at_risk
ts["lo"], ts["hi"] = lt.hazard_ci(ts.stops, ts.at_risk)
fig, ax = plt.subplots(figsize=(10, 3.6))
x = ts.index.to_timestamp()
ax.fill_between(x, ts.lo, ts.hi, color=plots.PALETTE[0], alpha=0.25, lw=0); ax.plot(x, ts.hazard, color=plots.PALETTE[0], marker="o", ms=3)
plots.pct(ax, decimals=1); ax.set_ylabel("Hazard on day 365"); ax.set_title("Day-365 hazard by anniversary month")
plots.save(fig, 4, "hazard365_calendar"); plt.show()
yearly = s.groupby(s.anniv.dt.year).agg(at_risk=("stop365", "size"), stops=("stop365", "sum"))
yearly["hazard"] = yearly.stops / yearly.at_risk
yearly

# %% [markdown]
# ### Hypothesis verdict

# %%
a1 = anniv.query("window=='1st anniversary' and reason=='All stops'").iloc[0]
a2 = anniv.query("window=='2nd anniversary' and reason=='All stops'").iloc[0]
top = spikes.index[:3].tolist()
vol_lift = anniv.query("window=='1st anniversary' and reason=='Voluntary'").lift.iat[0]
verdict = "Supported" if (a1.lift > 1.5 and a2.lift > 1.2 and 365 in spikes.index) else "Partly Supported"
evidence = (f"Day-365 hazard {tab.at[365, 'hazard']:.2%} vs {tab.at[364, 'hazard']:.2%} the day before; days 360-370 run at "
            f"{a1.lift:.1f}x the days 300-350 baseline and days 725-735 at {a2.lift:.1f}x their baseline; largest significant spikes at days "
            f"{', '.join(map(str, top))}; the spike is voluntary (voluntary lift {vol_lift:.1f}x).")
report.record_verdict(4, "H3", "Stop risk spikes around contract anniversaries (about day 365 and day 730).", verdict, evidence,
                      "Contract terms are not in the data; the anniversary is inferred from tenure.")

# %% [markdown]
# ## Conclusion
# *(From the results above.)* **H3 is supported.** Risk is not spread evenly. The single riskiest day in a customer's life is the first anniversary: the daily hazard rises from 0.60% on day 364 to **1.98% on day 365**, 6.6 times the surrounding baseline, and stays raised for about four days. Days 360 to 370 run at **9 times** the rate of days 300 to 350. The spike is almost entirely **voluntary**: the voluntary hazard rises 18-fold while the involuntary (non-payment) hazard barely moves (1.1x). This is consistent with customers leaving when a 12-month commitment ends. A smaller spike repeats at the second anniversary (days 725 to 735 at 1.8x baseline). By the third anniversary there is no meaningful spike (1.1x), suggesting most customers are then out of contract.
#
# Two further signals:
# * **Day-365 risk is rising over calendar time.** The hazard on the anniversary day was 1.22% for anniversaries in 2004, 2.23% in 2005 and 2.33% in 2006, so the renewal problem nearly doubled.
# * **A second, smaller risk window at days 122 to 125** (about four months in) runs at 1.7 to 2.1 times its baseline. It is consistent with the end of an introductory offer or a billing change; its cause should be checked with the product team.
#
# ## Recommendations
# * Run anniversary retention: contact customers in days 330 to 360 of their first and second contract years with a renewal offer, before the spike.
# * Make "renewal-window hazard" a tracked KPI by market and channel (Hazard (Group) measure, days 360 to 370), with the day-365 calendar trend on the executive page.
# * Investigate the day-122 to day-125 window (promotions ending, billing events).
# * Design the renewal offer as a controlled test (Notebook 12) so its effect on the day-365 hazard can be measured.

# %%
report.save_results(4, {"h364": tab.at[364, "hazard"], "h365": tab.at[365, "hazard"], "lift_365": a1.lift, "lift_730": a2.lift,
                        "n_spikes": len(spikes), "h365_by_year": yearly.hazard.round(5).to_dict()})
