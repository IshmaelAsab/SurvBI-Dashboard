# %% [markdown]
# # 08 · Parametric models and tail extrapolation
#
# **Introduction.** Kaplan-Meier is exact where data exist but says nothing beyond the longest observed tenure and becomes noisy where few customers remain. Forecasts of the existing base need survival for long-tenure customers, so a smooth, defensible **tail model** is required.
#
# **Hypotheses.** None formally; the notebook selects the model used for long-tenure forecasting (Notebooks 11 and 12) and states tenure guarantees.
#
# **Review.** Reference set 2 (distribution fitting, Weibull fitting and Weibull regression studies) compares exponential, Weibull, log-normal and log-logistic fits by AIC and uses accelerated-failure-time regression for percentile tenures. Reference set 1 ("How long", pattern 19) extends survival beyond the maximum observed tenure and tests sensitivity of the long-tail hazard after day 700. Reference set 2 (tolerance intervals) states "at least X days for 90% of customers" with confidence.
#
# **Methodology.**
# 1. Fit four distributions to all subscribers with left truncation and right censoring (weighted maximum likelihood, *lifelines*); compare AIC and fit against Kaplan-Meier.
# 2. Because the anniversary spike breaks any single distribution, fit the **tail** separately: survival conditional on reaching day 730, then extrapolate.
# 3. Sensitivity: how much do long-horizon forecasts move under alternative tail hazards?
# 4. Weibull AFT regression on a 300,000 sample: predicted median tenure by market and channel.
# 5. Distribution-free tolerance statements from the Kaplan-Meier lower confidence band.

# %%
import sys, warnings
sys.path.insert(0, "src")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from lifelines import WeibullFitter, ExponentialFitter, LogNormalFitter, LogLogisticFitter, WeibullAFTFitter
from survbi import data, plots, report, lifetable as lt
from survbi.config import SEED
warnings.filterwarnings("ignore")
plots.style(); pd.set_option("display.width", 180)
obs = data.load("observations_2004_2006")
tab = lt.life_table(obs.EntryT, obs.ExitT, obs.Event)
agg = obs.groupby(["EntryT", "ExitT", "Event"]).size().reset_index(name="w")
agg["T"] = agg.ExitT + 1            # day-t stops are failures at time t+1 (strictly positive durations)

# %% [markdown]
# ## Analysis
# ### 1 · Whole-curve fits

# %%
fits = {}
for name, F in (("Exponential", ExponentialFitter), ("Weibull", WeibullFitter), ("Log-normal", LogNormalFitter), ("Log-logistic", LogLogisticFitter)):
    fits[name] = F().fit(agg["T"], agg.Event, entry=agg.EntryT, weights=agg.w)
fit_tab = pd.DataFrame({n: {"AIC": f.AIC_, "S(365) fitted": float(f.survival_function_at_times(366).iloc[0]),
                            "S(1095) fitted": float(f.survival_function_at_times(1096).iloc[0]),
                            "max |S - KM| days 0-1095": float(np.max(np.abs(np.asarray(f.survival_function_at_times(np.arange(1, 1097)), dtype=float)
                                                                            - tab.S.to_numpy()[:1096])))}
                        for n, f in fits.items()}).T.sort_values("AIC")
fit_tab["S(365) KM"], fit_tab["S(1095) KM"] = lt.value_at(tab, 365), lt.value_at(tab, 1095)
fit_tab

# %%
fig, ax = plt.subplots(figsize=(9, 3.8))
t = np.arange(0, 1096)
ax.plot(t, tab.S[:1096], color=plots.INK, lw=2.5)
ends, labs = [tab.S.iat[1095]], ["Kaplan-Meier"]
for i, (n, f) in enumerate(list(fits.items())[:4]):
    y = f.survival_function_at_times(t + 1).values
    ax.plot(t, y, color=plots.PALETTE[i], lw=1.4, ls="--"); ends.append(y[-1]); labs.append(n)
plots.pct(ax); ax.set_ylim(0, 1.02); ax.set_xlim(0, 1095); ax.set_xlabel("Tenure (days)")
ax.set_title("No single distribution captures the anniversary drop")
ax.legend(labs, loc="upper right")
plots.save(fig, 8, "whole_curve_fits"); plt.show()

# %% [markdown]
# ### 2 · Tail model: survival after day 730

# %%
tail = obs.loc[obs.ExitT >= 730].copy()
tail["entry"] = np.maximum(tail.EntryT, 730) - 730
tail["T"] = tail.ExitT - 730 + 1
ta = tail.groupby(["entry", "T", "Event"]).size().reset_index(name="w")
tail_fits = {n: F().fit(ta["T"], ta.Event, entry=ta.entry, weights=ta.w)
             for n, F in (("Exponential", ExponentialFitter), ("Weibull", WeibullFitter), ("Log-normal", LogNormalFitter), ("Log-logistic", LogLogisticFitter))}
s730 = lt.value_at(tab, 730)
km_cond = tab.loc[tab.tenure >= 730].assign(cond=lambda d: d.S / s730)
check_days = [1095, 1460, 2190, 2920, 3650]
tail_tab = pd.DataFrame({n: {"AIC": f.AIC_, **{f"S({d}|730)": float(f.survival_function_at_times(d - 730 + 1).iloc[0]) for d in check_days}}
                         for n, f in tail_fits.items()}).T.sort_values("AIC")
tail_tab.loc["Kaplan-Meier"] = [np.nan] + [float(km_cond.loc[km_cond.tenure == d, "cond"].iloc[0]) for d in check_days]
tail_tab

# %%
best_tail = tail_tab.drop("Kaplan-Meier").index[0]
bt = tail_fits[best_tail]
fig, ax = plt.subplots(figsize=(9, 3.8))
kc = km_cond.loc[km_cond.tenure <= 6000]
ax.plot(kc.tenure, kc.cond, color=plots.INK, lw=2.5)
tt = np.arange(730, 7301)
ax.plot(tt, bt.survival_function_at_times(tt - 730 + 1).values, color=plots.PALETTE[0], ls="--")
ax.axvspan(tab.loc[tab.at_risk >= 10000, "tenure"].max(), 7300, color="#efeeea", lw=0)
ax.text(4500, 0.85, "fewer than 10,000 at risk", fontsize=8, color=plots.INK2)
plots.pct(ax); ax.set_ylim(0, 1.02); ax.set_xlim(730, 7300); ax.set_xlabel("Tenure (days)"); ax.set_ylabel("Survival given day 730")
ax.set_title(f"Tail model ({best_tail}) against Kaplan-Meier after day 730")
plots.label_lines(ax, [6000, 7300], [kc.cond.iat[-1], float(bt.survival_function_at_times(7300 - 730 + 1).iloc[0])], ["Kaplan-Meier", best_tail],
                  [plots.INK, plots.PALETTE[0]])
plots.save(fig, 8, "tail_model"); plt.show()

# %% [markdown]
# ### 3 · Sensitivity of long-horizon survival to the tail hazard

# %%
h_obs = km_cond.loc[km_cond.tenure.between(1500, 3000)]
base_h = h_obs.stops.sum() / h_obs.at_risk.sum()
sens = pd.DataFrame({"tail daily hazard": [base_h * f for f in (0.8, 1.0, 1.2)], "scenario": ["-20%", "observed 1,500-3,000", "+20%"]})
sens["P(stay one more year)"] = np.exp(-365 * sens["tail daily hazard"])
sens["expected days in next year"] = (1 - np.exp(-365 * sens["tail daily hazard"])) / sens["tail daily hazard"]
sens.set_index("scenario").round(5)

# %% [markdown]
# ### 4 · Weibull AFT regression: predicted median tenure by segment

# %%
smp = obs.loc[obs.EntryT == 0].sample(300_000, random_state=SEED)
X = pd.get_dummies(smp[["Market", "Channel"]]).astype(float).drop(columns=["Market_Metropolis", "Channel_Dealer"])
X["T"], X["E"] = smp.ExitT + 1, smp.Event
aft = WeibullAFTFitter().fit(X, "T", "E")
grid = pd.DataFrame([(m, c) for m in ("Gotham", "Metropolis", "Smallville") for c in ("Dealer", "Store", "Chain", "Mail")], columns=["Market", "Channel"])
G = pd.get_dummies(grid).astype(float).reindex(columns=X.columns.drop(["T", "E"]), fill_value=0)
grid["Weibull AFT median (days)"] = aft.predict_median(G).values
grid.pivot(index="Market", columns="Channel", values="Weibull AFT median (days)").round(0)

# %% [markdown]
# ### 5 · Tenure guarantees (distribution-free tolerance statements)

# %%
tol = []
for p in (0.95, 0.9, 0.8, 0.75):
    tol.append({"share of new subscribers": f"{p:.0%}", "stay at least (days), 95% confidence": int(tab.loc[tab.S_lo >= p, "tenure"].max()),
                "point estimate (days)": int(tab.loc[tab.S >= p, "tenure"].max())})
pd.DataFrame(tol)

# %%
pd.concat([fit_tab.assign(model_scope="whole curve"), tail_tab.drop("Kaplan-Meier").assign(model_scope="tail after day 730")]).reset_index(
    names="distribution").to_csv(data.OUTPUTS / "parametric_fits.csv", index=False)
report.save_results(8, {"best_whole": fit_tab.index[0], "best_tail": best_tail, "tail_params": {k: float(v) for k, v in bt.params_.items()},
                        "tail_daily_hazard_1500_3000": float(base_h)})

# %% [markdown]
# ## Conclusion
# *(From the results above.)* **No single distribution describes the whole curve.** The Weibull has the best AIC, but every whole-curve fit misses the anniversary drop: the Weibull puts one-year survival at about 65% against the observed 69.5%, then overshoots later. Parametric models are therefore **not** used for milestones; the Kaplan-Meier life table is.
#
# **For the tail they work well.** Conditional on reaching day 730, a Weibull tail (best AIC) tracks Kaplan-Meier closely out to about six years (S(2,190 | 730) 33.6% vs 33.3% observed) and sits slightly below it at ten years. That makes it a prudent choice for extrapolation. The observed daily hazard between tenure 1,500 and 3,000 is about 0.06%, so a long-tenure customer has roughly an 80% chance of staying another year. A ±20% change in that tail hazard moves this by only about ±3 points, so long-tenure forecasts are not fragile.
#
# **Segment medians** from the Weibull AFT model (2004+ starters) range from about 430 days for Gotham Chain to about 1,680 days for Smallville Store, consistent with the Kaplan-Meier scorecard. **Tenure guarantees** (95% confidence): 90% of new customers stay at least 90 days and 75% at least about 307 days; the first two weeks already lose 5%.
#
# ## Recommendations
# * Use Kaplan-Meier for all reported milestones. Use the constant tail hazard (observed between days 1,500 and 3,000), checked against the Weibull tail, only to extend survival for long-tenure customers in forecasts and risk scores (Notebooks 10 to 12).
# * Quote "90% stay at least 90 days" in operational planning (for example, for onboarding capacity) instead of averages.
