# %% [markdown]
# # 01 · Data preparation and reconciliation
#
# **Introduction.** Every analysis notebook starts from the same clean, reconciled data. This notebook ingests the offline extract in `data/raw`, applies the model's transformation rules, reconciles the result to the Power BI semantic model, and saves the analysis layers as Parquet with a data dictionary.
#
# **Hypotheses.** None. This is the foundation notebook; it must prove the data equals what the report uses.
#
# **Review.** The Subscribers table holds one row per subscriber (start, stop, stop type, tenure, fee, market, channel, rate plan). Stops are only recorded from 1 Jan 2004 (left truncation) and active subscribers are censored at 28 Dec 2006. Phase 1 defined the rules in SQL (`_staging/sql`); Phase 2 rebuilt them in Python (`_DaxValidation/pipeline.py`) and proved every measure matches at 1e-9. This notebook reuses that validated pipeline rather than re-implementing it.
#
# **Methodology.**
# 1. Check the raw files against the extraction manifest (row count, SHA-256).
# 2. Build the layers: data-quality exclusions, helper columns, observation windows with entry tenures, risk-set table, life table by group, visual feed.
# 3. Reconcile row counts and totals with the Power BI reference values from Phase 2.
# 4. Save Parquet layers and a data dictionary.

# %%
import sys, json, time
sys.path.insert(0, "src")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from survbi import data, plots, report
from survbi.config import PARQUET, OUTPUTS, VALIDATION, TRUNCATION, CENSOR
plots.style()
pd.set_option("display.width", 180)

# %% [markdown]
# ## Analysis
# ### 1 · Raw data integrity

# %%
raw_check = data.verify_raw()
raw_check

# %% [markdown]
# ### 2 · Build the clean layers

# %%
t0 = time.time()
L = data.build_all()
subs, dq = L.subscribers, L.dq
obs = data.observe(subs, TRUNCATION, CENSOR)
print(f"Built in {time.time() - t0:.0f}s: {len(subs):,} subscribers, {len(dq)} excluded, "
      f"{len(obs):,} observed in the 2004-2006 window")
dq["ExclusionReason"].value_counts()

# %% [markdown]
# ### 3 · Reconcile with the Power BI model

# %%
ref00 = pd.read_csv(VALIDATION / "reference" / "R00_table_totals.csv")
ref01 = pd.read_csv(VALIDATION / "reference" / "R01_overall.csv")
si, sc = L.survival_input, L.survival_curve
checks = [
    ("Subscribers rows", ref00.query("Table=='Subscribers'").Rows.iat[0], len(subs)),
    ("Stopped subscribers", ref01["Stopped Subscribers"].iat[0], int(subs.StopFlag.sum())),
    ("Active subscribers", ref01["Active Subscribers"].iat[0], int((subs.IsActive == 1).sum())),
    ("Excluded (DQ)", ref00.query("Table=='DQ Exclusions'").Rows.iat[0], len(dq)),
    ("Monthly fee run-rate", ref01["Monthly Fee Run-Rate"].iat[0], float(subs.loc[subs.IsActive == 1, "MonthlyFee"].sum())),
    ("Survival Input rows", ref00.query("Table=='Survival Input'").Rows.sum(), len(si)),
    ("Survival Curve rows", ref00.query("Table=='Survival Curve'").Rows.sum(), len(sc)),
    ("Visual feed rows", ref00.query("Table=='Survival Visual Feed'").Rows.sum(), len(L.visual_feed)),
    ("1-year survival", ref01["Survival at 1 Year"].iat[0],
     float(sc.query("WindowKey=='All' and GroupKey=='All|All' and Tenure<=365").Survival.iloc[-1])),
]
rec = pd.DataFrame(checks, columns=["check", "power_bi", "python"])
rec["match"] = np.isclose(rec.power_bi.astype(float), rec.python.astype(float), rtol=1e-9, atol=1e-9)
print("All reconciled:", rec.match.all())
rec

# %% [markdown]
# ### 4 · Profile of the clean data

# %%
prof = pd.DataFrame({
    "subscribers": [len(subs)], "active": [int(subs.IsActive.sum())], "stopped": [int(subs.StopFlag.sum())],
    "left_truncated": [int(subs.IsLeftTruncated.sum())], "start_min": [subs.StartDate.min().date()],
    "start_max": [subs.StartDate.max().date()], "stop_min": [subs.StopDate.min().date()], "stop_max": [subs.StopDate.max().date()],
    "fee_mean": [round(subs.MonthlyFee.mean(), 2)], "fee_median": [subs.MonthlyFee.median()]}).T.rename(columns={0: "value"})
prof

# %%
starts = subs.groupby(subs.StartDate.dt.year).size()
stops = subs.dropna(subset=["StopDate"]).groupby(subs.StopDate.dt.year).size()
yr = pd.DataFrame({"starts": starts, "stops": stops}).loc[1996:2006].fillna(0)
yr.index = yr.index.astype(int)
fig, ax = plt.subplots(figsize=(9, 3.6))
x = np.arange(len(yr))
ax.bar(x - 0.2, yr.starts, 0.38, color=plots.PALETTE[0], label="Starts")
ax.bar(x + 0.2, yr.stops, 0.38, color=plots.PALETTE[1], label="Stops (recorded from 2004)")
ax.set_xticks(x, yr.index); plots.thousands(ax); ax.legend(loc="upper left")
ax.set_title("Starts and recorded stops by year"); ax.set_ylabel("Subscribers")
ax.text(0, -0.2, "Pre-2004 starts include only customers still active on 1 Jan 2004 (earlier stops were not recorded).",
        transform=ax.transAxes, fontsize=8, color=plots.INK2)
for i, v in enumerate(yr.starts):
    if yr.index[i] >= 2004:
        ax.text(i - 0.2, v, f"{v / 1e6:.2f}M", ha="center", va="bottom", fontsize=8)
plots.save(fig, 1, "starts_stops_by_year"); plt.show()

# %%
mix = (subs.groupby(["Market", "Channel"]).size() / len(subs)).unstack()
fig, ax = plt.subplots(figsize=(7, 2.8))
im = ax.imshow(mix.values, cmap="Blues", vmin=0)
ax.set_xticks(range(mix.shape[1]), mix.columns); ax.set_yticks(range(mix.shape[0]), mix.index); ax.grid(False)
for i in range(mix.shape[0]):
    for j in range(mix.shape[1]):
        v = mix.values[i, j]
        ax.text(j, i, f"{v:.1%}", ha="center", va="center", fontsize=8.5, color="white" if v > 0.2 else plots.INK)
ax.set_title("Share of subscribers by market and channel")
plots.save(fig, 1, "market_channel_mix"); plt.show()

# %% [markdown]
# ### 5 · Save the analysis layers and data dictionary

# %%
keep = ["SubscriberId", "Market", "Channel", "RatePlan", "MonthlyFee", "FeeBandKey", "StartCohortKey", "StartYear",
        "StartDate", "StopDate", "StopType", "StopTypeName", "Tenure", "TenureMonth", "IsActive", "StopFlag",
        "EntryTenure", "IsLeftTruncated"]
subs[keep].to_parquet(PARQUET / "subscribers.parquet", index=False)
dq.to_parquet(PARQUET / "dq_exclusions.parquet", index=False)
si.to_parquet(PARQUET / "survival_input.parquet", index=False)
sc.to_parquet(PARQUET / "survival_curve.parquet", index=False)
L.visual_feed.to_parquet(PARQUET / "visual_feed.parquet", index=False)
obs_cols = ["SubscriberId", "Market", "Channel", "RatePlan", "MonthlyFee", "FeeBandKey", "StartCohortKey", "StartYear",
            "StartDate", "StopDate", "Tenure", "EntryT", "ExitT", "Event", "EventType"]
obs[obs_cols].to_parquet(PARQUET / "observations_2004_2006.parquet", index=False)

dictionary = [
    ("subscribers", "SubscriberId", "Unique subscriber key"), ("subscribers", "Market / Channel / RatePlan", "Segment attributes"),
    ("subscribers", "MonthlyFee", "Monthly fee ($)"), ("subscribers", "FeeBandKey", "1 <$30, 2 $30-39, 3 $40-49, 4 $50-69, 5 $70-99, 6 $100+"),
    ("subscribers", "StartCohortKey", "1999 before 2000, 2001 = 2000-01, 2003 = 2002-03, else start year"),
    ("subscribers", "StartDate / StopDate", "Activation and stop dates (StopDate blank when active)"),
    ("subscribers", "StopType / StopTypeName", "V voluntary, I involuntary, M migration; blank/Active when active"),
    ("subscribers", "Tenure", "Days from start to stop, or to the 2006-12-28 cut-off when active"),
    ("subscribers", "EntryTenure / IsLeftTruncated", "Tenure on 2004-01-01 for pre-2004 starts (observed only from then)"),
    ("observations_2004_2006", "EntryT / ExitT", "Tenure at which the subscriber enters / leaves observation in 2004-01-01..2006-12-28"),
    ("observations_2004_2006", "Event / EventType", "1 if stopped inside the window; stop type"),
    ("survival_input", "WindowKey x segments x Tenure", "Entries, stops by type, censored, fee sums: the exact risk-set counts"),
    ("survival_curve", "WindowKey x GroupKey x Tenure", "Life table by Compare By group: at risk, hazard, survival, Greenwood, CIF"),
    ("visual_feed", "GroupKey x EntryMonth x TenureMonth x StopFlag", "Weighted rows for the custom survival visual"),
    ("dq_exclusions", "ExclusionReason", "181 missing start date, 1 stop before start"),
]
dd = pd.DataFrame(dictionary, columns=["layer", "column", "definition"])
dd.to_csv(PARQUET / "data_dictionary.csv", index=False)
print(sorted(p.name for p in PARQUET.iterdir()))

# %% [markdown]
# ## Conclusion
# The offline extract matches its manifest, and the rebuilt layers reconcile exactly with the Power BI model: subscriber counts, stops, the active base, the monthly fee run-rate, every derived table and one-year survival. All later notebooks read these Parquet layers, so every figure in Phase 3 is consistent with the report.
#
# ## Recommendations
# * Treat `_PythonNotebook/parquet` as the analysis source of truth; rebuild it with this notebook whenever `data/raw` is re-extracted.
# * Keep the transformation rules in one place (the validated pipeline); never patch data inside individual notebooks.

# %%
report.save_results(1, {"subscribers": len(subs), "excluded": len(dq), "observed_2004_2006": len(obs),
                        "reconciled": bool(rec.match.all())})
