# %% [markdown]
# # 06 · Stop reasons and competing risks
#
# **Introduction.** A customer can leave voluntarily (V), be stopped involuntarily for non-payment (I), or migrate to another product (M). The three reasons need different owners and different actions, so management needs to see when each one happens.
#
# **Hypothesis H7.** Involuntary stops happen earlier in tenure than voluntary stops.
#
# **Review.** Reference set 1 ("Factors", patterns 11 to 13) counts stops by reason at each tenure, follows the cohort that starts on the left-truncation date through to its fate, and turns competing-risk hazards into a "what happens next" view for all starts. Reference set 2 (cumulative incidence study) shows why 1 - Kaplan-Meier per cause overstates each cause, and estimates the cumulative incidence function (CIF) instead.
#
# **Methodology.** Cause-specific daily hazards h_k(t) = stops of reason k / at risk; CIF_k(t) = sum over u <= t of S(u-1) x h_k(u) (Aalen-Johansen), so S(t) + CIF_V + CIF_I + CIF_M = 1. Timing comparison: the tenure by which each reason reaches half of its three-year cumulative incidence.

# %%
import sys
sys.path.insert(0, "src")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from survbi import data, plots, report, lifetable as lt
plots.style(); pd.set_option("display.width", 180)
obs = data.load("observations_2004_2006")
tab = lt.life_table(obs.EntryT, obs.ExitT, obs.Event, obs.EventType)
REASONS = {"V": "Voluntary", "I": "Involuntary", "M": "Migration"}

# %% [markdown]
# ## Analysis
# ### 1 · What happens to a new subscriber: survival plus cumulative incidence by reason

# %%
v = tab.loc[tab.tenure <= 1095]
fig, ax = plt.subplots(figsize=(10, 4))
ax.stackplot(v.tenure, v.CIF_I, v.CIF_V, v.CIF_M, v.S, colors=[plots.PALETTE[1], plots.PALETTE[0], plots.PALETTE[3], "#e9e8e4"],
             labels=["Stopped: involuntary", "Stopped: voluntary", "Stopped: migration", "Still active"])
plots.pct(ax); ax.set_ylim(0, 1); ax.set_xlim(0, 1095); ax.set_xlabel("Tenure (days)")
ax.set_title("Fate of a new subscriber over three years"); ax.legend(loc="upper left", bbox_to_anchor=(1.0, 1.0))
plots.save(fig, 6, "fate_stacked"); plt.show()
fate = pd.DataFrame({d: {"Still active": lt.value_at(tab, d), **{REASONS[k]: lt.value_at(tab, d, f"CIF_{k}") for k in "VIM"}}
                     for d in (90, 365, 730, 1095)})
fate

# %% [markdown]
# ### 2 · Cause-specific hazards by tenure band

# %%
bands = [(0, 30), (31, 90), (91, 180), (181, 359), (360, 390), (391, 729), (730, 1095)]
rows = []
for a, b in bands:
    s = tab.loc[tab.tenure.between(a, b)]
    n = s.at_risk.sum()
    rows.append({"band": f"{a}-{b}", **{f"{REASONS[k]} per 1,000 days": 1000 * s[f"stops_{k}"].sum() / n for k in "VIM"},
                 "involuntary share of stops": s.stops_I.sum() / s.stops.sum()})
cs = pd.DataFrame(rows)
cs.round(4)

# %%
fig, ax = plt.subplots(figsize=(9, 3.6))
xb = np.arange(len(cs))
ax.plot(xb, cs["Voluntary per 1,000 days"], marker="o", color=plots.PALETTE[0])
ax.plot(xb, cs["Involuntary per 1,000 days"], marker="o", color=plots.PALETTE[1])
ax.set_xticks(xb, cs.band); ax.set_xlabel("Tenure band (days)"); ax.set_ylabel("Stops per 1,000 subscriber-days")
ax.set_title("Involuntary risk peaks in months 3 to 6; voluntary in month 1 and at the anniversary")
plots.label_lines(ax, [xb[-1]] * 2, [cs["Voluntary per 1,000 days"].iat[-1], cs["Involuntary per 1,000 days"].iat[-1]],
                  ["Voluntary", "Involuntary"], plots.PALETTE[:2])
plots.save(fig, 6, "cause_specific_by_band"); plt.show()

# %% [markdown]
# ### 3 · Timing: when does each reason do its damage?

# %%
cif3 = {k: lt.value_at(tab, 1095, f"CIF_{k}") for k in "VIM"}
t50 = {k: int(tab.loc[tab[f"CIF_{k}"] >= cif3[k] / 2, "tenure"].iloc[0]) for k in "VIM"}
attr = pd.DataFrame({REASONS[k]: {"3-year CIF": cif3[k], "days to half of 3-year CIF": t50[k],
                                  "share by day 90": lt.value_at(tab, 90, f"CIF_{k}") / cif3[k],
                                  "share in days 91-365": (lt.value_at(tab, 365, f"CIF_{k}") - lt.value_at(tab, 90, f"CIF_{k}")) / cif3[k],
                                  "share in days 366-1095": (cif3[k] - lt.value_at(tab, 365, f"CIF_{k}")) / cif3[k]} for k in "VIM"})
attr

# %% [markdown]
# ### 4 · Stop reasons by market

# %%
mk = lt.life_tables(obs, "Market")
mrows = [{"market": m, **{f"CIF_{REASONS[k]} 1y": lt.value_at(t, 365, f"CIF_{k}") for k in "VI"},
          **{f"CIF_{REASONS[k]} 3y": lt.value_at(t, 1095, f"CIF_{k}") for k in "VI"}} for m, t in mk.items()]
mreason = pd.DataFrame(mrows)
mreason.round(3)

# %%
fig, axes = plt.subplots(1, 2, figsize=(11, 3.6), sharey=True)
for ax, k in zip(axes, "VI"):
    ends = []
    for i, (m, t) in enumerate(mk.items()):
        s = t.loc[t.tenure <= 1095]
        ax.plot(s.tenure, s[f"CIF_{k}"], color=plots.PALETTE[i]); ends.append(s[f"CIF_{k}"].iat[-1])
    plots.label_lines(ax, [1095] * 3, ends, list(mk), plots.PALETTE[:3], fmt=lambda v: f"{v:.0%}")
    ax.set_title(f"{REASONS[k]} stops: cumulative incidence"); plots.pct(ax); ax.set_xlabel("Tenure (days)"); ax.set_xlim(0, 1095)
plt.tight_layout(); plots.save(fig, 6, "cif_by_market"); plt.show()

# %% [markdown]
# ### 5 · The cohort that started in January 2004
# Fully observed from day 0 (no truncation): its actual fate over three years.

# %%
c = obs.loc[obs.StartDate.dt.to_period("M") == "2004-01"]
ct = lt.life_table(c.EntryT, c.ExitT, c.Event, c.EventType, maxt=1080)
cohort = pd.DataFrame({d: {"Still active": lt.value_at(ct, d), **{REASONS[k]: lt.value_at(ct, d, f"CIF_{k}") for k in "VIM"}}
                       for d in (90, 365, 730, 1080)})
print(f"January 2004 starters: {len(c):,}")
cohort

# %% [markdown]
# ### Hypothesis verdict

# %%
peak = cs.loc[cs["Involuntary per 1,000 days"].idxmax()]
verdict = "Supported" if t50["I"] < t50["V"] else "Rejected"
evidence = (f"Involuntary stops reach half of their three-year incidence by day {t50['I']} vs day {t50['V']} for voluntary; "
            f"{attr.at['share in days 91-365', 'Involuntary']:.0%} of involuntary vs {attr.at['share in days 91-365', 'Voluntary']:.0%} of voluntary "
            f"incidence falls in days 91-365; the involuntary rate peaks in days {peak.band} ({peak['Involuntary per 1,000 days']:.2f} per 1,000 days, "
            f"{peak['involuntary share of stops']:.0%} of stops). The first 30 days are dominated by voluntary stops.")
report.record_verdict(6, "H7", "Involuntary stops happen earlier in tenure than voluntary stops.", verdict, evidence,
                      "Stop type is recorded at the stop; no detail on collection activity or migration target.")

# %% [markdown]
# ## Conclusion
# *(From the results above.)* Over three years, about **seven in ten** new subscribers leave. Voluntary and involuntary stops each account for roughly half of first-year losses; migration is negligible (well under 1%).
#
# **H7 is supported, with a refinement.** Involuntary stops reach half of their three-year total by **day 242**, against **day 421** for voluntary stops, and 56% of involuntary incidence falls in days 91 to 365 (vs 16% of voluntary). They do *not* concentrate in the very first weeks, though. The involuntary rate peaks in **days 91 to 180** (0.85 per 1,000 subscriber-days; 80% of all stops in that band), consistent with the arrears cycle after the first few bills. The first 30 days belong to **voluntary** stops (buyer's remorse, 1.9 per 1,000 days), and voluntary stops then explode at the anniversary (3.7 per 1,000 days in days 360 to 390) and dominate for the rest of tenure. Over three years voluntary stops end 47% of relationships and involuntary 23%; migration is negligible (0.4%).
#
# Gotham is worse than the other markets on **both** reasons. Smallville's advantage is largest on involuntary stops: about 11% after three years against about 25% elsewhere. The January 2004 cohort, observed in full from day 0, shows the same pattern.
#
# ## Recommendations
# * Assign ownership by reason: **credit and collections** for involuntary stops in months 3 to 6 (payment method at sign-up, arrears outreach before the first missed-payment cut-off); **marketing and retention** for voluntary stops in month 1 (onboarding) and at the anniversary (renewal).
# * Track the cause-specific measures (Cumulative Incidence Voluntary / Involuntary) on the Stop Reasons page instead of a single churn rate.
# * In value calculations treat involuntary stops as also carrying bad-debt cost; they are not just lost revenue.

# %%
report.save_results(6, {"cif3": cif3, "t50": t50, "fate_365": fate[365].to_dict(), "jan2004_cohort": len(c)})
