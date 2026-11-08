# %% [markdown]
# # 13 · Consolidated exports for Power BI
#
# **Introduction.** Phase 4 brings the Python analytics back into the Power BI model. This notebook assembles the outputs into a small set of documented, reconciled files and summarises every hypothesis verdict.
#
# **Hypotheses.** None. The notebook consolidates and checks; the verdict summary collects H1 to H10.
#
# **Review.** The implementation plan (Section 6.6) lists the outputs: subscriber-level analytics, hazard ratios, the stop forecast, parametric fits, hypothesis verdicts and retention-test designs.
#
# **Methodology.** Join the Notebook 12 risk scores with the Notebook 10 segment-curve estimates for the active base; check row counts and totals; write `outputs/` files with a data dictionary.

# %%
import sys, json
sys.path.insert(0, "src")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from survbi import data, plots, report
from survbi.config import OUTPUTS, PARQUET
plots.style(); pd.set_option("display.width", 200); pd.set_option("display.max_colwidth", 120)
subs = data.load("subscribers")

# %% [markdown]
# ## Analysis
# ### 1 · Subscriber analytics (active base)

# %%
risk = pd.read_parquet(PARQUET / "risk_scores_nb12.parquet")
km = pd.read_parquet(PARQUET / "base_value_nb10.parquet").rename(columns={"p_stop_365": "p_stop_365_segment_km", "exp_days_365": "exp_days_365_segment_km"})
sa = risk.merge(km[["SubscriberId", "p_stop_365_segment_km", "exp_days_365_segment_km"]], on="SubscriberId", how="left")
sa = sa.merge(subs[["SubscriberId", "StartDate", "StartYear"]], on="SubscriberId", how="left")
sa = sa.rename(columns={"SubscriberId": "CustomerKey"})
sa["conditional_survival_365"] = 1 - sa.p_stop_365
sa["value_tier"] = pd.qcut(sa.MonthlyFee.rank(method="first"), 3, labels=["Low fee", "Mid fee", "High fee"]).astype(str)
sa["priority"] = np.where(sa.risk_tier.isin(["Very high", "High"]) & (sa.value_tier != "Low fee"), "Protect now",
                  np.where(sa.risk_tier.isin(["Very high", "High"]), "Retain at low cost", np.where(sa.value_tier == "High fee", "Nurture", "Maintain")))
active = int((subs.IsActive == 1).sum())
checks = pd.DataFrame({"check": ["rows = active subscribers", "unique CustomerKey", "no missing risk score", "probabilities within 0-1",
                                 "expected days within 0-365"],
                       "ok": [len(sa) == active, sa.CustomerKey.is_unique, sa.p_stop_365.notna().all(), sa.p_stop_365.between(0, 1).all(),
                              sa.exp_days_365.between(0, 365.0001).all()]})
print(f"{len(sa):,} rows; all checks pass: {checks.ok.all()}")
checks

# %%
cols = ["CustomerKey", "Market", "Channel", "RatePlan", "FeeBand", "Cohort", "StartDate", "StartYear", "Tenure", "MonthlyFee",
        "p_stop_365", "conditional_survival_365", "exp_days_365", "exp_revenue_365", "revenue_at_risk_365", "risk_decile", "risk_tier",
        "value_tier", "priority", "p_stop_365_segment_km", "exp_days_365_segment_km"]
sa[cols].to_parquet(OUTPUTS / "subscriber_analytics.parquet", index=False)
pri = sa.groupby("priority").agg(subscribers=("CustomerKey", "size"), expected_stops=("p_stop_365", "sum"),
                                 revenue_at_risk=("revenue_at_risk_365", "sum")).sort_values("revenue_at_risk", ascending=False)
pri["share of revenue at risk"] = pri.revenue_at_risk / pri.revenue_at_risk.sum()
pri.round(2)

# %%
seg = sa.groupby(["Market", "Channel", "RatePlan"]).agg(active=("CustomerKey", "size"), run_rate=("MonthlyFee", "sum"),
      avg_p_stop=("p_stop_365", "mean"), expected_stops=("p_stop_365", "sum"), exp_revenue=("exp_revenue_365", "sum"),
      revenue_at_risk=("revenue_at_risk_365", "sum")).reset_index()
seg.to_csv(OUTPUTS / "segment_analytics.csv", index=False)
seg.sort_values("revenue_at_risk", ascending=False).head(8).round(3)

# %% [markdown]
# ### 2 · Output inventory and data dictionary

# %%
files = ["subscriber_analytics.parquet", "segment_analytics.csv", "hazard_ratios.csv", "risk_model_coefficients.csv", "forecast_stops.csv",
         "parametric_fits.csv", "hypothesis_verdicts.csv", "retention_test_designs.csv"]
inv = []
for f in files:
    p = OUTPUTS / f
    n = len(pd.read_parquet(p)) if f.endswith(".parquet") else len(pd.read_csv(p))
    inv.append({"file": f, "rows": n, "size_kb": round(p.stat().st_size / 1024), "exists": p.exists()})
inv = pd.DataFrame(inv)
inv

# %%
dictionary = [
    ("subscriber_analytics.parquet", "CustomerKey", "SubscriberId; joins 1:1 to Subscribers[SubscriberId]"),
    ("subscriber_analytics.parquet", "p_stop_365", "Probability of stopping in the next 365 days given tenure and covariates (Notebook 12 model)"),
    ("subscriber_analytics.parquet", "conditional_survival_365", "1 - p_stop_365"),
    ("subscriber_analytics.parquet", "exp_days_365 / exp_revenue_365", "Expected days active and fee revenue in the next 365 days"),
    ("subscriber_analytics.parquet", "revenue_at_risk_365", "12-month fee revenue at current fee minus expected revenue"),
    ("subscriber_analytics.parquet", "risk_decile / risk_tier", "1-10 by p_stop_365; Very high (top 10%), High (next 20%), Medium (30%), Low (40%)"),
    ("subscriber_analytics.parquet", "value_tier / priority", "Fee tercile; Protect now / Retain at low cost / Nurture / Maintain"),
    ("subscriber_analytics.parquet", "p_stop_365_segment_km", "Benchmark: market-channel Kaplan-Meier estimate (Notebook 10)"),
    ("segment_analytics.csv", "Market x Channel x RatePlan", "Active base, run-rate, expected stops, expected revenue, revenue at risk"),
    ("hazard_ratios.csv", "factor, level, HR, HR_lo, HR_hi", "Adjusted hazard ratios, full-population piecewise-exponential model (Notebook 07)"),
    ("risk_model_coefficients.csv", "term, HR", "Coefficients of the scoring model incl. channel x period terms (Notebook 12)"),
    ("forecast_stops.csv", "scenario, component, market, channel, month", "2007 stops, revenue and end-of-period active, by scenario (Notebook 11)"),
    ("parametric_fits.csv", "distribution, model_scope", "AIC and fitted survival for whole-curve and tail models (Notebook 08)"),
    ("hypothesis_verdicts.csv", "hypothesis_id, verdict", "H1-H10 with evidence and caveats"),
    ("retention_test_designs.csv", "design, population, target hazard ratio", "Sample sizes, group-sequential boundaries, non-inferiority and cluster checks"),
]
pd.DataFrame(dictionary, columns=["file", "field", "definition"]).to_csv(OUTPUTS / "outputs_dictionary.csv", index=False)

# %% [markdown]
# ### 3 · Model tables for Power BI (decision D12)
# The survival tables in the Power BI model are loaded from these validated Python outputs instead of SQL. Missing values are written as true nulls (not NaN) so DAX sums behave exactly as before. A stratified 2% subscriber sample is added for the custom survival visual, which takes one row per customer and has no weight input.

# %%
MODEL = OUTPUTS / "model"; MODEL.mkdir(exist_ok=True)
def nullable(df):
    df = df.copy()
    for c in df.columns:
        if pd.api.types.is_float_dtype(df[c]):
            df[c] = df[c].astype("Float64")
        elif pd.api.types.is_integer_dtype(df[c]):
            df[c] = df[c].astype("Int64")
    return df
si = data.load("survival_input"); sc = data.load("survival_curve"); vf = data.load("visual_feed")
sc["NextTenure"] = sc["NextTenure"].astype("Float64").round().astype("Int64")
vf = vf.sort_values(["GroupDim", "GroupMember", "EntryMonth", "TenureMonth", "StopFlag"]).reset_index(drop=True)
vf.insert(0, "FeedRowId", np.arange(1, len(vf) + 1))
vf["StopStatus"] = np.where(vf.StopFlag == 1, "Stopped", "Active")
obs = data.load("observations_2004_2006")
smp = obs.groupby(["Market", "Channel", "RatePlan"]).sample(frac=0.02, random_state=20261108)
sample = pd.DataFrame({"SampleId": np.arange(1, len(smp) + 1), "SubscriberId": smp.SubscriberId.to_numpy(), "Market": smp.Market.to_numpy(),
                       "Channel": smp.Channel.to_numpy(), "RatePlan": smp.RatePlan.to_numpy(), "FeeBandKey": smp.FeeBandKey.to_numpy(),
                       "StartCohortKey": smp.StartCohortKey.to_numpy(), "EntryMonth": data.month_floor(smp.EntryT.to_numpy()),
                       "TenureMonth": data.month_floor(smp.ExitT.to_numpy()), "EntryDays": smp.EntryT.to_numpy(), "TenureDays": smp.ExitT.to_numpy(),
                       "StopFlag": smp.Event.to_numpy(), "StopStatus": np.where(smp.Event == 1, "Stopped", "Active"),
                       "StopType": smp.EventType.astype("string").fillna("").to_numpy()})
for name, df in (("survival_input", si), ("survival_curve", sc), ("survival_visual_feed", vf), ("survival_visual_sample", sample)):
    nullable(df).to_parquet(MODEL / f"{name}.parquet", index=False)
ref00 = pd.read_csv(data.VALIDATION / "reference" / "R00_table_totals.csv")
model_check = pd.DataFrame({
    "table": ["Survival Input", "Survival Curve", "Survival Visual Feed"],
    "rows_python": [len(si), len(sc), len(vf)],
    "rows_power_bi_sql": [ref00.query("Table=='Survival Input'").Rows.sum(), ref00.query("Table=='Survival Curve'").Rows.sum(),
                          ref00.query("Table=='Survival Visual Feed'").Rows.sum()]})
model_check["match"] = model_check.rows_python == model_check.rows_power_bi_sql
td = pd.read_csv(OUTPUTS / "retention_test_designs.csv")
sizes = td.loc[td.population.notna(), ["population", "control stop probability", "target hazard ratio", "stops needed",
                                        "subscribers needed (both arms)", "stops avoided per 1,000 treated"]]
sizes.columns = ["Population", "ControlStopProbability", "TargetHazardRatio", "StopsNeeded", "SubscribersNeeded", "StopsAvoidedPer1000"]
sizes.to_csv(MODEL / "test_sizes.csv", index=False)
seq = td.loc[td.look.notna(), ["look", "information fraction", "cumulative alpha spent", "value", "nominal p at look"]]
seq.columns = ["Look", "InformationFraction", "CumulativeAlphaSpent", "ZBoundary", "NominalP"]
seq.to_csv(MODEL / "sequential_boundaries.csv", index=False)
print(f"Visual sample: {len(sample):,} subscribers ({len(sample) / len(obs):.1%}); test sizes {len(sizes)} rows; boundaries {len(seq)} rows")
model_check

# %%
from survbi import lifetable as lt
full = lt.life_table(obs.EntryT, obs.ExitT, obs.Event)
samp = lt.life_table(smp.EntryT, smp.ExitT, smp.Event)
fid = pd.DataFrame({"tenure": [90, 365, 730, 1095], "exact": [lt.value_at(full, t) for t in (90, 365, 730, 1095)],
                    "2% sample": [lt.value_at(samp, t) for t in (90, 365, 730, 1095)]})
fid["difference (pts)"] = (fid["2% sample"] - fid.exact) * 100
print("Sample fidelity for the custom visual (overall survival):")
fid.round(4)

# %% [markdown]
# ### 4 · Hypothesis verdicts (H1 to H10)

# %%
hv = pd.read_csv(OUTPUTS / "hypothesis_verdicts.csv")
hv[["hypothesis_id", "notebook", "hypothesis", "verdict"]]

# %%
order = {"Supported": 0, "Partly Supported": 1, "Rejected": 2}
colors = {"Supported": plots.PALETTE[2], "Partly Supported": plots.PALETTE[3], "Rejected": plots.RISK}
fig, ax = plt.subplots(figsize=(9, 3.8))
for i, r in hv.iloc[::-1].reset_index(drop=True).iterrows():
    txt = r.hypothesis if len(r.hypothesis) <= 80 else r.hypothesis[:80].rsplit(" ", 1)[0] + "..."
    ax.barh(i, 1, color=colors[r.verdict]); ax.text(0.02, i, f"{r.hypothesis_id}  {txt}", va="center", fontsize=8, color=plots.INK)
    ax.text(1.02, i, r.verdict, va="center", fontsize=8)
ax.set_xlim(0, 1.35); ax.set_yticks([]); ax.set_xticks([]); ax.grid(False); ax.spines[["left", "bottom"]].set_visible(False)
ax.set_title("Hypothesis verdicts")
plots.save(fig, 13, "hypothesis_verdicts"); plt.show()

# %%
key = {f"nb{n:02d}": report.load_results(n) for n in range(1, 13) if (OUTPUTS / f"nb{n:02d}_results.json").exists()}
(OUTPUTS / "key_results.json").write_text(json.dumps(key, indent=2, default=str))
report.save_results(13, {"subscriber_analytics_rows": len(sa), "files": files, "verdicts": hv.verdict.value_counts().to_dict()})
print("Key results collected from notebooks:", list(key))

# %% [markdown]
# ## Conclusion
# *(From the results above.)* All outputs for Phase 4 are in `outputs/` with a data dictionary. `subscriber_analytics.parquet` holds one row per active subscriber (2.39M), keyed on `CustomerKey` = SubscriberId for a one-to-one relationship with Subscribers. It carries the 12-month stop probability, expected days and revenue, revenue at risk, risk decile and tier, value tier and an action priority. Every check passes (row count, unique key, valid probabilities and day counts).
#
# Of the ten hypotheses, seven are supported and three partly supported (H4, H6, H8); none is rejected. Together they describe a business whose losses are concentrated at **predictable moments** (month 1, months 3 to 6 for non-payment, and above all the contract anniversary), in **identifiable segments** (Gotham, Dealer after the anniversary, Mail and Chain early on, high and very low fees), and **worsening** in 2006 (weaker new cohort, higher anniversary risk).
#
# ## Recommendations
# * Phase 4: load `subscriber_analytics.parquet` as *Subscriber Analytics* (1:1 on SubscriberId) and the CSV outputs as supporting tables; add display folder *10 Subscriber Analytics*.
# * Reconcile Power BI totals against `segment_analytics.csv` after loading.
