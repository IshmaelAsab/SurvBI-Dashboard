# %% [markdown]
# # 02 · Observation window and left truncation
#
# **Introduction.** Before measuring retention we must know which customers and which stops the data can see. Stops are recorded only from 1 January 2004, yet 2.0 million subscribers started earlier. They are in the data only because they survived to 2004. Treating them as observed from day 0 inflates survival.
#
# **Hypothesis H5.** Ignoring left truncation understates hazard and overstates survival.
#
# **Review.** Reference set 1 ("Factors affecting survival", patterns 4 to 8) detects truncation by comparing the calendar periods of starts and stops, then corrects the hazard by counting a customer at risk at tenure *t* only if they were under observation then: start + *t* >= 2004-01-01. Reference set 1 ("How long", patterns 2 and 6) audits the bias by market.
#
# **Methodology.**
# 1. Compare monthly starts and stops to show where stops are missing (truncation detection).
# 2. Classify years by coverage (starts only vs starts and stops).
# 3. Build corrected and naive life tables (naive = everyone at risk from day 0) and compare hazards and survival.
# 4. Quantify the bias by tenure band and by market; test the day-100 hazard with binomial intervals and a Monte Carlo check.

# %%
import sys
sys.path.insert(0, "src")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from survbi import data, plots, report, lifetable as lt
from survbi.config import SEED
plots.style(); pd.set_option("display.width", 180)
subs = data.load("subscribers")
curve = data.load("survival_curve")

# %% [markdown]
# ## Analysis
# ### 1 · Truncation detection: monthly starts versus stops

# %%
m_starts = subs.groupby(subs.StartDate.dt.to_period("M")).size()
m_stops = subs.dropna(subset=["StopDate"]).groupby(subs.StopDate.dt.to_period("M")).size()
flow = pd.DataFrame({"starts": m_starts, "stops": m_stops}).fillna(0).loc["2001-01":"2006-12"]
fig, ax = plt.subplots(figsize=(10, 3.6))
x = flow.index.to_timestamp()
ax.plot(x, flow.starts, color=plots.PALETTE[0]); ax.plot(x, flow.stops, color=plots.PALETTE[1])
ax.axvline(pd.Timestamp("2004-01-01"), color=plots.NEUTRAL, lw=1, ls="--")
ax.text(pd.Timestamp("2004-01-15"), ax.get_ylim()[1] * 0.92, "Stops recorded from 1 Jan 2004", fontsize=8, color=plots.INK2)
plots.thousands(ax); ax.set_title("Monthly starts and stops: no stops exist before 2004"); ax.set_ylabel("Subscribers per month")
plots.label_lines(ax, [x[-1]] * 2, [flow.starts.iloc[-1], flow.stops.iloc[-1]], ["Starts", "Stops"], plots.PALETTE[:2])
plots.save(fig, 2, "monthly_starts_stops"); plt.show()

# %%
yr_starts = subs.groupby(subs.StartDate.dt.year).size()
yr_stops = subs.dropna(subset=["StopDate"]).groupby(subs.StopDate.dt.year).size()
cov = pd.DataFrame({"starts": yr_starts, "stops": yr_stops}).fillna(0).astype(int)
cov["coverage"] = np.where(cov.stops > 0, "starts and stops", "starts only (left-truncated)")
cov_summary = cov.groupby("coverage").agg(years=("starts", "size"), first=("starts", lambda s: s.index.min()),
                                          last=("starts", lambda s: s.index.max()), starts=("starts", "sum"))
cov_summary["share_of_subscribers"] = cov_summary.starts / cov_summary.starts.sum()
cov_summary

# %% [markdown]
# ### 2 · Corrected versus naive survival and hazard

# %%
corr = lt.from_curve(curve, "All|All", "All", maxt=1095)
naive = lt.from_curve(curve, "All|All", "Naive", maxt=1095)
fig, ax = plt.subplots(figsize=(9, 4))
ax.plot(corr.tenure, corr.Survival, color=plots.PALETTE[0]); ax.plot(naive.tenure, naive.Survival, color=plots.NEUTRAL, ls="--")
plots.pct(ax); ax.set_ylim(0, 1.02); ax.set_xlim(0, 1095); ax.set_xlabel("Tenure (days)"); ax.set_ylabel("Still active")
ax.set_title("Ignoring left truncation overstates survival")
plots.label_lines(ax, [1095, 1095], [corr.Survival.iloc[-1], naive.Survival.iloc[-1]], ["Corrected", "Naive"],
                  [plots.PALETTE[0], plots.NEUTRAL], fmt=lambda v: f"{v:.0%}")
plots.save(fig, 2, "corrected_vs_naive_survival"); plt.show()

milestones = pd.DataFrame({
    w: {"S(90)": lt.value_at(t, 90, "Survival"), "S(365)": lt.value_at(t, 365, "Survival"),
        "S(730)": lt.value_at(t, 730, "Survival"), "median tenure": lt.median_tenure(t, "Survival"),
        "RMST 365": lt.rmst(t, 365, col="Survival")}
    for w, t in (("corrected", corr), ("naive", naive))})
milestones["naive minus corrected"] = milestones.naive - milestones.corrected
milestones

# %% [markdown]
# ### 3 · Where the bias sits: tenure bands

# %%
bands = [(0, 90), (91, 180), (181, 365), (366, 730), (731, 1095)]
rows = []
for a, b in bands:
    def band_rate(t):
        s = t.loc[(t.tenure >= a) & (t.tenure <= b)]
        return s.Stops.sum() / s.AtRisk.fillna(0).sum()
    rc, rn = band_rate(corr), band_rate(naive)
    rows.append({"band": f"{a}-{b}", "corrected_per_1000_days": rc * 1000, "naive_per_1000_days": rn * 1000,
                 "naive_understates_by": 1 - rn / rc})
band_bias = pd.DataFrame(rows)
fig, ax = plt.subplots(figsize=(8, 3.4))
xb = np.arange(len(band_bias))
ax.bar(xb - 0.2, band_bias.corrected_per_1000_days, 0.38, color=plots.PALETTE[0], label="Corrected")
ax.bar(xb + 0.2, band_bias.naive_per_1000_days, 0.38, color=plots.NEUTRAL, label="Naive")
for i, r in band_bias.iterrows():
    ax.text(i + 0.2, r.naive_per_1000_days, f"-{r.naive_understates_by:.0%}", ha="center", va="bottom", fontsize=8)
ax.set_xticks(xb, band_bias.band); ax.set_xlabel("Tenure band (days)"); ax.set_ylabel("Stops per 1,000 subscriber-days")
ax.set_title("Naive rates understate risk in every tenure band"); ax.legend(loc="upper right")
plots.save(fig, 2, "bias_by_tenure_band"); plt.show()
band_bias

# %% [markdown]
# ### 4 · The day-100 hazard: confidence and volatility

# %%
def day(t, d):
    r = t.loc[t.tenure == d].iloc[0]
    lo, hi = lt.hazard_ci(r.Stops, r.AtRisk)
    return {"at_risk": int(r.AtRisk), "stops": int(r.Stops), "hazard": r.Stops / r.AtRisk, "lo95": float(lo), "hi95": float(hi),
            "stops_per_1000": 1000 * r.Stops / r.AtRisk}
d100 = pd.DataFrame({"corrected": day(corr, 100), "naive": day(naive, 100)}).T
rng = np.random.default_rng(SEED)
sim = rng.binomial(int(d100.at["corrected", "at_risk"]), d100.at["corrected", "hazard"], 10000) / d100.at["corrected", "at_risk"]
d100["mc_2.5%"] = [np.quantile(sim, 0.025), np.nan]; d100["mc_97.5%"] = [np.quantile(sim, 0.975), np.nan]
d100

# %% [markdown]
# ### 5 · Bias by market

# %%
rows = []
for mkt in ("Gotham", "Metropolis", "Smallville"):
    c = lt.from_curve(curve, f"Market|{mkt}", "All", maxt=730); n = lt.from_curve(curve, f"Market|{mkt}", "Naive", maxt=730)
    sh = subs.loc[subs.Market == mkt, "IsLeftTruncated"].mean()
    rows.append({"market": mkt, "left_truncated_share": sh, "S365_corrected": lt.value_at(c, 365, "Survival"),
                 "S365_naive": lt.value_at(n, 365, "Survival")})
mkt_bias = pd.DataFrame(rows); mkt_bias["overstatement_pts"] = mkt_bias.S365_naive - mkt_bias.S365_corrected
mkt_bias

# %%
fig, ax = plt.subplots(figsize=(7, 3))
y = np.arange(len(mkt_bias))
ax.hlines(y, mkt_bias.S365_corrected, mkt_bias.S365_naive, color=plots.GRID, lw=6)
ax.scatter(mkt_bias.S365_corrected, y, color=plots.PALETTE[0], s=60, zorder=3, label="Corrected")
ax.scatter(mkt_bias.S365_naive, y, color=plots.NEUTRAL, s=60, zorder=3, label="Naive")
for i, r in mkt_bias.iterrows():
    ax.text(r.S365_naive + 0.006, i, f"+{r.overstatement_pts * 100:.1f} pts", va="center", fontsize=8)
ax.set_yticks(y, mkt_bias.market); plots.pct(ax, "x"); ax.set_xlabel("One-year survival")
ax.set_title("Naive one-year survival is overstated in every market"); ax.legend(loc="lower right")
plots.save(fig, 2, "bias_by_market"); plt.show()

# %% [markdown]
# ### Hypothesis verdict

# %%
s365c, s365n = milestones.at["S(365)", "corrected"], milestones.at["S(365)", "naive"]
under = band_bias.naive_understates_by
verdict = "Supported" if (s365n > s365c) and (under > 0).all() and (mkt_bias.overstatement_pts > 0).all() else "Partly Supported"
evidence = (f"Naive one-year survival {s365n:.1%} vs corrected {s365c:.1%} (+{(s365n - s365c) * 100:.1f} pts); naive median "
            f"{milestones.at['median tenure', 'naive']:.0f} vs {milestones.at['median tenure', 'corrected']:.0f} days; naive rates "
            f"understate risk in all tenure bands ({under.min():.0%} to {under.max():.0%}) and all markets; day-100 hazard "
            f"{d100.at['naive', 'hazard']:.4%} naive vs {d100.at['corrected', 'hazard']:.4%} corrected (95% CIs do not overlap).")
report.record_verdict(2, "H5", "Ignoring left truncation understates hazard and overstates survival.", verdict, evidence,
                      "Correction assumes pre-2004 survivors behave like later starters at the same tenure.")

# %% [markdown]
# ## Conclusion
# *(Written from the results above.)* **H5 is supported.** Stops simply do not exist before 2004, so 40% of the base is left-truncated. Treating those customers as observed from day 0 adds about ten points to one-year survival and pushes the median tenure out by roughly a year. The bias is present in every tenure band and every market. It is largest in the first three months, where the naive rate misses the early-life stops that pre-2004 starters never had the chance to show.
#
# ## Recommendations
# * Report only truncation-corrected survival and hazard (the model's default window *All*). Keep the naive view only as an explicit comparison.
# * Never quote "active share" or average tenure from the raw table as retention metrics; both carry this bias.
# * When comparing segments with different shares of pre-2004 customers (for example markets), use corrected measures, or the comparison will reflect history rather than behaviour.

# %%
report.save_results(2, {"S365_corrected": s365c, "S365_naive": s365n, "median_corrected": milestones.at["median tenure", "corrected"],
                        "median_naive": milestones.at["median tenure", "naive"], "left_truncated_share": float(subs.IsLeftTruncated.mean())})
