"""Extract Power BI reference values for DAX validation.

1. Parses the saved TMDL (_Measures.tmdl) into reference/measures_catalog.json and .csv.
2. Finds the running Power BI Desktop Analysis Services instance (port + database).
3. Runs every query in queries/*.dax through DAX Studio's CLI (dscmd) and saves reference/<query>.csv.
4. Writes reference/_manifest.json with row counts, SHA-256 hashes and query hashes.

Run with Power BI Desktop open on SurvBIDashboard.pbip:
    .venv\\Scripts\\python.exe _DaxValidation\\extract_reference.py
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
QUERIES = HERE / "queries"
REF = HERE / "reference"
TMDL = ROOT / "SurvBIDashboard.SemanticModel" / "definition" / "tables" / "_Measures.tmdl"
DSCMD = Path(r"C:\Program Files\DAX Studio\dscmd.exe")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_measures(tmdl: Path) -> list[dict]:
    """Minimal TMDL reader for measures: name, expression, format, folder, description, hidden."""
    lines = tmdl.read_text(encoding="utf-8").splitlines()
    out, i, pending_desc = [], 0, []
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if s.startswith("///"):
            pending_desc.append(s[3:].strip())
            i += 1
            continue
        m = re.match(r"^\tmeasure\s+('(?:[^']|'')+'|[^=]+?)\s*=\s*(.*)$", line)
        if m:
            name = m.group(1).strip()
            if name.startswith("'"):
                name = name[1:-1].replace("''", "'")
            expr_lines, first = [], m.group(2)
            props: dict = {}
            i += 1
            if first.strip() in ("", "```"):
                fenced = first.strip() == "```"
                while i < len(lines):
                    l2 = lines[i]
                    if fenced and l2.strip() == "```":
                        i += 1
                        break
                    if not fenced and (l2.startswith("\t\t") and not l2.startswith("\t\t\t") and re.match(r"^\t\t(formatString|displayFolder|lineageTag|isHidden|annotation|description|changedProperty)\b", l2)):
                        break
                    if not fenced and not l2.startswith("\t\t") and l2.strip():
                        break
                    expr_lines.append(l2[3:] if l2.startswith("\t\t\t") else l2.strip())
                    i += 1
            else:
                expr_lines.append(first)
            while i < len(lines) and (lines[i].startswith("\t\t") or not lines[i].strip()):
                p = lines[i].strip()
                pm = re.match(r"^(formatString|displayFolder|lineageTag):\s*(.*)$", p)
                if pm:
                    props[pm.group(1)] = pm.group(2).strip().strip('"')
                elif p == "isHidden":
                    props["isHidden"] = True
                i += 1
            out.append({
                "name": name,
                "displayFolder": props.get("displayFolder", ""),
                "formatString": props.get("formatString", ""),
                "isHidden": bool(props.get("isHidden", False)),
                "description": " ".join(pending_desc),
                "expression": "\n".join(expr_lines).strip(),
            })
            pending_desc = []
            continue
        if s and not s.startswith("///"):
            pending_desc = [] if not line.startswith("\t") or line.startswith("\tmeasure") else pending_desc
        i += 1
    return out


def find_instance() -> tuple[int, str]:
    """Return (port, database) of the running Power BI Desktop model."""
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='msmdsrv.exe'\" | "
          "Select-Object -ExpandProperty CommandLine")
    cmd = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout
    m = re.search(r'-s\s+"([^"]+)"', cmd)
    if not m:
        sys.exit("Power BI Desktop is not running (no msmdsrv.exe found).")
    data_dir = Path(m.group(1))
    raw = (data_dir / "msmdsrv.port.txt").read_bytes()
    port = int(re.sub(r"\D", "", raw.decode("utf-16-le", errors="ignore") if b"\x00" in raw else raw.decode()))
    db = next(p.name for p in data_dir.iterdir() if p.is_dir() and p.name.endswith(".db"))
    return port, re.sub(r"\.\d+\.db$", "", db)


def run_query(port: int, db: str, qfile: Path, out: Path) -> None:
    res = subprocess.run([str(DSCMD), "csv", str(out), "-s", f"localhost:{port}", "-d", db, "-f", str(qfile)],
                         capture_output=True, text=True)
    if res.returncode != 0 or not out.exists():
        raise RuntimeError(f"{qfile.name} failed:\n{res.stdout}\n{res.stderr}")


def main(only: list[str] | None = None) -> None:
    REF.mkdir(exist_ok=True)
    measures = parse_measures(TMDL)
    (REF / "measures_catalog.json").write_text(json.dumps(measures, indent=2), encoding="utf-8")
    with open(REF / "measures_catalog.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(measures[0].keys()))
        w.writeheader()
        w.writerows(measures)
    print(f"Catalog: {len(measures)} measures from {TMDL.name}")

    port, db = find_instance()
    print(f"Power BI instance localhost:{port}, database {db}")
    manifest_path = REF / "_manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"files": {}}
    for q in sorted(QUERIES.glob("*.dax")):
        if only and q.stem not in only:
            continue
        out = REF / f"{q.stem}.csv"
        t0 = dt.datetime.now()
        run_query(port, db, q, out)
        with open(out, encoding="utf-8-sig") as f:
            rows = sum(1 for _ in f) - 1
        secs = (dt.datetime.now() - t0).total_seconds()
        manifest["files"][out.name] = {"query": q.name, "query_sha256": sha256(q), "rows": rows,
                                       "sha256": sha256(out), "extracted_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                       "seconds": round(secs, 1)}
        print(f"  {q.stem}: {rows} rows in {secs:.1f}s")
    manifest.update({"model_tmdl": str(TMDL.relative_to(ROOT)), "model_tmdl_sha256": sha256(TMDL),
                     "measure_count": len(measures), "source": "Power BI Desktop via DAX Studio dscmd"})
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Manifest written.")


if __name__ == "__main__":
    main(sys.argv[1:] or None)
