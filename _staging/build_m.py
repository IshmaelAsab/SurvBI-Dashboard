"""Builds the Power Query (M) partition expressions from the SQL files in _staging/sql.

The SQL files are the single source of truth for the transformation rules; Phase 2 replicates them in Python.
Output: _staging/m/<table>.m
"""
from pathlib import Path

HERE = Path(__file__).parent
SQL = HERE / "sql"
OUT = HERE / "m"
OUT.mkdir(exist_ok=True)


def m_string(text: str) -> str:
    lines = [ln.split("--")[0].rstrip() for ln in text.splitlines()]   # strip SQL comments
    body = " ".join(ln.strip() for ln in lines if ln.strip())
    return '"' + body.replace('"', '""') + '"'


def m_query(sql: str, types: dict) -> str:
    type_list = ", ".join(f'{{"{c}", {t}}}' for c, t in types.items())
    return (
        "let\n"
        f"    Source = Sql.Database(SqlServer, SqlDatabase, [Query = {m_string(sql)}, CommandTimeout = #duration(0, 1, 0, 0)]),\n"
        f"    Typed = Table.TransformColumnTypes(Source, {{{type_list}}})\n"
        "in\n    Typed"
    )


base = (SQL / "_base.sql").read_text()
I, N, D, T = "Int64.Type", "type number", "type date", "type text"

tables = {
    "Subscribers": ((SQL / "subscribers.sql").read_text(), {
        "SubscriberId": I, "MonthlyFee": N, "StartDate": D, "StopDate": D, "Tenure": I, "IsActive": I, "StopFlag": I,
        "EntryTenure": I, "IsLeftTruncated": I, "StartYear": I, "StartCohortKey": I, "FeeBandKey": I, "TenureMonth": I}),
    "Survival Input": (base + (SQL / "survival_input.sql").read_text(), {
        "FeeBandKey": I, "StartCohortKey": I, "Tenure": I, "Entries": I, "StopsV": I, "StopsI": I, "StopsM": I,
        "Stops": I, "Censored": I, "FeeEntries": N, "FeeSqEntries": N, "FeeExits": N, "FeeSqExits": N,
        "FeeStops": N, "FeeSqStops": N}),
    "Survival Curve": (base + (SQL / "survival_curve.sql").read_text(), {
        "Tenure": I, "NextTenure": I, "Entries": I, "AtRisk": I, "Stops": I, "StopsV": I, "StopsI": I, "StopsM": I,
        "Censored": I, "Hazard": N, "LogSurvTerm": N, "ZeroFlag": I, "GreenwoodTerm": N, "Survival": N,
        "SurvivalPrior": N, "CifTermV": N, "CifTermI": N, "CifTermM": N, "CumHazard": N, "CumGreenwood": N,
        "CifV": N, "CifI": N, "CifM": N}),
    "Survival Visual Feed": (base + (SQL / "survival_visual_feed.sql").read_text(), {
        "FeedRowId": I, "EntryMonth": I, "TenureMonth": I, "StopFlag": I, "SubscriberCount": I}),
}

for name, (sql, types) in tables.items():
    path = OUT / f"{name.replace(' ', '_')}.m"
    path.write_text(m_query(sql, types), encoding="utf-8")
    print(name, len(path.read_text()))
