# %% [markdown]
# # 09 · Acquisition cohorts, calendar trends and back-testing
#
# **Introduction.** Notebook 01 showed the base shrinking in 2006. Is that because newer customers are weaker, because risk rose for everyone, or both? And can survival estimated on past data predict the next year's stops?
#
# **Hypotheses.**
# * **H6.** Customers who started in 2005 and 2006 survive less well than earlier cohorts.
# * **H8.** The hazard at a fixed tenure rose between 2004 and 2006.
#
# **Review.** Reference set 1 ("How long", patterns 11 and 12; "Factors", patterns 9 and 10) compares survival by start year with the follow-up each cohort allows, estimates hazards using only the stops of one calendar year, and recomputes stop flags and tenures as if the data had been censored at an earlier date, to validate predictions against what then happened.
#
# **Methodology.**
# 1. **Cohorts:** Kaplan-Meier by start year (2004, 2005, 2006, all observed from day 0), compared at tenures every cohort has reached.
# 2. **Calendar windows:** hazards and survival estimated from the stops of 2004, 2005 and 2006 separately (each window applies its own left truncation), so all customers in the base contribute to each year.
# 3. **Back-test:** censor the data at 31 Dec 2005, estimate survival from 2004-2005 only, predict stops in 2006 for the base active on 31 Dec 2005, and compare with actual 2006 stops overall and by market.

# %%
import sys
sys.path.insert(0, "src")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from survbi import data, plots, report, lifetable as lt
from survbi.config import TRUNCATION, CENSOR
plots.style(); pd.set_option("display.width", 180)
subs = data.load("subscribers")
obs = data.load("observations_2004_2006")
curve = data.load("survival_curve")

# %% [markdown]
# ## Analysis
# ### 1 · Survival by start year

# %%
new = obs.loc[obs.StartYear.isin([2004, 2005, 2006])]
coh = lt.life_tables(new, "StartYear", event_type=False)
fig, ax = plt.subplots(figsize=(9, 3.8))
ends = []
for i, (y, t) in enumerate(coh.items()):
    s = t.loc[t.tenure <= min(int(t.tenure.max()), 1090)]
    ax.plot(s.tenure, s.S, color=plots.PALETTE[i]); ends.append((s.tenure.iat[-1], s.S.iat[-1], str(y)))
for (x, yv, lab), c in zip(ends, plots.PALETTE):
    ax.annotate(f"{lab} starters", (x, yv), xytext=(5, 0), textcoords="offset points", fontsize=8.5, va="center")
plots.pct(ax); ax.set_ylim(0, 1.02); ax.set_xlim(0, 1150); ax.set_xlabel("Tenure (days)"); ax.set_title("Survival by start year (each line ends at its maximum follow-up)")
plots.save(fig, 9, "cohort_survival"); plt.show()
cmp_days = [30, 90, 180, 300, 365, 540, 700]
cohort_tab = pd.DataFrame({y: {f"S({d})": (lt.value_at(t, d) if d <= t.loc[t.at_risk > 0, "tenure"].max() else np.nan) for d in cmp_days}
                           | {"subscribers": int((new.StartYear == y).sum()), "max follow-up (days)": int(t.loc[t.at_risk > 0, "tenure"].max())}
                           for y, t in coh.items()})
cohort_tab

# %% [markdown]
# ### 2 · Calendar windows: did risk rise for everyone?

# %%
win = {w: lt.from_curve(curve, "All|All", w, maxt=1095) for w in ("2004", "2005", "2006")}
bands = [(0, 90), (91, 359), (360, 390), (391, 729), (730, 1095)]
rows = []
for a, b in bands:
    r = {"band": f"{a}-{b}"}
    for w, t in win.items():
        s = t.loc[t.tenure.between(a, b)]
        r[w] = 1000 * s.Stops.sum() / s.AtRisk.fillna(0).sum()
    rows.append(r)
wb = pd.DataFrame(rows).set_index("band")
wb["2006 vs 2004"] = wb["2006"] / wb["2004"] - 1
wb.round(3)

# %%
fig, ax = plt.subplots(figsize=(9, 3.6))
xb = np.arange(len(wb))
for i, w in enumerate(("2004", "2005", "2006")):
    ax.bar(xb + (i - 1) * 0.27, wb[w], 0.25, color=plots.PALETTE[i], label=f"Stops in {w}")
ax.set_xticks(xb, wb.index); ax.set_xlabel("Tenure band (days)"); ax.set_ylabel("Stops per 1,000 subscriber-days")
ax.set_title("Hazard by tenure band, estimated separately from each year's stops"); ax.legend(loc="upper left")
plots.save(fig, 9, "calendar_window_hazards"); plt.show()
ws = pd.DataFrame({w: {"S(90)": lt.value_at(t, 90, "Survival"), "S(365)": lt.value_at(t, 365, "Survival"),
                       "S(730)": lt.value_at(t, 730, "Survival"), "median": lt.median_tenure(t, "Survival")} for w, t in win.items()})
ws

# %%
d100 = {w: t.loc[t.tenure == 100].iloc[0] for w, t in win.items()}
h100 = pd.DataFrame({w: {"at_risk": r.AtRisk, "stops": r.Stops, "hazard": r.Stops / r.AtRisk,
                         "lo95": lt.hazard_ci(r.Stops, r.AtRisk)[0], "hi95": lt.hazard_ci(r.Stops, r.AtRisk)[1]} for w, r in d100.items()}).T
h100["lift vs 2004"] = h100.hazard / h100.at["2004", "hazard"] - 1
h100

# %% [markdown]
# ### 3 · Back-test: predict 2006 from data censored at 31 Dec 2005

# %%
cut = pd.Timestamp("2005-12-31")
past = subs.loc[subs.StartDate <= cut].copy()
past["StopDate_c"] = past.StopDate.where(past.StopDate <= cut)
past["Tenure_c"] = np.where(past.StopDate_c.notna(), past.Tenure, (cut - past.StartDate).dt.days)
o = past.assign(StopDate=past.StopDate_c, Tenure=past.Tenure_c)
ob = data.observe(o, TRUNCATION, cut)
active = past.loc[past.StopDate_c.isna()].copy()
active["d"] = (cut - active.StartDate).dt.days
active["stopped_2006"] = active.StopDate.notna() & (active.StopDate <= CENSOR)
h_days = (CENSOR - cut).days

def predict(group_obs, group_active):
    t = lt.life_table(group_obs.EntryT, group_obs.ExitT, group_obs.Event)
    S = t.S.to_numpy(); m = len(S) - 1
    d = group_active.d.clip(upper=m).to_numpy(); d2 = np.minimum(d + h_days, m)
    p = 1 - S[d2] / np.where(S[d] > 0, S[d], np.nan)
    return np.nan_to_num(p)

rows = []
for mkt in ("Gotham", "Metropolis", "Smallville", None):
    go = ob if mkt is None else ob.loc[ob.Market == mkt]
    ga = active if mkt is None else active.loc[active.Market == mkt]
    p = predict(go, ga)
    rows.append({"market": mkt or "All", "active on 31 Dec 2005": len(ga), "predicted 2006 stops": p.sum(),
                 "actual 2006 stops": int(ga.stopped_2006.sum())})
bt = pd.DataFrame(rows)
bt["error %"] = bt["predicted 2006 stops"] / bt["actual 2006 stops"] - 1
bt.round(3)

# %%
active["p"] = predict(ob, active)
active["tenure_band"] = pd.cut(active.d, [-1, 90, 365, 730, 1095, 1825, 100000], labels=["0-90", "91-365", "366-730", "731-1095", "1096-1825", "1826+"])
byband = active.groupby("tenure_band", observed=True).agg(active=("p", "size"), predicted=("p", "sum"), actual=("stopped_2006", "sum"))
byband["error %"] = byband.predicted / byband.actual - 1
byband.round(3)

# %% [markdown]
# ### Hypothesis verdicts

# %%
s180 = cohort_tab.loc["S(180)"]
h6 = "Supported" if (s180[2006] < s180[2004]) and (cohort_tab.loc["S(365)", 2005] < cohort_tab.loc["S(365)", 2004]) else (
     "Partly Supported" if s180[2006] < s180[2004] else "Rejected")
report.record_verdict(9, "H6", "Customers who started in 2005 and 2006 survive less well than earlier cohorts.", h6,
                      f"180-day survival: 2004 starters {s180[2004]:.1%}, 2005 {s180[2005]:.1%}, 2006 {s180[2006]:.1%}; one-year survival 2004 "
                      f"{cohort_tab.loc['S(365)', 2004]:.1%} vs 2005 {cohort_tab.loc['S(365)', 2005]:.1%}. Adjusted cohort hazard ratio (Notebook 07): 2005 0.96, 2006 1.19 vs 2004.",
                      "2006 starters have under one year of follow-up; later-tenure comparisons are not yet possible.")
rise = wb["2006 vs 2004"]
h8 = "Supported" if (rise > 0).all() else ("Partly Supported" if (rise > 0).sum() >= 3 else "Rejected")
report.record_verdict(9, "H8", "The hazard at a fixed tenure rose between 2004 and 2006.", h8,
                      f"Stops per 1,000 subscriber-days, 2006 vs 2004 window: " + "; ".join(f"{b} {v:+.0%}" for b, v in rise.items())
                      + f". Day-100 hazard {h100.at['2004', 'hazard']:.3%} (2004) vs {h100.at['2006', 'hazard']:.3%} (2006).",
                      "Calendar windows mix cohorts; the composition of the at-risk base changes between years.")

# %% [markdown]
# ## Conclusion
# *(From the results above.)*
#
# **H6 is partly supported.** The **2006 cohort is weaker** at every tenure it has reached: 79.5% survival at 180 days against 82.3% for 2004 starters and 83.6% for 2005 starters, and 72.2% at day 300 against 75.9% and 78.0%. The 2005 cohort, however, was slightly *better* than 2004 (71.7% vs 70.4% at one year). The problem is new in 2006, not a steady decline. The adjusted hazard ratio for 2006 starters (1.19 vs 2004, Notebook 07) confirms that the weakness holds within the same market, channel and fee band.
#
# **H8 is partly supported.** Estimated separately from each year's stops, risk rose between 2004 and 2006 in four of five tenure bands: early life +12%, the **anniversary window +45%**, the second year +13% and the third year +39%. Mid-first-year risk (days 91 to 359) fell by a third. The deterioration is concentrated where contracts end, consistent with the rising day-365 hazard in Notebook 04.
#
# **The back-test shows why the trend matters.** Survival estimated from 2004 and 2005 data and applied to the base active on 31 December 2005 predicts **791,000** stops in 2006; **877,000** happened (−9.8%). The model is almost exact for customers in their first year (within 2%) but under-predicts long-tenure customers by 16% to 19% and Smallville by 34%, exactly where risk rose. A forecast that assumes the past repeats would understate next year's losses by about 10%.
#
# ## Recommendations
# * Report the 2006 cohort's weaker early survival to acquisition owners: check what changed in 2006 (offers, channels, credit checks).
# * Forecasts (Notebook 11) must carry a range that allows for continued deterioration: at least +10% on stops relative to a trailing-survival baseline, more for long-tenure and Smallville customers.
# * Re-run this back-test every quarter as a model-health check; a widening gap signals that retention is changing.

# %%
report.save_results(9, {"backtest_error_all": float(bt.loc[bt.market == "All", "error %"].iat[0]),
                        "backtest_errors": bt.set_index("market")["error %"].round(4).to_dict(),
                        "window_S365": ws.loc["S(365)"].round(4).to_dict(), "cohort_S180": s180.round(4).to_dict()})
