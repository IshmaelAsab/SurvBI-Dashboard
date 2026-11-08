# %% [markdown]
# # 12 · Subscriber risk scores and retention-test design
#
# **Introduction.** The earlier notebooks say *where* and *when* risk is high. Operations need *who*: a ranked list of active subscribers by their chance of stopping in the next year and the revenue at stake. And any retention action should be launched as a test that can prove its effect.
#
# **Hypotheses.** None. This notebook produces the risk scores and the test designs used by the Forecast and Risk page and the Retention Test Planner.
#
# **Review.** Reference set 2 (Cox regression study) turns hazard ratios into individual risk; its group-sequential, non-inferiority, superiority-by-margin and equivalence studies size trials on survival endpoints (Schoenfeld events, Lan-DeMets spending); its cluster-randomisation study covers tests by area; its survival calculators convert between hazard, median and survival.
#
# **Methodology.**
# 1. **Model:** piecewise-exponential hazard with fine intervals (the day-365 spike has its own interval), market, channel, fee band and start cohort, plus channel x tenure-period interactions (Notebook 07 showed channel effects are not proportional).
# 2. **Score:** P(stop within 365 days | current tenure d, covariates) = 1 - exp(-cumulative hazard over days d+1 to d+365). Expected days active and revenue at risk follow from the same curve.
# 3. **Back-test:** fit on 2004-2005 data only, score the base active on 31 Dec 2005, compare with who actually stopped in 2006 (discrimination by AUC, calibration by decile).
# 4. **Tiers:** Very high (top 10%), High (next 20%), Medium (next 30%), Low (bottom 40%).
# 5. **Test design:** stops and subscribers needed to detect a hazard ratio of 0.80 to 0.90; three-look O'Brien-Fleming boundaries; a non-inferiority design for a cheaper offer; cluster design effect.

# %%
import sys, time
sys.path.insert(0, "src")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from scipy import stats
from survbi import data, plots, report, lifetable as lt, models
from survbi.config import TRUNCATION, CENSOR
plots.style(); pd.set_option("display.width", 200)
subs = data.load("subscribers")
obs = data.load("observations_2004_2006")
CUTS = [0, 30, 90, 120, 130, 180, 330, 355, 365, 366, 370, 390, 545, 700, 725, 735, 760, 1095, 1460, 2190, 100000]
LABELS = models.interval_labels(CUTS)
PERIOD = {lab: ("early" if int(lab.split("-")[0].rstrip("+")) < 330 else ("anniversary" if int(lab.split("-")[0].rstrip("+")) < 390 else "later")) for lab in LABELS}
COV = ["Market", "Channel", "FeeBand", "Cohort"]
FORMULA = ("events ~ C(interval) + C(Market, Treatment('Metropolis')) + C(Channel, Treatment('Dealer')) + C(FeeBand, Treatment('$30-$39'))"
           " + C(Cohort, Treatment('2004')) + C(Channel, Treatment('Dealer')):C(period, Treatment('early'))")

def prep(df):
    df = df.copy()
    df["FeeBand"] = df.FeeBandKey.map(data.FEE_BANDS)
    df["Cohort"] = df.StartCohortKey.map(data.COHORTS)
    return df

def fit_model(o):
    agg = models.split_exposure(prep(o), COV, CUTS)
    agg["period"] = agg.interval.map(PERIOD).astype(str)
    agg["interval"] = agg.interval.cat.remove_unused_categories()
    return models.fit_pem(agg, FORMULA), agg

def daily_rates(fit, people):
    """Rate per day for every interval for each subscriber's covariate combination: array (n, n_intervals)."""
    combos = people[COV].drop_duplicates().reset_index(drop=True)
    grid = combos.merge(pd.DataFrame({"interval": LABELS}), how="cross")
    grid["interval"] = pd.Categorical(grid.interval, categories=LABELS, ordered=True)
    grid["period"] = grid.interval.map(PERIOD).astype(str)
    grid["rate"] = fit.predict(grid, offset=np.zeros(len(grid)))
    R = grid.pivot_table(index=COV, columns="interval", values="rate", observed=False).reindex(columns=LABELS)
    idx = pd.MultiIndex.from_frame(people[COV])
    return R.reindex(idx).to_numpy()

def cum_hazard(R, a, b):
    """Cumulative hazard over days [a, b) for each row, given piecewise daily rates R."""
    H = np.zeros(len(a))
    for k, (lo, hi) in enumerate(zip(CUTS[:-1], CUTS[1:])):
        days = np.clip(np.minimum(b, hi) - np.maximum(a, lo), 0, None)
        H += days * np.nan_to_num(R[:, k])
    return H

def score(fit, people, tenure, horizon=365):
    R = daily_rates(fit, people)
    d = np.asarray(tenure)
    p = 1 - np.exp(-cum_hazard(R, d + 1, d + 1 + horizon))
    steps = np.linspace(0, horizon, 13).astype(int)
    S = np.column_stack([np.exp(-cum_hazard(R, d + 1, d + 1 + s)) for s in steps])
    exp_days = ((S[:, 1:] + S[:, :-1]) / 2 * np.diff(steps)).sum(1)
    return p, exp_days

# %% [markdown]
# ## Analysis
# ### 1 · Back-test: fit on 2004-2005, predict 2006

# %%
cut = pd.Timestamp("2005-12-31")
past = subs.loc[subs.StartDate <= cut].copy()
stop_c = past.StopDate.where(past.StopDate <= cut)
o = past.assign(StopDate=stop_c, Tenure=np.where(stop_c.notna(), past.Tenure, (cut - past.StartDate).dt.days))
t0 = time.time()
fit_bt, _ = fit_model(data.observe(o, TRUNCATION, cut))
act05 = prep(past.loc[stop_c.isna()])
act05["d"] = (cut - act05.StartDate).dt.days
h_bt = (CENSOR - cut).days
act05["p"], _ = score(fit_bt, act05, act05.d, h_bt)
act05["y"] = (act05.StopDate.notna() & (act05.StopDate <= CENSOR)).astype(int)
auc = stats.mannwhitneyu(act05.p[act05.y == 1], act05.p[act05.y == 0]).statistic / ((act05.y == 1).sum() * (act05.y == 0).sum())
act05["decile"] = pd.qcut(act05.p.rank(method="first"), 10, labels=range(1, 11))
cal = act05.groupby("decile", observed=True).agg(subscribers=("p", "size"), predicted=("p", "mean"), actual=("y", "mean"))
print(f"Back-test ({time.time() - t0:.0f}s): {len(act05):,} active on 31 Dec 2005; AUC = {auc:.3f}; predicted stops {act05.p.sum():,.0f} vs actual {act05.y.sum():,}")
cal.round(3)

# %%
fig, ax = plt.subplots(figsize=(7, 3.8))
ax.bar(cal.index.astype(int) - 0.2, cal.predicted, 0.38, color=plots.PALETTE[0], label="Predicted (fit on 2004-2005)")
ax.bar(cal.index.astype(int) + 0.2, cal.actual, 0.38, color=plots.PALETTE[1], label="Actual 2006")
plots.pct(ax); ax.set_xticks(range(1, 11)); ax.set_xlabel("Risk decile (10 = highest predicted risk)"); ax.set_ylabel("Share stopping in 2006")
ax.set_title(f"Back-test calibration by risk decile (AUC {auc:.2f})"); ax.legend(loc="upper left")
plots.save(fig, 12, "backtest_calibration"); plt.show()

# %% [markdown]
# ### 2 · Score today's active base for 2007

# %%
t0 = time.time()
fit, agg = fit_model(obs)
act = prep(subs.loc[subs.IsActive == 1])
act["p_stop_365"], act["exp_days_365"] = score(fit, act, act.Tenure)
act["exp_revenue_365"] = act.MonthlyFee * act.exp_days_365 / 30.4
act["revenue_at_risk_365"] = act.MonthlyFee * 365 / 30.4 - act.exp_revenue_365
rk = act.p_stop_365.rank(pct=True, method="first")
act["risk_decile"] = np.ceil(rk * 10).clip(1, 10).astype(int)
act["risk_tier"] = pd.cut(rk, [0, 0.4, 0.7, 0.9, 1.0], labels=["Low", "Medium", "High", "Very high"]).astype(str)
print(f"Scored {len(act):,} active subscribers in {time.time() - t0:.0f}s; expected 2007 stops {act.p_stop_365.sum():,.0f}; "
      f"revenue at risk ${act.revenue_at_risk_365.sum() / 1e6:,.0f}M")
tiers = act.groupby("risk_tier").agg(subscribers=("p_stop_365", "size"), mean_p=("p_stop_365", "mean"), expected_stops=("p_stop_365", "sum"),
                                     revenue_at_risk=("revenue_at_risk_365", "sum")).reindex(["Very high", "High", "Medium", "Low"])
tiers["share of expected stops"] = tiers.expected_stops / tiers.expected_stops.sum()
tiers["share of revenue at risk"] = tiers.revenue_at_risk / tiers.revenue_at_risk.sum()
tiers.round(3)

# %%
mix = pd.crosstab([act.Market, act.Channel], act.risk_tier, normalize="index")[["Very high", "High", "Medium", "Low"]]
fig, ax = plt.subplots(figsize=(8, 4.4))
left = np.zeros(len(mix))
cols = [plots.RISK, plots.PALETTE[3], plots.PALETTE[0], "#c9d9ee"]
for c, col in zip(mix.columns, cols):
    ax.barh([f"{m} | {ch}" for m, ch in mix.index], mix[c], left=left, color=col, label=c, edgecolor=plots.SURFACE, lw=1)
    left += mix[c].to_numpy()
plots.pct(ax, "x"); ax.set_xlim(0, 1); ax.set_title("Risk-tier mix of the active base by market and channel")
ax.legend(ncols=4, loc="lower center", bbox_to_anchor=(0.5, -0.22))
plots.save(fig, 12, "risk_tier_mix"); plt.show()

# %% [markdown]
# ### 3 · Retention-test design

# %%
def schoenfeld_events(hr, alpha=0.05, power=0.8, sided=2):
    za = stats.norm.ppf(1 - alpha / sided); zb = stats.norm.ppf(power)
    return int(np.ceil(4 * (za + zb) ** 2 / np.log(hr) ** 2))

pops = {"Whole active base, 12 months": act.p_stop_365.mean(),
        "Very-high-risk tier, 12 months": act.loc[act.risk_tier == "Very high", "p_stop_365"].mean(),
        "High + very high tiers, 12 months": act.loc[act.risk_tier.isin(["High", "Very high"]), "p_stop_365"].mean()}
ann = prep(subs.loc[(subs.IsActive == 1)].sample(200_000, random_state=1))
pa, _ = score(fit, ann, np.full(len(ann), 330), 60)
pops["Customers at day 330, next 60 days (anniversary)"] = pa.mean()
rows = []
for pop, pc in pops.items():
    for hr in (0.80, 0.85, 0.90):
        ev = schoenfeld_events(hr)
        pt = 1 - (1 - pc) ** hr
        n = int(np.ceil(ev / ((pc + pt) / 2)))
        rows.append({"population": pop, "control stop probability": pc, "target hazard ratio": hr, "stops needed": ev,
                     "subscribers needed (both arms)": n, "stops avoided per 1,000 treated": 1000 * (pc - pt)})
designs = pd.DataFrame(rows)
designs.round(3)

# %%
def obf_boundaries(K=3, alpha=0.05):
    """Lan-DeMets O'Brien-Fleming spending, equally spaced looks, symmetric two-sided test at level alpha:
    each side spends alpha/2 with alpha_side(t) = 2 - 2 Phi(z_{alpha/4} / sqrt(t)); boundaries solved numerically."""
    t = np.arange(1, K + 1) / K
    spend = 2 * (2 - 2 * stats.norm.cdf(stats.norm.ppf(1 - alpha / 4) / np.sqrt(t)))
    cov = np.minimum.outer(t, t) / np.sqrt(np.outer(t, t))
    bounds = []
    for k in range(K):
        target = spend[k]
        def crossed(c):
            b = bounds + [c]
            # P(cross at any look <= k) for two-sided boundaries
            inside = stats.multivariate_normal(mean=np.zeros(k + 1), cov=cov[: k + 1, : k + 1]).cdf(np.array(b), lower_limit=-np.array(b))
            return (1 - inside) - target
        from scipy.optimize import brentq
        bounds.append(brentq(crossed, 1.5, 8))
    return pd.DataFrame({"look": range(1, K + 1), "information fraction": t, "cumulative alpha spent": spend, "z boundary": bounds,
                         "nominal p at look": 2 * (1 - stats.norm.cdf(bounds))})
gs = obf_boundaries()
gs.round(4)

# %%
ni_events = int(np.ceil(4 * (stats.norm.ppf(0.975) + stats.norm.ppf(0.8)) ** 2 / np.log(1.10) ** 2))
# Cluster design: market x channel clusters, intra-cluster correlation of one-year stopping (2005 starters)
c05 = obs.loc[obs.StartYear == 2005].assign(stop1y=lambda d: ((d.Event == 1) & (d.ExitT < 365)).astype(int))
cl = c05.groupby(["Market", "Channel"]).stop1y.agg(["mean", "size"])
p_bar = c05.stop1y.mean()
icc = cl["mean"].var(ddof=1) / (cl["mean"].var(ddof=1) + p_bar * (1 - p_bar))
m = cl["size"].mean()
extra = pd.DataFrame({"design": ["Non-inferiority: cheaper offer vs standard (margin HR 1.10, one-sided 2.5%, 80% power)",
                                 "Cluster randomisation by market x channel (12 clusters)"],
                      "result": [f"{ni_events:,} stops needed",
                                 f"ICC {icc:.3f}; average cluster {m:,.0f} customers; design effect {1 + (m - 1) * icc:,.0f}x: impractical, randomise individuals within clusters"]})
extra

# %%
calc = []
for med in (180, 365, 576, 730, 1000):
    h = 1 - 0.5 ** (1 / med)
    calc.append({"median tenure (days)": med, "equivalent constant daily hazard": h, "S(365)": (1 - h) ** 365,
                 "expected days in first year": sum((1 - h) ** np.arange(1, 366))})
pd.DataFrame(calc).round(4)

# %% [markdown]
# ### 4 · Save

# %%
keep = ["SubscriberId", "Market", "Channel", "RatePlan", "FeeBand", "Cohort", "MonthlyFee", "Tenure", "p_stop_365", "exp_days_365",
        "exp_revenue_365", "revenue_at_risk_365", "risk_decile", "risk_tier"]
act[keep].to_parquet(data.PARQUET / "risk_scores_nb12.parquet", index=False)
pd.concat([designs.assign(design="Superiority (two-sided 5%, 80% power)"),
           gs.assign(design="Group-sequential O'Brien-Fleming, 3 looks").rename(columns={"z boundary": "value"}),
           extra.rename(columns={"result": "value"})], ignore_index=True).to_csv(data.OUTPUTS / "retention_test_designs.csv", index=False)
models.hazard_ratios(fit).to_csv(data.OUTPUTS / "risk_model_coefficients.csv", index=False)
report.save_results(12, {"auc_backtest": float(auc), "bt_pred": float(act05.p.sum()), "bt_actual": int(act05.y.sum()),
                         "expected_stops_2007": float(act.p_stop_365.sum()), "revenue_at_risk": float(act.revenue_at_risk_365.sum()),
                         "tiers": tiers[["mean_p", "share of expected stops"]].round(4).to_dict(), "icc": float(icc), "ni_events": ni_events})

# %% [markdown]
# ## Conclusion
# *(From the results above.)*
#
# **The risk score ranks customers correctly but under-states the level of risk.** Fitted only on 2004-2005 data, it put the 31 December 2005 base in ten deciles whose actual 2006 stop rates rose steadily from 17% to 52%. Discrimination is moderate (AUC about 0.63), as expected when the main drivers are tenure and segment rather than individual behaviour. Like the Notebook 09 back-test, it under-predicted the total by about 11% because risk rose in 2006. The scores should be used to **rank and target**, with totals read alongside the forecast range.
#
# **For 2007** the model expects about **727,000 stops** from today's base and about **$183M revenue at risk**. That is higher than the 653,000 from segment survival curves (Notebook 11) because this model also carries the weaker 2006 cohort and fee effects; the two figures bracket the planning range. The **Very high** tier (10% of customers, average 53% chance of stopping) holds 17% of expected stops. The **High and Very high** tiers together (30% of customers) hold about 45% of stops and revenue at risk. Gotham Dealer has the largest share of very-high-risk customers.
#
# **Retention tests are affordable if targeted:**
# * To detect a **20% hazard reduction** (HR 0.80) with 80% power: about **1,300** very-high-risk customers, against about 2,300 from the whole base. A 10% reduction needs about 5,500 and 9,700 respectively.
# * **Anniversary tests** (customers at day 330, followed for 60 days) need more customers (about 5,400 for HR 0.80) but read out in two months.
# * Run tests with **three interim looks** (O'Brien-Fleming boundaries); a cheaper offer can be proven *non-inferior* (margin HR 1.10) with about 3,500 stops.
# * **Randomise individuals, not markets or channels:** with clusters of about 100,000 customers, the design effect makes cluster trials impractical.
#
# ## Recommendations
# * Load the scores into Power BI (Phase 4) and use the risk tier with the value tier to build the "Protect now" list for retention teams.
# * Start with a renewal offer test on very-high-risk Dealer customers approaching day 330: small, fast, and aimed at the biggest pool of revenue at risk.
# * Re-score monthly; re-fit and re-run the back-test quarterly.
