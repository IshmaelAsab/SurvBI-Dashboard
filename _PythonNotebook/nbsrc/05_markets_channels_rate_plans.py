# %% [markdown]
# # 05 · Markets, channels and rate plans
#
# **Introduction.** Where, and through which channel, does the business keep customers longest? This notebook compares survival across markets, acquisition channels, rate plans and fee bands, tests the differences formally, and shows at which tenures they arise.
#
# **Hypothesis H1.** Survival differs materially between markets.
#
# *H2 (channel matters after allowing for market) is tested here with a stratified test and confirmed in Notebook 07 with a multivariable model.*
#
# **Review.** Reference set 1 ("How long", patterns 6 to 8; "Factors", pattern 3) builds market survival curves, hazard differentials by tenure and expected first-year customer-days by market. Reference set 2 (Kaplan-Meier/log-rank and Mantel-Haenszel studies) supplies the k-group log-rank test and the stratified (Mantel-Haenszel) version that removes confounding by a third factor.
#
# **Methodology.** Kaplan-Meier with left truncation by segment; k-group log-rank tests on daily risk sets; stratified log-rank of channel within market; hazard ratios by tenure band (segment rate / overall rate); scorecard of one-year survival, median and RMST. With millions of subscribers almost any difference is significant, so **effect sizes** (survival gaps in points, days of expected tenure) decide materiality: a gap of 5 points or more in one-year survival is treated as material.

# %%
import sys
sys.path.insert(0, "src")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from survbi import data, plots, report, lifetable as lt
plots.style(); pd.set_option("display.width", 180)
obs = data.load("observations_2004_2006")
curve = data.load("survival_curve")
obs["FeeBand"] = obs.FeeBandKey.map(data.FEE_BANDS)

# %% [markdown]
# ## Analysis
# ### 1 · Survival curves by market, channel and rate plan

# %%
def curves(dim, members, title, name):
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ends, labs = [], []
    for i, m in enumerate(members):
        c = lt.from_curve(curve, f"{dim}|{m}", "All", maxt=1095)
        ax.plot(c.tenure, c.Survival, color=plots.PALETTE[i]); ends.append(c.Survival.iloc[-1]); labs.append(m)
    plots.pct(ax); ax.set_ylim(0, 1.02); ax.set_xlim(0, 1095); ax.set_xlabel("Tenure (days)"); ax.set_ylabel("Still active")
    ax.set_title(title)
    if len(members) <= 4:
        plots.label_lines(ax, [1095] * len(members), ends, labs, plots.PALETTE[:len(members)], fmt=lambda v: f"{v:.0%}")
    else:
        ax.legend(members, loc="upper right", ncols=2)
    plots.save(fig, 5, name); plt.show()
curves("Market", ["Gotham", "Metropolis", "Smallville"], "Smallville keeps customers far longer than Gotham", "km_market")
curves("Channel", ["Dealer", "Store", "Chain", "Mail"], "Survival by acquisition channel", "km_channel")
curves("Rate Plan", ["Bottom", "Middle", "Top"], "Higher-priced plans lose customers faster", "km_rate_plan")

# %% [markdown]
# ### 2 · Scorecard and log-rank tests

# %%
rows = []
for dim, col in (("Market", "Market"), ("Channel", "Channel"), ("Rate Plan", "RatePlan"), ("Fee Band", "FeeBand")):
    tabs = lt.life_tables(obs, col, event_type=False)
    test = lt.logrank(tabs)
    for k, t in tabs.items():
        rows.append({"dimension": dim, "member": k, "subscribers": int((obs[col] == k).sum()), "S365": lt.value_at(t, 365),
                     "S730": lt.value_at(t, 730), "median_days": lt.median_tenure(t), "RMST365": lt.rmst(t, 365),
                     "chi2": test["chi2"], "df": test["df"], "p_value": test["p_value"]})
score = pd.DataFrame(rows)
gap = score.groupby("dimension").S365.agg(lambda s: s.max() - s.min()).rename("S365_range_pts")
score.round(4)

# %%
gap.to_frame()

# %% [markdown]
# ### 3 · Does channel matter once market is held fixed? (stratified log-rank)

# %%
strata = {m: lt.life_tables(g, "Channel", event_type=False) for m, g in obs.groupby("Market")}
unstrat = lt.logrank(lt.life_tables(obs, "Channel", event_type=False))
strat = lt.stratified_logrank(strata)
within = score.loc[score.dimension == "Channel"][["member"]].copy()
ch_by_mkt = pd.DataFrame({m: {c: lt.value_at(t, 365) for c, t in tabs.items()} for m, tabs in strata.items()})
pd.DataFrame({"unstratified_chi2": [unstrat["chi2"]], "stratified_chi2": [strat["chi2"]], "df": [strat["df"]],
              "stratified_p": [strat["p_value"]]})

# %%
ch_by_mkt.style.format("{:.1%}") if False else ch_by_mkt.round(3)

# %% [markdown]
# ### 4 · Where segments differ: hazard ratio by tenure band

# %%
bands = [(0, 90), (91, 180), (181, 359), (360, 390), (391, 729), (730, 1095)]
overall = lt.life_table(obs.EntryT, obs.ExitT, obs.Event)
def band_rates(t):
    return [t.loc[t.tenure.between(a, b), "stops"].sum() / t.loc[t.tenure.between(a, b), "at_risk"].sum() for a, b in bands]
base = np.array(band_rates(overall))
hr = {}
for dim, col, members in (("Market", "Market", ["Gotham", "Metropolis", "Smallville"]), ("Channel", "Channel", ["Dealer", "Store", "Chain", "Mail"])):
    tabs = lt.life_tables(obs, col, event_type=False)
    for m in members:
        hr[f"{dim}: {m}"] = np.array(band_rates(tabs[m])) / base
hr = pd.DataFrame(hr, index=[f"{a}-{b}" for a, b in bands]).T
fig, ax = plt.subplots(figsize=(9, 3.8))
im = ax.imshow(np.log2(hr.values), cmap="RdBu_r", vmin=-1.5, vmax=1.5, aspect="auto")
ax.set_xticks(range(hr.shape[1]), hr.columns); ax.set_yticks(range(hr.shape[0]), hr.index); ax.grid(False)
for i in range(hr.shape[0]):
    for j in range(hr.shape[1]):
        ax.text(j, i, f"{hr.values[i, j]:.2f}", ha="center", va="center", fontsize=8,
                color="white" if abs(np.log2(hr.values[i, j])) > 0.9 else plots.INK)
ax.set_xlabel("Tenure band (days)"); ax.set_title("Hazard ratio vs all subscribers, by tenure band (red = riskier)")
plots.save(fig, 5, "hazard_ratio_heatmap"); plt.show()

# %% [markdown]
# ### 5 · Market x channel scorecard

# %%
rows = []
for (m, c), g in obs.groupby(["Market", "Channel"]):
    t = lt.life_table(g.EntryT, g.ExitT, g.Event)
    rows.append({"market": m, "channel": c, "subscribers": len(g), "S365": lt.value_at(t, 365), "median_days": lt.median_tenure(t),
                 "RMST365": lt.rmst(t, 365), "avg_fee": g.MonthlyFee.mean()})
mc = pd.DataFrame(rows).sort_values("S365", ascending=False)
mc.round(3)

# %%
fig, ax = plt.subplots(figsize=(8, 4))
lab = mc.market + " | " + mc.channel
ax.barh(lab[::-1], mc.S365[::-1], color=[plots.PALETTE[["Gotham", "Metropolis", "Smallville"].index(m)] for m in mc.market[::-1]])
for i, v in enumerate(mc.S365[::-1]):
    ax.text(v + 0.005, i, f"{v:.0%}", va="center", fontsize=8)
plots.pct(ax, "x"); ax.set_xlim(0.4, 1); ax.set_xlabel("One-year survival")
ax.set_title("One-year survival by market and channel (colour = market)")
plots.save(fig, 5, "market_channel_s365"); plt.show()

# %% [markdown]
# ### Hypothesis verdict

# %%
mk = score.loc[score.dimension == "Market"].set_index("member")
material = gap["Market"] >= 0.05
verdict = "Supported" if (mk.p_value.max() < 0.001 and material) else ("Partly Supported" if mk.p_value.max() < 0.001 else "Rejected")
evidence = (f"One-year survival Smallville {mk.at['Smallville', 'S365']:.1%}, Metropolis {mk.at['Metropolis', 'S365']:.1%}, Gotham "
            f"{mk.at['Gotham', 'S365']:.1%} (range {gap['Market'] * 100:.1f} pts); median {mk.at['Smallville', 'median_days']:.0f} vs "
            f"{mk.at['Gotham', 'median_days']:.0f} days; log-rank chi2 = {mk.chi2.iat[0]:,.0f} on 2 df (p < 0.001); Gotham hazard above "
            f"average in every tenure band.")
report.record_verdict(5, "H1", "Survival differs materially between markets.", verdict, evidence,
                      "Markets also differ in channel and plan mix; Notebook 07 adjusts for these.")

# %% [markdown]
# ## Conclusion
# *(From the results above.)* **H1 is supported.** Market gives the largest overall separation (log-rank chi-square 203,078 on 2 df). Smallville keeps customers far longer: 85.5% one-year survival and a median of 1,150 days, against Metropolis (68.7%, 611 days) and Gotham (64.5%, 448 days). Gotham's hazard is above average in **every** tenure band and Smallville's below average in every band, so this is a persistent difference, not an anniversary effect.
#
# **Channels show two different churn mechanisms**, which is why their curves cross:
# * **Mail and Chain customers churn early** (Mail at 1.84x the average hazard in the first 90 days) but show little anniversary effect, consistent with no contract commitment.
# * **Dealer customers are contract-driven.** They are below average early on, then 1.43x at the anniversary and above average afterwards, so Dealer has the lowest three-year survival (25%) despite a good first year (70%).
# * **Store is best throughout** (81% at one year, 48% at three years).
#
# The channel effect **survives stratification by market** (stratified chi-square 53,300 vs 94,189 unstratified), and Store beats Chain inside every market. Channel is therefore not just a proxy for market mix (H2 is confirmed with a full model in Notebook 07). The weakest segment is **Gotham Chain** (44% one-year survival, median 291 days); the strongest is Smallville Store (88%).
#
# Price matters too: one-year survival falls from 81% for fees under $30 to 53% for $100+, and from 71% on the Bottom plan to 56% on Top.
#
# ## Recommendations
# * Concentrate retention budget on Gotham, starting with Gotham Chain and Gotham Mail; protect Smallville rather than invest to improve it.
# * Use **channel-specific** retention: an onboarding programme for the first 90 days of Mail and Chain customers; an anniversary renewal offer for Dealer customers.
# * Judge acquisition channels on one-year *and* three-year survival (RMST), not volume. Dealer volume looks good in year one but erodes after the anniversary.
# * Re-examine the value of high-fee plans; Notebook 07 separates the fee effect from market and channel.

# %%
report.save_results(5, {"S365_by_market": mk.S365.to_dict(), "S365_range": gap.to_dict(), "stratified_channel_chi2": strat["chi2"],
                        "unstratified_channel_chi2": unstrat["chi2"]})
