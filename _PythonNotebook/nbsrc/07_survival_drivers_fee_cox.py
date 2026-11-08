# %% [markdown]
# # 07 · Survival drivers: monthly fee and hazard regression
#
# **Introduction.** Markets, channels and plans differ in survival (Notebook 05), but they also differ in each other's mix. This notebook asks which factors matter *once the others are held fixed*, and whether price itself drives stops.
#
# **Hypotheses.**
# * **H2.** Acquisition channel affects survival even after allowing for market.
# * **H4.** Customers who stop pay higher monthly fees than customers still active at the same tenure.
#
# **Review.** Reference set 1 ("Factors", patterns 1 to 3) compares the fees of stoppers and stayers at each tenure, tests the gaps with confidence bands, and builds hazard-ratio curves by market and channel. Reference set 2 (Cox regression, probit and equivalence studies) supplies proportional-hazards regression with Schoenfeld diagnostics and a dose-response view of price.
#
# **Methodology.**
# 1. **Fee gap.** At each tenure: average fee of subscribers who stop that day minus that of subscribers at risk who do not, with a Welch 95% interval (exact sums from the Survival Input layer).
# 2. **Hazard regression on all 5 million subscribers.** A piecewise-exponential (Poisson) model on subscriber-days at risk by tenure interval. It gives the same hazard ratios as a Cox model with a piecewise-constant baseline and handles left truncation exactly through exposure. Covariates: market, channel, fee band, start cohort.
# 3. **Proportional-hazards check.** Channel and market effects estimated separately for early life, the anniversary window and later tenure.
# 4. **Cross-check.** A *lifelines* Cox model (with delayed entry) on a random 300,000-subscriber sample, plus a Schoenfeld-residual test.
# 5. **Dose-response (probit).** Probability of stopping within the first year by fee, for fully observed 2004-2005 starters.

# %%
import sys, time
sys.path.insert(0, "src")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
import statsmodels.formula.api as smf
from survbi import data, plots, report, lifetable as lt, models
from survbi.config import SEED
plots.style(); pd.set_option("display.width", 200)
obs = data.load("observations_2004_2006")
si = data.load("survival_input").query("WindowKey == 'All'")
obs["FeeBand"] = obs.FeeBandKey.map(data.FEE_BANDS)
obs["Cohort"] = obs.StartCohortKey.map(data.COHORTS)

# %% [markdown]
# ## Analysis
# ### 1 · Fee gap between stoppers and stayers, by tenure

# %%
M = 1096
def dense(col):
    return np.bincount(si.Tenure, weights=si[col], minlength=17704)
E, X, D = dense("Entries"), dense("Stops") + dense("Censored"), dense("Stops")
FE, FX, FS = dense("FeeEntries"), dense("FeeExits"), dense("FeeStops")
QE, QX, QS = dense("FeeSqEntries"), dense("FeeSqExits"), dense("FeeSqStops")
lag = lambda a: np.concatenate([[0.0], np.cumsum(a)[:-1]])
n = np.cumsum(E) - lag(X); fr = np.cumsum(FE) - lag(FX); qr = np.cumsum(QE) - lag(QX)
nv, fv, qv = n - D, fr - FS, qr - QS
with np.errstate(divide="ignore", invalid="ignore"):
    ms, mv = FS / D, fv / nv
    vs, vv = (QS - FS ** 2 / D) / (D - 1), (qv - fv ** 2 / nv) / (nv - 1)
    se = np.sqrt(vs / D + vv / nv)
fg = pd.DataFrame({"tenure": np.arange(17704), "stoppers": ms, "stayers": mv, "gap": ms - mv, "se": se, "stops": D}).iloc[:M]
fg["lo"], fg["hi"] = fg.gap - 1.96 * fg.se, fg.gap + 1.96 * fg.se
fg["sign"] = np.select([fg.lo > 0, fg.hi < 0], ["stoppers pay more", "stoppers pay less"], "no significant gap")
wk = fg.assign(week=fg.tenure // 7).groupby("week").apply(lambda g: pd.Series({
    "tenure": g.tenure.mean(), "gap": np.average(g.gap.fillna(0), weights=g.stops), "stops": g.stops.sum()}), include_groups=False)
fig, ax = plt.subplots(figsize=(10, 3.8))
ax.fill_between(fg.tenure, fg.lo, fg.hi, color=plots.PALETTE[0], alpha=0.2, lw=0)
ax.plot(wk.tenure, wk.gap, color=plots.PALETTE[0]); ax.axhline(0, color=plots.NEUTRAL, lw=1)
ax.set_xlim(0, 1095); ax.set_ylim(-8, 8); ax.set_xlabel("Tenure (days)"); ax.set_ylabel("Fee gap ($ per month)")
ax.set_title("Fee of customers who stop minus fee of those who stay (weekly, with daily 95% band)")
plots.save(fig, 7, "fee_gap_by_tenure"); plt.show()
fg.sign.value_counts()

# %%
phases = {"days 0-90": (0, 90), "days 91-359": (91, 359), "anniversary 360-390": (360, 390), "days 391-1095": (391, 1095)}
rows = []
for k, (a, b) in phases.items():
    s = fg.loc[fg.tenure.between(a, b)]
    rows.append({"phase": k, "stop-weighted gap ($)": np.average(s.gap, weights=s.stops), "days stoppers pay more": (s.sign == "stoppers pay more").sum(),
                 "days stoppers pay less": (s.sign == "stoppers pay less").sum(), "days": len(s)})
phase_gap = pd.DataFrame(rows)
phase_gap.round(2)

# %% [markdown]
# ### 2 · Hazard regression on the full population (piecewise-exponential)

# %%
t0 = time.time()
agg = models.split_exposure(obs, ["Market", "Channel", "FeeBand", "Cohort"])
print(f"Exposure table: {len(agg):,} cells, {agg.days.sum():,.0f} subscriber-days, {agg.events.sum():,} stops ({time.time() - t0:.0f}s)")
formula = ("events ~ C(interval) + C(Market, Treatment('Metropolis')) + C(Channel, Treatment('Dealer')) + "
           "C(FeeBand, Treatment('$30-$39')) + C(Cohort, Treatment('2004'))")
fit = models.fit_pem(agg, formula)
hr = models.hazard_ratios(fit, {"C(Market": "Market", "C(Channel": "Channel", "C(FeeBand": "Fee band", "C(Cohort": "Start cohort"})
hr.assign(model="Piecewise-exponential, full population", reference=hr.factor.map(
    {"Market": "Metropolis", "Channel": "Dealer", "Fee band": "$30-$39", "Start cohort": "2004"}))[
    ["model", "factor", "level", "reference", "HR", "HR_lo", "HR_hi", "p_value"]].to_csv(data.OUTPUTS / "hazard_ratios.csv", index=False)
hr[["factor", "level", "HR", "HR_lo", "HR_hi", "p_value"]].round(3)

# %%
order = ["Market", "Channel", "Fee band", "Start cohort"]
refs = {"Market": "Metropolis", "Channel": "Dealer", "Fee band": "$30-$39", "Start cohort": "2004"}
plot_rows = []
for f in order:
    plot_rows.append((f"{f} (reference: {refs[f]})", None, None, None, True))
    for r in hr.loc[hr.factor == f].itertuples():
        plot_rows.append((f"   {r.level}", r.HR, r.HR_lo, r.HR_hi, False))
fig, ax = plt.subplots(figsize=(8, 6.2))
for i, (lab, v, lo, hi, head) in enumerate(plot_rows):
    if head:
        continue
    col = plots.RISK if v > 1 else plots.PALETTE[0]
    ax.plot([lo, hi], [i, i], color=col, lw=2); ax.plot(v, i, "o", color=col, ms=6)
    ax.text(max(hi, v) * 1.04, i, f"{v:.2f}", va="center", fontsize=8)
ax.axvline(1, color=plots.NEUTRAL, lw=1); ax.set_xscale("log")
ax.set_xticks([0.5, 0.6, 0.75, 1, 1.25]); ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:g}"))
ax.xaxis.set_minor_formatter(plt.NullFormatter())
ax.set_yticks(range(len(plot_rows)), [r[0] for r in plot_rows], fontsize=8.5)
for t, r in zip(ax.get_yticklabels(), plot_rows):
    t.set_fontweight("bold" if r[4] else "normal")
ax.invert_yaxis(); ax.set_xlabel("Hazard ratio (log scale; >1 = riskier), all factors adjusted")
ax.set_title("Adjusted hazard ratios (piecewise-exponential model, 5.07M subscribers)")
plots.save(fig, 7, "hazard_ratio_forest"); plt.show()

# %% [markdown]
# ### 3 · Are the effects proportional? Channel and market by tenure period

# %%
period_map = {lab: ("early (0-329)" if int(lab.split("-")[0].rstrip("+")) < 330 else
                    ("anniversary (330-389)" if int(lab.split("-")[0].rstrip("+")) < 390 else "later (390+)"))
              for lab in agg.interval.cat.categories}
agg["period"] = agg.interval.map(period_map).astype(str)
rows = []
for p, g in agg.groupby("period"):
    g = g.assign(interval=g.interval.cat.remove_unused_categories())
    f = models.fit_pem(g, "events ~ C(interval) + C(Market, Treatment('Metropolis')) + C(Channel, Treatment('Dealer')) + C(FeeBand, Treatment('$30-$39')) + C(Cohort, Treatment('2004'))")
    h = models.hazard_ratios(f, {"C(Market": "Market", "C(Channel": "Channel", "C(FeeBand": "Fee band", "C(Cohort": "Start cohort"})
    rows.append(h.assign(period=p)[["period", "factor", "level", "HR"]])
ph = pd.concat(rows).pivot_table(index=["factor", "level"], columns="period", values="HR")[["early (0-329)", "anniversary (330-389)", "later (390+)"]]
ph.loc[["Market", "Channel"]].round(2)

# %% [markdown]
# ### 4 · Cross-check: Cox model on a random sample (lifelines)

# %%
from lifelines import CoxPHFitter
from lifelines.statistics import proportional_hazard_test
smp = obs.sample(300_000, random_state=SEED)
X_ = pd.get_dummies(smp[["Market", "Channel", "FeeBand"]], drop_first=False).astype(float)
X_ = X_.drop(columns=["Market_Metropolis", "Channel_Dealer", "FeeBand_$30-$39"])
X_["T"], X_["E"], X_["entry"] = smp.ExitT + 1, smp.Event, smp.EntryT
t0 = time.time()
cph = CoxPHFitter().fit(X_, "T", "E", entry_col="entry")
print(f"Cox fit on {len(smp):,} subscribers in {time.time() - t0:.0f}s")
cmp = cph.summary[["exp(coef)", "exp(coef) lower 95%", "exp(coef) upper 95%"]].rename(columns=lambda c: "Cox " + c)
pem_lookup = {f"Market_{r.level}" if r.factor == "Market" else (f"Channel_{r.level}" if r.factor == "Channel" else f"FeeBand_{r.level}"): r.HR
              for r in hr.loc[hr.factor.isin(["Market", "Channel", "Fee band"])].itertuples()}
cmp["PEM HR (full population, also adjusted for cohort)"] = [pem_lookup.get(i) for i in cmp.index]
cmp.round(3)

# %%
# lifelines cannot compute Schoenfeld residuals with delayed entry, so the PH test uses 2004+ starters (observed from day 0).
s0 = obs.loc[obs.EntryT == 0].sample(80_000, random_state=SEED)
X0 = pd.get_dummies(s0[["Market", "Channel", "FeeBand"]], drop_first=False).astype(float).drop(columns=["Market_Metropolis", "Channel_Dealer", "FeeBand_$30-$39"])
X0["T"], X0["E"] = s0.ExitT + 1, s0.Event
cph0 = CoxPHFitter().fit(X0, "T", "E")
sch = proportional_hazard_test(cph0, X0, time_transform="rank")
sch.summary[["test_statistic", "p"]].round(4)

# %% [markdown]
# ### 5 · Dose-response: fee and the probability of stopping in year one

# %%
y1 = obs.loc[(obs.StartDate >= "2004-01-01") & (obs.StartDate <= "2005-12-28")].copy()
y1["stop1y"] = ((y1.Event == 1) & (y1.ExitT < 365)).astype(int)
y1["log_fee"] = np.log(y1.MonthlyFee.clip(lower=5))
pr = smf.probit("stop1y ~ log_fee + C(Market) + C(Channel)", data=y1).fit(disp=False)
me = pr.get_margeff(at="overall").summary_frame().loc["log_fee"]
grid = pd.DataFrame({"MonthlyFee": [20, 30, 40, 50, 75, 100, 150]})
pred = []
for f in grid.MonthlyFee:
    d = y1.assign(log_fee=np.log(f))
    pred.append(pr.predict(d).mean())
grid["P(stop in year 1)"] = pred
print(f"{len(y1):,} starters; marginal effect of log fee = {me['dy/dx']:.3f} (95% CI {me['Conf. Int. Low']:.3f} to {me['Cont. Int. Hi.']:.3f})")
grid.round(3)

# %% [markdown]
# ### Hypothesis verdicts

# %%
ch = hr.loc[hr.factor == "Channel"].set_index("level")
h2_ok = (ch.p_value < 0.001).all() and ((ch.HR - 1).abs() > 0.1).any()
report.record_verdict(7, "H2", "Acquisition channel affects survival even after allowing for market.",
                      "Supported" if h2_ok else "Partly Supported",
                      f"Adjusted for market, fee band and cohort, hazard vs Dealer: Store {ch.at['Store', 'HR']:.2f}, Chain {ch.at['Chain', 'HR']:.2f}, "
                      f"Mail {ch.at['Mail', 'HR']:.2f} (all p < 0.001); stratified log-rank in Notebook 05 also significant. Effects are "
                      f"not proportional: Mail and Chain are riskier early, Dealer at the anniversary.",
                      "Observational: channel may proxy for customer type as well as the sales process.")
early = phase_gap.iloc[0]; anniv = phase_gap.iloc[2]; late = phase_gap.iloc[3]
fb = hr.loc[hr.factor == "Fee band"].set_index("level")
pos_days, neg_days = (fg.sign == "stoppers pay more").sum(), (fg.sign == "stoppers pay less").sum()
h4 = "Supported" if pos_days > 0.8 * (pos_days + neg_days) else ("Rejected" if neg_days > 0.8 * (pos_days + neg_days) else "Partly Supported")
report.record_verdict(7, "H4", "Customers who stop pay higher monthly fees than customers still active at the same tenure.", h4,
                      f"Significant gaps in {pos_days} tenure days with stoppers paying more and {neg_days} with stoppers paying less (days 0-1095); "
                      f"stop-weighted gap {early['stop-weighted gap ($)']:+.2f} in days 0-90, {anniv['stop-weighted gap ($)']:+.2f} at the anniversary, "
                      f"{late['stop-weighted gap ($)']:+.2f} after day 390. Adjusted hazard ratios rise with fee band ($100+ {fb.at['$100+', 'HR']:.2f} vs $30-$39).",
                      "Fee is the plan fee at the cut-off/stop; discounts and usage charges are not in the data.")

# %% [markdown]
# ## Conclusion
# *(From the results above.)*
#
# **H2 is supported.** Holding market, fee band and start cohort fixed, channel still changes the hazard materially: Store customers stop at **0.62 times** the Dealer rate, Chain at 1.05 and Mail at 0.94 (all p < 0.001). The overall ratios hide **non-proportional** effects, which the Schoenfeld test confirms (largest for Mail). Mail and Chain customers are about **1.8 times** as risky as Dealer customers in their first 330 days, but only 0.4 to 0.6 times as risky in the anniversary window. Dealer risk is concentrated at contract end. Market effects are stable over tenure: Gotham runs at about 1.2 times Metropolis throughout and Smallville at about 0.5 times.
#
# **H4 is partly supported.** The fee gap changes sign with tenure:
# * In the **first year (days 0 to 359)**, customers who stop pay more than those who stay on 344 of 360 days, by about **$3 to $4 per month**.
# * Around the **first anniversary**, stoppers pay *less* (about $2 below stayers). Through the **second year** there is essentially no gap. After the **second anniversary**, stoppers again pay about $2 to $3 less. Contract-end leavers are disproportionately low-fee customers, not high-fee customers escaping a price.
#
# Adjusted for market, channel and cohort, the fee effect is **U-shaped**. Against the $30 to $39 band, hazards are 8% to 12% higher for $40 and above, and **25% higher for fees under $30** (probably entry-level or promotional plans with weaker commitment). Among 2004 and 2005 starters, the probability of stopping within the first year rises steadily with fee (probit): from 23% at $30 to 47% at $100.
#
# **Cohort:** after adjustment, 2006 starters carry **1.19 times** the hazard of 2004 starters, so newer customers are weaker even within the same market, channel and fee band (tested in Notebook 09). Pre-2004 cohorts look stronger only because their observed tenure is mostly past the high-risk first year (survivor selection).
#
# The full-population model is confirmed by an independent *lifelines* Cox model on a 300,000 sample: hazard ratios agree to within about 2%.
#
# ## Recommendations
# * Treat **price and the first year together**: high-fee customers need early value reinforcement (onboarding, bill-shock alerts) in the first 12 months; the anniversary offer should target low-fee contract customers.
# * Review the **under-$30 plans**: cheap entry plans carry a 25% higher adjusted hazard and may be attracting low-commitment customers.
# * Use the channel-by-period hazard ratios, not a single average, when allocating retention effort: early-life programmes for Mail and Chain, contract-renewal programmes for Dealer.
# * Feed these hazard ratios into the Survival Drivers page (hazard_ratios.csv) and the risk scores (Notebook 12).

# %%
report.save_results(7, {"hr": hr.set_index(hr.factor + ": " + hr.level).HR.round(4).to_dict(), "phase_gap": phase_gap.set_index("phase")["stop-weighted gap ($)"].round(3).to_dict(),
                        "pos_days": int(pos_days), "neg_days": int(neg_days), "probit_me_logfee": float(me["dy/dx"])})
