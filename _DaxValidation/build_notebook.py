"""Generate 00_dax_validation.ipynb (run, then execute with nbconvert)."""
from pathlib import Path

import nbformat as nbf

HERE = Path(__file__).resolve().parent
nb = nbf.v4.new_notebook()
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
C = []

C.append(md("""# 00 · DAX Validation — Subscriber Survival Intelligence

**Goal.** Prove, programmatically, that every DAX measure in the Power BI semantic model calculates identically from the raw offline data.

**Standard.** Every measure is reproduced in Python from `data/raw` and compared with the value Power BI returns, across all reporting grains, at a tolerance of **1e-9** (relative, with an absolute floor of 1e-9). Text and dates must match exactly; BLANK must match BLANK.

| Step | What happens | Where |
|---|---|---|
| 1 | Reference values extracted from the live model with DAX Studio's CLI, plus integrity manifest | `extract_reference.py`, `queries/`, `reference/` |
| 2 | Raw data re-processed with the same rules as the model's SQL (`_staging/sql`) | `pipeline.py` |
| 3 | Every measure re-implemented with DAX semantics (BLANK, DIVIDE, filter context) | `dax_engine.py` |
| 4 | Automated reconciliation at 1e-9 | `reconcile.py` |
| 5 | Each failure classified as a Python-engine defect or a model (DAX/SQL) defect, fixed, re-run | this notebook |
| 6 | Scorecard, discrepancy log and coverage report exported | `results/` |
"""))

C.append(code("""import json, hashlib, time, warnings
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
warnings.filterwarnings("ignore")
pd.set_option("display.width", 200); pd.set_option("display.max_colwidth", 80); pd.set_option("display.max_rows", 200)
import pipeline, dax_engine, reconcile
HERE = Path.cwd(); REF = HERE / "reference"; RESULTS = HERE / "results"; RESULTS.mkdir(exist_ok=True)
print("Validation folder:", HERE)"""))

C.append(md("""## 1 · Reference values and integrity

Reference values come from the model saved on disk and open in Power BI Desktop. Each CSV is checked against the SHA-256 hash recorded at extraction time."""))
C.append(code("""manifest = json.loads((REF / "_manifest.json").read_text())
rows = []
for name, meta in sorted(manifest["files"].items()):
    p = REF / name
    rows.append({"file": name, "rows": meta["rows"], "extracted_utc": meta["extracted_utc"],
                 "sha256_ok": hashlib.sha256(p.read_bytes()).hexdigest() == meta["sha256"]})
ref_files = pd.DataFrame(rows)
tmdl_ok = hashlib.sha256((HERE.parent / manifest["model_tmdl"]).read_bytes()).hexdigest() == manifest["model_tmdl_sha256"]
print(f"{len(ref_files)} reference files, all hashes valid: {ref_files.sha256_ok.all()}; "
      f"model TMDL unchanged since extraction: {tmdl_ok}; measures in model: {manifest['measure_count']}")
ref_files"""))
C.append(code("""catalog = pd.DataFrame(json.loads((REF / "measures_catalog.json").read_text()))
catalog.groupby("displayFolder").agg(measures=("name", "size"), hidden=("isHidden", "sum"))"""))

C.append(md("""## 2 · Replicate the data pipeline from `data/raw`

The raw extract is checked against its manifest (row count and SHA-256), then rebuilt with the model's rules: data-quality exclusions, helper columns, observation windows with left-truncation entry tenures, the risk-set table (**Survival Input**), the life table by Compare By group (**Survival Curve**) and the weighted visual feed."""))
C.append(code("""print(pipeline.verify_raw().to_string(index=False))
t0 = time.time(); L = pipeline.build_all(); print(f"Pipeline built in {time.time()-t0:.0f}s")"""))
C.append(code("""ref00 = pd.read_csv(REF / "R00_table_totals.csv")
s, si, sc, vf = L.subscribers, L.survival_input, L.survival_curve, L.visual_feed
py = [("Subscribers", "All", len(s), s.StopFlag.sum(), s.MonthlyFee.sum(), s.Tenure.sum(), s.EntryTenure.sum()),
      ("DQ Exclusions", "All", len(L.dq), L.dq.IsActive.sum(), L.dq.MonthlyFee.sum(), np.nan, np.nan)]
for w, g in si.groupby("WindowKey"):
    py.append(("Survival Input", w, len(g), g.Entries.sum(), g.Stops.sum(), g.Censored.sum(), g.FeeStops.sum()))
for w, g in sc.groupby("WindowKey"):
    py.append(("Survival Curve", w, len(g), g.AtRisk.sum(), g.Stops.sum(), g.StopsV.sum(), g.Entries.sum()))
for d, g in vf.groupby("GroupDim"):
    py.append(("Survival Visual Feed", d, len(g), g.SubscriberCount.sum(), (g.SubscriberCount * g.StopFlag).sum(),
               (g.SubscriberCount * g.TenureMonth).sum(), (g.SubscriberCount * g.EntryMonth).sum()))
py = pd.DataFrame(py, columns=["Table", "Key", "Rows", "Sum1", "Sum2", "Sum3", "Sum4"])
tt = ref00.merge(py, on=["Table", "Key"], suffixes=("_pbi", "_py"))
for c in ["Rows", "Sum1", "Sum2", "Sum3", "Sum4"]:
    a, b = tt[f"{c}_pbi"].astype(float), tt[f"{c}_py"].astype(float)
    tt[f"{c}_ok"] = ((a - b).abs() <= 1e-9 * np.maximum(1, a.abs())) | (a.isna() & b.isna())
tt["all_ok"] = tt[[c for c in tt.columns if c.endswith("_ok")]].all(axis=1)
print(f"Table totals reconciled: {tt.all_ok.sum()} of {len(tt)}")
tt[["Table", "Key", "Rows_pbi", "Rows_py", "Sum1_pbi", "Sum1_py", "Sum2_pbi", "Sum2_py", "all_ok"]]"""))

C.append(md("""## 3 · Python measure engine

`dax_engine.py` implements all 108 measures as functions of a filter context. It reproduces DAX behaviour exactly where it matters:

* **BLANK arithmetic** — `BLANK + x = x`, `BLANK * x = BLANK`, `DIVIDE(x, 0 or BLANK) = BLANK`; `COUNTROWS`/`SUM` over no rows return BLANK; comparisons treat BLANK as 0.
* **Filter context** — `SELECTEDVALUE` defaults (window *All*, group *All|All*, horizon 365, HR 0.90, discount 10%), `ALLSELECTED` scope for shares and ranks, `REMOVEFILTERS` on Tenure for milestones, `USERELATIONSHIP` on StopDate.
* **Dates** — `SAMEPERIODLASTYEAR` keeps whole months (Feb-2005 → whole Feb-2004); date guards against the last data date.
* **Rounding** — `FORMAT` rounds half away from zero; `ROUNDUP` for test sizes; month floors use exact decimal arithmetic."""))
C.append(code("""E = dax_engine.Engine(L)
print(f"Engine implements {len(dax_engine.MEASURES)} measures; catalog has {len(catalog)}; "
      f"missing: {sorted(set(catalog.name) - set(dax_engine.MEASURES)) or 'none'}")"""))

C.append(md("## 4 · Automated reconciliation"))
C.append(code("""t0 = time.time(); res = reconcile.run(E); print(f"Reconciled in {time.time()-t0:.0f}s")
res["coverage"]"""))
C.append(code("""score = res["scorecard"]
by_folder = score.groupby("displayFolder").agg(measures=("measure", "size"), passing=("status", lambda s: (s == "PASS").sum()),
                                              checks=("checks", "sum"), nonblank=("nonblank_checks", "sum"))
by_folder"""))
C.append(code("""fig, ax = plt.subplots(figsize=(9, 4.2))
f = by_folder.sort_index(ascending=False)
ax.barh(f.index, f["checks"], color="#4A4D4E")
for y, (n, p, m) in enumerate(zip(f["checks"], f["passing"], f["measures"])):
    ax.text(n, y, f"  {int(n):,} checks · {p}/{m} measures pass", va="center", fontsize=8)
ax.set_xlabel("Checks against Power BI"); ax.set_title("DAX validation coverage by display folder", loc="left", fontsize=11)
ax.spines[["top", "right"]].set_visible(False); ax.set_xlim(0, f["checks"].max() * 1.6)
plt.tight_layout(); plt.savefig(RESULTS / "00_validation_coverage.png", dpi=150); plt.show()"""))
C.append(code("""score[["displayFolder", "measure", "status", "checks", "nonblank_checks", "max_abs_diff", "max_rel_diff", "queries"]]"""))

C.append(md("""## 5 · Diagnosis and remediation log

Every failure found during validation is classified as a **Python engine defect** (the reference implementation was wrong) or a **model defect** (DAX or the SQL feeding the model was wrong), fixed, and re-run until all checks pass."""))
C.append(code("""defects = pd.read_csv(HERE / "defect_log.csv")
defects"""))
C.append(code("""print("Open discrepancies:", len(res["discrepancies"]))
res["discrepancies"].head(20)"""))

C.append(md("""## 6 · Independent method check

The reconciliation proves Power BI and Python agree. This section checks the *method* independently of both aggregation pipelines: the Kaplan-Meier estimate with left truncation is recomputed directly from subscriber-level entry and exit tenures (window *All*) and compared with the model's **Survival** measure at sampled tenures."""))
C.append(code("""o = pipeline.observations(L.subscribers, "All")
entry, exit_, stop = o.EntryT.to_numpy(), o.ExitT.to_numpy(), o.EventType.notna().to_numpy()
T = np.arange(0, 1096)
ent_c = np.cumsum(np.bincount(entry, minlength=17704))
ex_c = np.cumsum(np.bincount(exit_, minlength=17704))
d_t = np.bincount(exit_[stop], minlength=17704)
at_risk = ent_c - np.concatenate([[0], ex_c[:-1]])           # entry <= t <= exit
h = np.divide(d_t, at_risk, out=np.zeros(17704), where=at_risk > 0)
km = np.cumprod(1 - h)
ref10 = pd.read_csv(REF / "R10_group_tenure.csv")
cmp = ref10.query("GroupDim == 'All'")[["Tenure", "Survival"]].copy()
cmp["independent_KM"] = km[cmp.Tenure.to_numpy()]
cmp["abs_diff"] = (cmp.Survival - cmp.independent_KM).abs()
print(f"Max |difference| vs independent per-subscriber KM: {cmp.abs_diff.max():.2e}")
cmp.head(12)"""))
C.append(code("""fig, ax = plt.subplots(figsize=(9, 4))
ax.plot(T, km[T], color="#E60000", lw=2, label="Independent KM (per subscriber)")
ax.scatter(cmp.Tenure, cmp.Survival, color="#4A4D4E", s=18, zorder=3, label="Power BI [Survival]")
ax.set_xlim(0, 1095); ax.set_ylim(0, 1.02); ax.set_xlabel("Tenure (days)"); ax.set_ylabel("Survival S(t)")
ax.set_title("Left-truncation-corrected survival: model vs independent recomputation", loc="left", fontsize=11)
ax.legend(frameon=False); ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(RESULTS / "00_independent_km_check.png", dpi=150); plt.show()"""))

C.append(md("## 7 · Export audit results"))
C.append(code("""reconcile.save(res)
cov = res["coverage"].iloc[0]
summary = f\"\"\"# DAX validation summary

* Measures in model: {int(cov.measures_in_model)}
* Measures covered: {int(cov.measures_covered)}
* Measures passing: {int(cov.measures_passing)}
* Checks: {int(cov.total_checks):,} ({int(cov.checks_passing):,} passing)
* Tolerance: {cov.tolerance:g} (relative, absolute floor 1e-9)
* Table totals reconciled: {int(tt.all_ok.sum())} of {len(tt)}
* Independent KM check, max |difference|: {cmp.abs_diff.max():.2e}
* Defects found and fixed: {len(defects)}
\"\"\"
(RESULTS / "summary.md").write_text(summary)
tt.to_csv(RESULTS / "table_totals.csv", index=False)
print(summary)
print("Files:", sorted(p.name for p in RESULTS.iterdir()))"""))

nb.cells = C
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3 (.venv)", "language": "python"}
nbf.write(nb, HERE / "00_dax_validation.ipynb")
print("Notebook written")
