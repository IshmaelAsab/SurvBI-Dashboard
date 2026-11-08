# %% [markdown]
# # 03 · Life table and Kaplan-Meier survival
#
# **Introduction.** This notebook builds the core retention evidence for the whole base: how many customers are at risk each day, how many stop, the daily hazard, the survival curve with its uncertainty, the cumulative hazard and the headline milestones that the executive report quotes.
#
# **Hypotheses.** None tested here. The notebook establishes the reference estimates (milestones and their precision) that later notebooks compare segments against.
#
# **Review.** Reference set 1 ("How long", patterns 3, 5, 13 and 15) builds the tenure-level summary table, derives hazard and survival for every tenure, attaches standard errors, contrasts *retention* with *survival*, and reports the constant-hazard equivalent and half-life. Reference set 2 (Kaplan-Meier, life-table and survival-plot studies) adds Greenwood confidence bands, the Nelson-Aalen cumulative hazard and plotting conventions (S(t), 1 - S(t), H(t), numbers at risk).
#
# **Methodology.** Daily life table with left truncation (window 2004-01-01 to 2006-12-28): at risk = entered by *t* and not yet left; hazard = stops / at risk; Kaplan-Meier S(t) = product of (1 - h); Greenwood variance with log-log 95% band; Nelson-Aalen H(t); restricted mean survival time (RMST). Cross-check against the *lifelines* library.

# %%
import sys, time
sys.path.insert(0, "src")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from survbi import data, plots, report, lifetable as lt
from survbi.config import CENSOR
plots.style(); pd.set_option("display.width", 180)
subs = data.load("subscribers")
obs = data.load("observations_2004_2006")
tab = lt.life_table(obs.EntryT, obs.ExitT, obs.Event, obs.EventType)
print(f"Life table: {len(tab):,} tenure days; {int(tab.stops.sum()):,} stops; {int(tab.censored.sum()):,} censored")

# %% [markdown]
# ## Analysis
# ### 1 · Life table (first days and around the anniversary)

# %%
cols = ["tenure", "entries", "at_risk", "stops", "censored", "hazard", "S", "S_lo", "S_hi", "H"]
pd.concat([tab.loc[tab.tenure <= 5, cols], tab.loc[tab.tenure.between(363, 367), cols]])

# %% [markdown]
# ### 2 · Survival, cumulative churn and cumulative hazard

# %%
v = tab.loc[tab.tenure <= 1095]
fig, axes = plt.subplots(1, 3, figsize=(12, 3.6))
axes[0].fill_between(v.tenure, v.S_lo, v.S_hi, color=plots.PALETTE[0], alpha=0.25, lw=0)
axes[0].plot(v.tenure, v.S, color=plots.PALETTE[0]); axes[0].set_title("Still subscribed S(t)"); plots.pct(axes[0]); axes[0].set_ylim(0, 1)
axes[1].plot(v.tenure, 1 - v.S, color=plots.PALETTE[1]); axes[1].set_title("Cumulative churn 1 - S(t)"); plots.pct(axes[1]); axes[1].set_ylim(0, 1)
axes[2].plot(v.tenure, v.H, color=plots.PALETTE[2]); axes[2].set_title("Cumulative hazard H(t)")
for a in axes:
    a.set_xlabel("Tenure (days)"); a.set_xlim(0, 1095)
for a, t in zip(axes, (365, 365, 365)):
    a.axvline(t, color=plots.NEUTRAL, lw=0.8, ls=":")
fig.suptitle("Three views of the same Kaplan-Meier estimate (95% Greenwood band on S(t) is narrower than the line)",
             x=0.01, ha="left", fontsize=9, color=plots.INK2)
plt.tight_layout(); plots.save(fig, 3, "survival_three_views"); plt.show()

# %% [markdown]
# ### 3 · Milestones

# %%
def ci_at(t):
    r = tab.loc[tab.tenure == t].iloc[0]
    return r.S, r.S_lo, r.S_hi
rows = []
for d in (30, 90, 180, 365, 730, 1095):
    s, lo, hi = ci_at(d)
    rows.append({"milestone": f"S({d})", "value": s, "lo95": lo, "hi95": hi})
s365 = ci_at(365)[0]
const_h = 1 - s365 ** (1 / 365)
extra = [("Median tenure (days)", lt.median_tenure(tab)), ("RMST to 365 days", lt.rmst(tab, 365)),
         ("RMST to 730 days", lt.rmst(tab, 730)), ("RMST to 1,095 days", lt.rmst(tab, 1095)),
         ("Constant-hazard equivalent (daily)", const_h), ("Half-life at constant hazard (days)", np.log(0.5) / np.log(1 - const_h))]
milestones = pd.concat([pd.DataFrame(rows), pd.DataFrame([{"milestone": k, "value": v} for k, v in extra])], ignore_index=True)
milestones

# %% [markdown]
# ### 4 · Precision of the daily hazard
# With millions at risk, daily hazards are precise early on. Precision falls as the risk set shrinks, so long-tenure points must be read with their interval.

# %%
lo, hi = lt.hazard_ci(tab.stops, tab.at_risk)
tab["h_width"] = hi - lo
prec = tab.loc[(tab.at_risk > 0) & (tab.tenure <= 6000)]
fig, ax = plt.subplots(figsize=(8, 3.6))
ax.scatter(prec.at_risk, prec.h_width, s=4, color=plots.PALETTE[0], alpha=0.5)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("Subscribers at risk (log scale)"); ax.set_ylabel("Width of 95% interval (log scale)")
ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:,.0f}"))
ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.2%}" if v >= 1e-4 else f"{v:.3%}"))
ax.set_title("Hazard precision improves with the square root of the risk set")
plots.save(fig, 3, "hazard_precision_vs_at_risk"); plt.show()
tail = {th: int(tab.loc[tab.at_risk >= th, "tenure"].max()) for th in (100000, 10000, 1000, 100)}
print("Last tenure with at least N at risk:", tail)

# %% [markdown]
# ### 5 · Retention is not survival
# *Retention* here is the share of each daily start cohort still active at the cut-off, plotted against the cohort's age. It mixes cohorts of different quality and calendar periods, so it is noisy and not a probability of staying. Survival follows each customer through tenure.

# %%
ret = subs.loc[subs.StartDate >= "2004-01-01"].assign(age=(CENSOR - subs.StartDate).dt.days)
ret = ret.groupby("age").IsActive.mean().loc[:1095]
fig, ax = plt.subplots(figsize=(9, 3.6))
ax.plot(ret.index, ret.values, color=plots.NEUTRAL, lw=0.8)
ax.plot(v.tenure, v.S, color=plots.PALETTE[0])
plots.pct(ax); ax.set_ylim(0, 1.02); ax.set_xlim(0, 1095); ax.set_xlabel("Tenure / cohort age (days)")
ax.set_title("Daily-cohort retention is noisy; survival is the stable measure")
plots.label_lines(ax, [1095, 1095], [ret.iloc[-1], v.S.iloc[-1]], ["Retention", "Survival"], [plots.NEUTRAL, plots.PALETTE[0]])
plots.save(fig, 3, "retention_vs_survival"); plt.show()

# %% [markdown]
# ### 6 · Cross-check with *lifelines*
# Independent library check. *lifelines* counts a subject entering at *e* as at risk for events after *e*, so entries are passed as *e* - 0.5 to match the model's convention (at risk from the entry day).

# %%
from lifelines import KaplanMeierFitter
agg = obs.groupby(["EntryT", "ExitT", "Event"]).size().reset_index(name="w")
t0 = time.time()
kmf = KaplanMeierFitter().fit(agg.ExitT, agg.Event, entry=agg.EntryT - 0.5, weights=agg.w)
check = pd.DataFrame({"tenure": [30, 90, 365, 730, 1095]})
check["survbi"] = [lt.value_at(tab, t) for t in check.tenure]
check["lifelines"] = [float(kmf.survival_function_at_times(t).iloc[0]) for t in check.tenure]
check["abs_diff"] = (check.survbi - check.lifelines).abs()
print(f"lifelines fit on {len(agg):,} weighted rows in {time.time() - t0:.0f}s; max |diff| = {check.abs_diff.max():.1e}")
check

# %% [markdown]
# ## Conclusion
# Corrected for left truncation, **69.5% of new subscribers are still active after one year, 43.0% after two years and 30.1% after three**. Half have left by **day 576**. In its first year a new subscriber is active for about 303 of 365 days on average. The curve is not a smooth decay: it falls quickly in the first weeks, flattens, then **drops sharply at day 365**, the contract anniversary. A constant daily hazard would mislead because risk is concentrated in specific windows (Notebook 04).
#
# Estimates are very precise: the one-year survival interval is about a tenth of a point wide. Precision only becomes a concern beyond about 4,000 days, where fewer than 10,000 subscribers remain at risk.
#
# ## Recommendations
# * Use S(365), S(730) and the median from this life table as the reference milestones in the executive report. Show confidence bands on long-tenure points only.
# * Retire "retention by start cohort at the cut-off" as a KPI; it is not a probability and swings with cohort mix.
# * Use RMST (expected days active) to convert survival into customer-days and revenue (Notebook 10).

# %%
report.save_results(3, {r.milestone: r.value for r in milestones.itertuples()} | {"lifelines_max_diff": float(check.abs_diff.max())})
