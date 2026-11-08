"""Hypothesis verdicts and key results shared across notebooks."""
from __future__ import annotations

import json

import pandas as pd

from .config import OUTPUTS

VERDICTS = ("Supported", "Partly Supported", "Rejected")
VERDICT_FILE = OUTPUTS / "hypothesis_verdicts.csv"


def record_verdict(nb: int, hid: str, hypothesis: str, verdict: str, evidence: str, caveat: str = "") -> pd.DataFrame:
    """Upsert one hypothesis verdict into outputs/hypothesis_verdicts.csv."""
    assert verdict in VERDICTS, verdict
    row = pd.DataFrame([{"hypothesis_id": hid, "notebook": f"{nb:02d}", "hypothesis": hypothesis,
                         "verdict": verdict, "evidence": evidence, "caveat": caveat}])
    if VERDICT_FILE.exists():
        cur = pd.read_csv(VERDICT_FILE, dtype=str)
        cur = cur.loc[cur["hypothesis_id"] != hid]
        row = pd.concat([cur, row], ignore_index=True)
    row = row.sort_values("hypothesis_id", key=lambda s: s.str[1:].astype(int))
    row.to_csv(VERDICT_FILE, index=False)
    return row.loc[row["hypothesis_id"] == hid]


def save_results(nb: int, results: dict) -> None:
    def conv(v):
        if hasattr(v, "item"):
            return v.item()
        return v
    (OUTPUTS / f"nb{nb:02d}_results.json").write_text(json.dumps({k: conv(v) for k, v in results.items()}, indent=2, default=str))


def load_results(nb: int) -> dict:
    return json.loads((OUTPUTS / f"nb{nb:02d}_results.json").read_text())
