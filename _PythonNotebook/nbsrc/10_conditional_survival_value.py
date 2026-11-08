# %% [markdown]
# # 10 · Conditional survival and customer value
#
# **Introduction.** Survival becomes a business number when it is multiplied by revenue. This notebook converts the curves into expected days active, revenue per new customer, year-two revenue, and the expected revenue of today's active base, and shows where value is concentrated.
#
# **Hypotheses.**
# * **H9.** After the first year, segments become more alike (conditional survival converges).
# * **H10.** A small share of segments generates most expected year-two revenue.
#
# **Review.** Reference set 1 ("How long", patterns 9 and 14 to 18) compares conditional with unconditional survival after the contract window (day 390), estimates first-year and year-two revenue by market and channel, and sums 365 days of conditional survival for every current tenure to value the existing base, with Pareto and frontier views.
#
# **Methodology.**
# * **Conditional survival:** S(d + 365) / S(d), the chance a customer who has reached tenure *d* stays another year; dispersion across the 12 market-channel segments at d = 0, 90, 365, 400 and 730.
# * **Value per new customer:** monthly fee x expected days active (restricted mean survival) / 30.4; year two = days 366 to 730; three-year value discounted at 10% a year.
# * **Existing base:** for each active subscriber, expected days active in the next 365 days given their own tenure and segment (Kaplan-Meier, extended beyond the reliable range with the Notebook 08 tail hazard), times their fee.
# * **Segments for concentration:** market x channel x rate plan (36 segments), weighted by 2006 start volumes.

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
DISC = 0.10

# %% [markdown]
# ## Analysis
# ### 1 · Do segments converge after the first year?

# %%
seg_tabs = lt.life_tables(obs, ["Market", "Channel"], event_type=False)
seg_S = {k: lt.survival_array(t, TAIL_H) for k, t in seg_tabs.items()}
ds = [0, 90, 365, 400, 730]
cond = pd.DataFrame({f"{m} | {c}": {f"d={d}": S[d + 365] / S[d] for d in ds} for (m, c), S in seg_S.items()}).T
disp = pd.DataFrame({"min": cond.min(), "max": cond.max(), "range (pts)": (cond.max() - cond.min()) * 100, "std (pts)": cond.std() * 100})
disp.round(2)

# %%
fig, ax = plt.subplots(figsize=(9, 3.8))
for (lab, row) in cond.iterrows():
    mk = lab.split(" | ")[0]
    ax.plot(range(len(ds)), row.values, color=plots.PALETTE[["Gotham", "Metropolis", "Smallville"].index(mk)], lw=1.2, alpha=0.85)
ax.set_xticks(range(len(ds)), [f"tenure {d}" for d in ds]); plots.pct(ax); ax.set_ylabel("P(stay another 365 days)")
ax.set_title("Chance of staying another year, by tenure reached (12 market-channel segments; colour = market)")
for i, mk in enumerate(["Gotham", "Metropolis", "Smallville"]):
    ax.plot([], [], color=plots.PALETTE[i], label=mk)
ax.legend(loc="lower right")
plots.save(fig, 10, "conditional_survival_convergence"); plt.show()

# %% [markdown]
# ### 2 · After the contract window (day 390)

# %%
mk_tabs = lt.life_tables(obs, "Market", event_type=False)
rows = []
for m, t in list(mk_tabs.items()) + [("All", lt.life_table(obs.EntryT, obs.ExitT, obs.Event))]:
    S = lt.survival_array(t, TAIL_H)
    h_post = 1 - (S[390 + 365] / S[390]) ** (1 / 365)
    rows.append({"market": m, "S(390+90 | 390)": S[480] / S[390], "S(390+365 | 390)": S[755] / S[390], "S(390+730 | 390)": S[1120] / S[390],
                 "expected days in next 365 after day 390": lt.expected_days(S, np.array([390]))[0],
                 "post-390 half-life (days)": np.log(0.5) / np.log(1 - h_post)})
post390 = pd.DataFrame(rows)
post390.round(3)

# %% [markdown]
# ### 3 · Value of a new customer by market and channel

# %%
def value_row(S, fee):
    disc = (1 + DISC) ** (-np.arange(1095) / 365)
    r365, r730, r1095 = S[:365].sum(), S[:730].sum(), S[:1095].sum()
    return {"avg fee": fee, "S365": S[365], "expected days yr1": r365, "expected days yr2": r730 - r365,
            "revenue yr1 per start": fee * r365 / 30.4, "revenue yr2 per start": fee * (r730 - r365) / 30.4,
            "yr2 revenue per yr1 survivor": fee * (r730 - r365) / 30.4 / S[365],
            "3-yr discounted value per start": fee * (S[:1095] * disc).sum() / 30.4}
fee_mc = obs.groupby(["Market", "Channel"]).MonthlyFee.mean()
val = pd.DataFrame({f"{m} | {c}": value_row(S, fee_mc[(m, c)]) for (m, c), S in seg_S.items()}).T.sort_values("3-yr discounted value per start", ascending=False)
val.round(1)

# %%
fig, ax = plt.subplots(figsize=(8, 4.2))
v = val.sort_values("3-yr discounted value per start")
ax.barh(v.index, v["3-yr discounted value per start"], color=[plots.PALETTE[["Gotham", "Metropolis", "Smallville"].index(i.split(" | ")[0])] for i in v.index])
for i, x in enumerate(v["3-yr discounted value per start"]):
    ax.text(x + 8, i, f"${x:,.0f}", va="center", fontsize=8)
ax.set_xlabel("Three-year discounted revenue per new customer ($)"); ax.set_title("Value of a new customer (colour = market)")
ax.set_xlim(0, v["3-yr discounted value per start"].max() * 1.15)
plots.save(fig, 10, "value_per_start"); plt.show()

# %% [markdown]
# ### 4 · Where year-two revenue comes from (36 segments, 2006 start mix)

# %%
seg36 = lt.life_tables(obs, ["Market", "Channel", "RatePlan"], event_type=False)
starts06 = subs.loc[subs.StartYear == 2006].groupby(["Market", "Channel", "RatePlan"]).size()
fee36 = obs.groupby(["Market", "Channel", "RatePlan"]).MonthlyFee.mean()
rows = []
for k, t in seg36.items():
    S = lt.survival_array(t, TAIL_H)
    y2 = fee36[k] * (S[:730].sum() - S[:365].sum()) / 30.4
    rows.append({"segment": " | ".join(k), "starts 2006": int(starts06.get(k, 0)), "yr2 revenue per start": y2,
                 "expected yr2 revenue": y2 * starts06.get(k, 0)})
y2 = pd.DataFrame(rows).sort_values("expected yr2 revenue", ascending=False).reset_index(drop=True)
y2["cumulative share"] = y2["expected yr2 revenue"].cumsum() / y2["expected yr2 revenue"].sum()
y2["segment share"] = (y2.index + 1) / len(y2)
top20 = y2.loc[y2["segment share"] <= 0.2, "expected yr2 revenue"].sum() / y2["expected yr2 revenue"].sum()
n80 = int((y2["cumulative share"] < 0.8).sum() + 1)
print(f"Top 20% of segments ({int(0.2 * len(y2))} of {len(y2)}) generate {top20:.0%} of expected year-two revenue; "
      f"{n80} segments generate 80%.")
y2.head(10).round(2)

# %%
fig, ax = plt.subplots(figsize=(8, 3.6))
ax.plot(np.r_[0, y2["segment share"]], np.r_[0, y2["cumulative share"]], color=plots.PALETTE[0], marker="o", ms=3)
ax.plot([0, 1], [0, 1], color=plots.NEUTRAL, ls=":", lw=1)
ax.axvline(0.2, color=plots.NEUTRAL, lw=0.8); ax.annotate(f"top 20% of segments = {top20:.0%}", (0.2, top20), xytext=(8, -12), textcoords="offset points", fontsize=8)
plots.pct(ax); plots.pct(ax, "x"); ax.set_xlabel("Share of segments (ranked)"); ax.set_ylabel("Share of year-two revenue")
ax.set_title("Concentration of expected year-two revenue (2006 starters)")
plots.save(fig, 10, "yr2_revenue_pareto"); plt.show()

# %% [markdown]
# ### 5 · Expected revenue of the active base (next 365 days)

# %%
act = subs.loc[subs.IsActive == 1, ["SubscriberId", "Market", "Channel", "RatePlan", "MonthlyFee", "Tenure"]].copy()
act["exp_days_365"] = np.nan
for (m, c), S in seg_S.items():
    sel = (act.Market == m) & (act.Channel == c)
    act.loc[sel, "exp_days_365"] = lt.expected_days(S, act.loc[sel, "Tenure"].to_numpy())
    act.loc[sel, "p_stop_365"] = lt.stop_probability(S, act.loc[sel, "Tenure"].to_numpy())
act["exp_revenue_365"] = act.MonthlyFee * act.exp_days_365 / 30.4
act["revenue_at_risk_365"] = act.MonthlyFee * 365 / 30.4 - act.exp_revenue_365
base = act.groupby(["Market", "Channel"]).agg(active=("SubscriberId", "size"), run_rate=("MonthlyFee", "sum"), exp_revenue=("exp_revenue_365", "sum"),
                                              at_risk=("revenue_at_risk_365", "sum"), p_stop=("p_stop_365", "mean")).sort_values("exp_revenue", ascending=False)
base["share of revenue at risk"] = base.at_risk / base.at_risk.sum()
tot = act[["exp_revenue_365", "revenue_at_risk_365"]].sum()
print(f"Active base {len(act):,}; run-rate x 12 = ${act.MonthlyFee.sum() * 365 / 30.4 / 1e6:,.0f}M; expected revenue next 365 days "
      f"${tot.exp_revenue_365 / 1e6:,.0f}M; revenue at risk ${tot.revenue_at_risk_365 / 1e6:,.0f}M; expected stops {act.p_stop_365.sum():,.0f}")
base.round(3)

# %%
fig, ax = plt.subplots(figsize=(8, 4.2))
b = base.reset_index()
for i, mk in enumerate(["Gotham", "Metropolis", "Smallville"]):
    s = b.loc[b.Market == mk]
    ax.scatter(1 - s.p_stop, s.run_rate / s.active, s=s.active / 4000, color=plots.PALETTE[i], alpha=0.7, label=mk)
    for r in s.itertuples():
        dy = {"Dealer": 0, "Store": 0, "Chain": -7, "Mail": 7}[r.Channel]
        ax.annotate(r.Channel, (1 - r.p_stop, r.run_rate / r.active), xytext=(7, dy), textcoords="offset points", fontsize=7.5, va="center")
plots.pct(ax, "x"); ax.set_xlabel("P(still active in 365 days), active base"); ax.set_ylabel("Average monthly fee ($)")
ax.set_title("Monetisation frontier of the active base (bubble = active subscribers)")
for i, mk in enumerate(["Gotham", "Metropolis", "Smallville"]):
    ax.scatter([], [], s=40, color=plots.PALETTE[i], label=mk)
h, l = ax.get_legend_handles_labels(); ax.legend(h[3:], l[3:], loc="upper left")
plots.save(fig, 10, "monetisation_frontier"); plt.show()

# %% [markdown]
# ### Hypothesis verdicts

# %%
r0, r400 = disp.at["d=0", "range (pts)"], disp.at["d=400", "range (pts)"]
s0, s400 = disp.at["d=0", "std (pts)"], disp.at["d=400", "std (pts)"]
h9 = "Supported" if (r400 < r0 and s400 < s0) else ("Partly Supported" if (r400 < r0 or s400 < s0) else "Rejected")
report.record_verdict(10, "H9", "After the first year, segments become more alike (conditional survival converges).", h9,
                      f"Across 12 market-channel segments the chance of staying another year ranges {r0:.1f} pts for new customers vs {r400:.1f} pts "
                      f"for customers at day 400 (std {s0:.1f} vs {s400:.1f} pts); at day 730 the range is {disp.at['d=730', 'range (pts)']:.1f} pts.",
                      "Conditional survival beyond the reliable range uses the Notebook 08 tail hazard.")
h10 = "Supported" if top20 >= 0.5 else ("Partly Supported" if top20 >= 0.35 else "Rejected")
report.record_verdict(10, "H10", "A small share of segments generates most expected year-two revenue.", h10,
                      f"The top 20% of 36 market-channel-plan segments generate {top20:.0%} of expected year-two revenue from 2006 starters; {n80} segments generate 80%.",
                      "Year-two revenue assumes 2006 starters follow 2004-2006 survival and keep their current fee.")

# %% [markdown]
# ## Conclusion
# *(From the results above.)*
#
# **H9 is supported.** Customers who get through the first year look much more alike. For a new customer, the chance of staying a year ranges from 44% (Gotham Chain) to 88% (Smallville Store), a 44-point spread. For customers who have reached day 400 the spread narrows to 27 points, and at day 730 to 20 points (standard deviation 13.5 → 9.3 → 7.0 points). Segment matters most for acquisition and the first year. After the anniversary, tenure itself is the main signal. Still, after day 390 Gotham customers have a half-life of about 470 days against 1,000 in Smallville.
#
# **Value per new customer** ranges from about **$970** (three-year discounted revenue, Smallville Store) to about **$490** (Gotham Chain), roughly twofold at similar fees (about $37 to $42). Retention, not price, drives the difference.
#
# **H10 is supported.** Weighting by the 2006 start mix, **7 of 36 market-channel-plan segments (20%) generate 62% of expected year-two revenue**, and 13 generate 80%. One segment, Gotham Dealer Bottom, alone accounts for about 20% because of its volume, despite below-average survival.
#
# **Existing base.** The 2.39M active subscribers carry an annual fee run-rate of about $1,125M. Allowing for expected stops, they are expected to generate about **$960M** in the next 365 days. About **$164M is at risk** across about 653,000 expected stops. **Gotham Dealer alone holds 42% of the revenue at risk** (36.6% of its customers are expected to stop within a year). This estimate assumes 2004 to 2006 survival continues; Notebook 09 showed that would understate 2006 stops by about 10%.
#
# ## Recommendations
# * Make **Gotham Dealer** the first retention priority: it combines the largest base, high risk and the largest revenue at risk.
# * Set acquisition cost ceilings by segment from the three-year value per new customer: up to about twice as much can be paid for a Smallville or Store customer as for a Gotham Chain customer.
# * Concentrate year-two revenue protection on the 13 segments that produce 80% of it.
# * After day 400, use tenure-based (not segment-based) retention rules.

# %%
act[["SubscriberId", "exp_days_365", "p_stop_365", "exp_revenue_365", "revenue_at_risk_365"]].to_parquet(data.PARQUET / "base_value_nb10.parquet", index=False)
report.save_results(10, {"cond_range_d0": r0, "cond_range_d400": r400, "top20_share_yr2": top20, "n80": n80,
                         "base_exp_revenue": float(tot.exp_revenue_365), "base_revenue_at_risk": float(tot.revenue_at_risk_365),
                         "base_expected_stops": float(act.p_stop_365.sum())})
