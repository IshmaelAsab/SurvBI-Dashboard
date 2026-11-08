"""Parse the saved semantic model (TMDL) into dictionaries for the documentation.

Reads SurvBIDashboard.SemanticModel/definition directly, so the data dictionaries always
reflect the saved model rather than anyone's memory of it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

DEF = Path(__file__).resolve().parents[2] / "SurvBIDashboard.SemanticModel" / "definition"


@dataclass
class Column:
    table: str
    name: str
    data_type: str = ""
    hidden: bool = False
    sort_by: str = ""
    summarize: str = ""
    expression: str = ""          # calculated column
    description: str = ""


@dataclass
class Measure:
    name: str
    expression: str
    folder: str = ""
    format: str = ""
    hidden: bool = False
    description: str = ""


@dataclass
class Partition:
    table: str
    name: str
    kind: str          # m / calculated
    source: str


@dataclass
class Table:
    name: str
    description: str = ""
    hidden: bool = False
    columns: list[Column] = field(default_factory=list)
    measures: list[Measure] = field(default_factory=list)
    partitions: list[Partition] = field(default_factory=list)


@dataclass
class Relationship:
    name: str
    from_col: str
    to_col: str
    active: bool = True
    cross_filter: str = "single"


@dataclass
class Parameter:
    name: str
    value: str
    description: str = ""


def _unq(s: str) -> str:
    s = s.strip()
    return s[1:-1].replace("''", "'") if s.startswith("'") and s.endswith("'") else s


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip("\t"))


def _dedent(lines: list[str]) -> str:
    lines = [ln.rstrip() for ln in lines]
    while lines and not lines[-1].strip():
        lines.pop()
    tabs = [_indent(ln) for ln in lines if ln.strip()]
    k = min(tabs) if tabs else 0
    return "\n".join(ln[k:] if ln.strip() else "" for ln in lines).strip()


def parse_table(path: Path) -> Table:
    lines = path.read_text(encoding="utf-8").splitlines()
    t: Table | None = None
    desc: list[str] = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        lvl = _indent(ln)
        if s.startswith("///"):
            desc.append(s[3:].strip())
            i += 1
            continue
        if lvl == 0 and s.startswith("table "):
            t = Table(_unq(s[6:]), " ".join(desc))
            desc = []
        elif lvl == 1 and t is not None and re.match(r"(column|measure|partition) ", s):
            kind, rest = s.split(" ", 1)
            name, _, expr = rest.partition("=")
            name = _unq(name)
            expr_lines = [expr.strip()] if expr.strip() else []
            props: dict[str, str] = {}
            flags: set[str] = set()
            i += 1
            # body: deeper lines; expression lines (multi-line) are at level >= 3 directly after the header
            while i < len(lines) and (not lines[i].strip() or _indent(lines[i]) >= 2):
                b = lines[i]
                bs = b.strip()
                if not bs:
                    if expr_lines and kind != "partition":
                        expr_lines.append("")
                    i += 1
                    continue
                if _indent(b) >= 3 and kind != "partition":
                    expr_lines.append(b)
                elif kind == "partition" and bs.startswith("source ="):
                    src = [bs[len("source ="):].strip()] if bs[len("source ="):].strip() else []
                    i += 1
                    while i < len(lines) and (not lines[i].strip() or _indent(lines[i]) >= 3):
                        src.append(lines[i])
                        i += 1
                    props["source"] = _dedent(src)
                    continue
                else:
                    m = re.match(r"(\w+)\s*:\s*(.*)", bs)
                    if m:
                        props[m.group(1)] = m.group(2).strip()
                    else:
                        flags.add(bs.split()[0])
                i += 1
            d = " ".join(desc)
            desc = []
            expr = _dedent(expr_lines) if len(expr_lines) > 1 else (expr_lines[0] if expr_lines else "")
            if kind == "column":
                t.columns.append(Column(t.name, name, props.get("dataType", ""), "isHidden" in flags,
                                        _unq(props.get("sortByColumn", "")), props.get("summarizeBy", ""), expr, d))
            elif kind == "measure":
                t.measures.append(Measure(name, expr, _unq(props.get("displayFolder", "")), props.get("formatString", ""),
                                          "isHidden" in flags, d))
            else:
                t.partitions.append(Partition(t.name, name, expr.strip() or props.get("mode", ""), props.get("source", "")))
            continue
        elif lvl == 1 and t is not None and s == "isHidden":
            t.hidden = True
        elif s:
            desc = []
        i += 1
    return t


def parse_relationships() -> list[Relationship]:
    out, cur = [], None
    for ln in (DEF / "relationships.tmdl").read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if s.startswith("relationship "):
            cur = Relationship(s.split(" ", 1)[1], "", "")
            out.append(cur)
        elif cur and s.startswith("fromColumn:"):
            cur.from_col = s.split(":", 1)[1].strip()
        elif cur and s.startswith("toColumn:"):
            cur.to_col = s.split(":", 1)[1].strip()
        elif cur and s.startswith("isActive:"):
            cur.active = s.split(":", 1)[1].strip() != "false"
        elif cur and s.startswith("crossFilteringBehavior:"):
            cur.cross_filter = "both" if "both" in s else "single"
    return out


def parse_parameters() -> list[Parameter]:
    out, desc = [], ""
    for ln in (DEF / "expressions.tmdl").read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if s.startswith("///"):
            desc = s[3:].strip()
        elif s.startswith("expression "):
            m = re.match(r'expression (\S+) = (".*?")', s)
            if m:
                out.append(Parameter(m.group(1), m.group(2).strip('"'), desc))
            desc = ""
    return out


def load_model() -> tuple[list[Table], list[Relationship], list[Parameter]]:
    tables = [parse_table(p) for p in sorted((DEF / "tables").glob("*.tmdl"))]
    return tables, parse_relationships(), parse_parameters()


def lineage(p: Partition) -> str:
    """One-line description of where a partition's data comes from."""
    src = p.source
    if p.kind == "calculated":
        return "DAX calculated table: " + " ".join(src.split())[:90]
    m = re.search(r'DataFolder\s*&\s*"\\?([^"]+)"', src)
    if m and "Parquet" in src:
        return "Parquet (Python output): _PythonNotebook\\outputs\\" + m.group(1).lstrip("\\")
    if m and "Csv" in src:
        return "CSV (Python output): _PythonNotebook\\outputs\\" + m.group(1).lstrip("\\")
    if "NativeQuery" in src or "Sql.Database" in src:
        return "SQL Server SQLBook, native query (_staging\\sql)"
    if "#table" in src:
        return "Static Power Query table"
    if "Tenure" in p.table and "List" in src:
        return "Generated in Power Query"
    return "Power Query: " + " ".join(src.split())[:90]


if __name__ == "__main__":
    tables, rels, params = load_model()
    n_cols = sum(len(t.columns) for t in tables)
    n_meas = sum(len(t.measures) for t in tables)
    print(f"{len(tables)} tables, {n_cols} columns, {n_meas} measures, {len(rels)} relationships, {len(params)} parameters")
    for t in tables:
        for p in t.partitions:
            print(f"  {t.name:28s} {lineage(p)}")
    m = next(x for t in tables for x in t.measures if x.name == "Survival")
    print(m.folder, m.format, "|", m.description[:80], "\n", m.expression[:300])
